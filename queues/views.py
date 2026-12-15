from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.utils import timezone
from django.db.models import Avg, Max, Count, Sum, Q as models_Q
import django.db.models as models
import json

from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync

from .models import ServiceCenter, Queue, Token, QueueAnalytics


# ==================== User-Facing Views ====================

def index(request):
    """Landing page - list all active service centers and queues"""
    service_centers = ServiceCenter.objects.filter(is_active=True).prefetch_related('queues')
    return render(request, 'index.html', {'service_centers': service_centers})


def queue_detail(request, queue_id):
    """User view for a specific queue - join, view position, cancel"""
    queue = get_object_or_404(Queue, id=queue_id, status='open')

    # Get token from session or query param
    token = None
    token_uuid = request.GET.get('token') or request.session.get('token_uuid')
    if token_uuid:
        try:
            token = Token.objects.get(uuid=token_uuid, queue=queue)
            # Update session
            request.session['token_uuid'] = str(token.uuid)
        except Token.DoesNotExist:
            pass

    return render(request, 'queue_detail.html', {'queue': queue, 'token': token})


def token_detail(request, token_uuid):
    """View token status by UUID (for sharing)"""
    token = get_object_or_404(Token, uuid=token_uuid)
    return render(request, 'token_detail.html', {'token': token})


# ==================== API Endpoints ====================

@csrf_exempt
@require_http_methods(["POST"])
def api_join_queue(request, queue_id):
    """Join a queue - generate a new token"""
    queue = get_object_or_404(Queue, id=queue_id, status='open')

    try:
        data = json.loads(request.body)
        user_name = data.get('user_name', '').strip()
        user_phone = data.get('user_phone', '').strip()
        user_email = data.get('user_email', '').strip()

        if not user_name:
            return JsonResponse({'error': 'Name is required'}, status=400)

        # Check capacity
        today_tokens = Token.objects.filter(
            queue=queue,
            created_at__date=timezone.now().date()
        ).count()

        if today_tokens >= queue.max_capacity:
            return JsonResponse({'error': 'Queue has reached maximum capacity for today'}, status=400)

        # Create token
        token = Token.objects.create(
            queue=queue,
            user_name=user_name,
            user_phone=user_phone,
            user_email=user_email,
            status='waiting'
        )

        # Update queue current token number
        queue.current_token_number = token.token_number
        queue.save(update_fields=['current_token_number'])

        # Store token UUID in session
        request.session['token_uuid'] = str(token.uuid)

        # Broadcast to WebSocket consumers
        broadcast_token_update(token, 'created')
        broadcast_queue_update(queue)

        return JsonResponse({
            'success': True,
            'token': {
                'uuid': str(token.uuid),
                'token_number': token.token_number,
                'queue_name': queue.name,
                'position': token.position,
                'estimated_wait_time': token.estimated_wait_time,
                'status': token.status,
            }
        })

    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def api_cancel_token(request, token_uuid):
    """Cancel a token"""
    token = get_object_or_404(Token, uuid=token_uuid)

    if token.status not in ['waiting', 'serving']:
        return JsonResponse({'error': 'Token cannot be cancelled'}, status=400)

    token.status = 'cancelled'
    token.cancelled_at = timezone.now()
    token.save(update_fields=['status', 'cancelled_at'])

    # Clear session if this was the user's token
    if request.session.get('token_uuid') == str(token_uuid):
        del request.session['token_uuid']

    # Update positions of remaining waiting tokens
    update_queue_positions(token.queue)
    update_analytics(token.queue)

    # Broadcast to WebSocket consumers
    broadcast_token_update(token, 'cancelled')
    broadcast_queue_update(token.queue)

    return JsonResponse({'success': True, 'message': 'Token cancelled successfully'})


@require_http_methods(["GET"])
def api_token_status(request, token_uuid):
    """Get current token status"""
    token = get_object_or_404(Token, uuid=token_uuid)

    # Recalculate position if waiting
    if token.status == 'waiting':
        waiting_before = Token.objects.filter(
            queue=token.queue,
            status='waiting',
            token_number__lt=token.token_number
        ).count()
        token.position = waiting_before + 1
        token.estimated_wait_time = token.queue.get_estimated_wait_time(token.position)
        token.save(update_fields=['position', 'estimated_wait_time'])

    return JsonResponse({
        'token_number': token.token_number,
        'queue_name': token.queue.name,
        'user_name': token.user_name,
        'status': token.status,
        'position': token.position,
        'estimated_wait_time': token.estimated_wait_time,
        'created_at': token.created_at.isoformat(),
        'called_at': token.called_at.isoformat() if token.called_at else None,
        'started_at': token.started_at.isoformat() if token.started_at else None,
    })


@require_http_methods(["GET"])
def api_queue_status(request, queue_id):
    """Get current queue status"""
    queue = get_object_or_404(Queue, id=queue_id)

    waiting_count = queue.get_waiting_count()
    current_serving = queue.get_current_serving_token()

    return JsonResponse({
        'queue_name': queue.name,
        'status': queue.status,
        'waiting_count': waiting_count,
        'current_serving': {
            'token_number': current_serving.token_number,
            'user_name': current_serving.user_name,
        } if current_serving else None,
        'estimated_service_time': queue.estimated_service_time,
    })


# ==================== Admin Dashboard Views ====================

def admin_dashboard(request):
    """Admin dashboard view"""
    from django.db.models import Count, Sum, Q
    from django.utils import timezone

    today = timezone.now().date()

    # Get all active service centers with queue counts
    centers = ServiceCenter.objects.filter(is_active=True).annotate(
        queue_count=Count('queues'),
        active_queues=Count('queues', filter=Q(queues__status='open')),
        waiting_tokens=Sum('queues__tokens', filter=Q(queues__tokens__status='waiting'))
    ).prefetch_related('queues')

    # Calculate overall stats
    total_centers = centers.count()
    active_queues = sum(c.active_queues or 0 for c in centers)
    waiting_tokens = Token.objects.filter(status='waiting').count()
    served_today = Token.objects.filter(status='completed', completed_at__date=today).count()

    stats = {
        'total_centers': total_centers,
        'active_queues': active_queues,
        'waiting_tokens': waiting_tokens,
        'served_today': served_today,
    }

    return render(request, 'admin_dashboard.html', {
        'centers': centers,
        'stats': stats,
    })


def admin_queue_detail(request, queue_id):
    """Admin view for managing a specific queue"""
    queue = get_object_or_404(Queue, id=queue_id)
    tokens = Token.objects.filter(queue=queue).order_by('-created_at')[:100]

    # Today's analytics
    today = timezone.now().date()
    analytics, _ = QueueAnalytics.objects.get_or_create(queue=queue, date=today)

    return render(request, 'admin_queue_detail.html', {
        'queue': queue,
        'tokens': tokens,
        'analytics': analytics,
    })


@csrf_exempt
@require_http_methods(["POST"])
def api_admin_call_next(request, queue_id):
    """Admin: Call next waiting token"""
    queue = get_object_or_404(Queue, id=queue_id)

    next_token = Token.objects.filter(
        queue=queue,
        status='waiting'
    ).order_by('token_number').first()

    if not next_token:
        return JsonResponse({'error': 'No waiting tokens'}, status=400)

    next_token.status = 'serving'
    next_token.called_at = timezone.now()
    next_token.started_at = timezone.now()
    next_token.save(update_fields=['status', 'called_at', 'started_at'])

    # Update positions
    update_queue_positions(queue)

    # Update analytics
    update_analytics(queue)

    # Broadcast to WebSocket consumers
    broadcast_token_update(next_token, 'called')
    broadcast_queue_update(queue)

    return JsonResponse({
        'success': True,
        'token': {
            'token_number': next_token.token_number,
            'user_name': next_token.user_name,
            'user_phone': next_token.user_phone,
        }
    })


@csrf_exempt
@require_http_methods(["POST"])
def api_admin_complete_token(request, token_uuid):
    """Admin: Mark token as completed"""
    token = get_object_or_404(Token, uuid=token_uuid)

    if token.status != 'serving':
        return JsonResponse({'error': 'Token is not currently being served'}, status=400)

    token.status = 'completed'
    token.completed_at = timezone.now()
    token.save(update_fields=['status', 'completed_at'])

    update_queue_positions(token.queue)
    update_analytics(token.queue)

    # Broadcast to WebSocket consumers
    broadcast_token_update(token, 'completed')
    broadcast_queue_update(token.queue)

    return JsonResponse({'success': True})


@csrf_exempt
@require_http_methods(["POST"])
def api_admin_update_queue_status(request, queue_id):
    """Admin: Update queue status (open/closed/paused)"""
    queue = get_object_or_404(Queue, id=queue_id)

    try:
        data = json.loads(request.body)
        new_status = data.get('status')

        if new_status not in ['open', 'closed', 'paused']:
            return JsonResponse({'error': 'Invalid status'}, status=400)

        queue.status = new_status
        queue.save(update_fields=['status'])

        return JsonResponse({'success': True, 'status': queue.status})

    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)


@csrf_exempt
@require_http_methods(["POST"])
def api_admin_call_token(request, token_uuid):
    """Admin: Call a specific token (mark as called/serving)"""
    token = get_object_or_404(Token, uuid=token_uuid)

    if token.status != 'waiting':
        return JsonResponse({'error': 'Token is not waiting'}, status=400)

    token.status = 'serving'
    token.called_at = timezone.now()
    token.started_at = timezone.now()
    token.save(update_fields=['status', 'called_at', 'started_at'])

    update_queue_positions(token.queue)
    update_analytics(token.queue)

    # Broadcast to WebSocket consumers
    broadcast_token_update(token, 'called')
    broadcast_queue_update(token.queue)

    return JsonResponse({'success': True})


@csrf_exempt
@require_http_methods(["POST"])
def api_admin_serve_token(request, token_uuid):
    """Admin: Mark token as being served (if called but not started)"""
    token = get_object_or_404(Token, uuid=token_uuid)

    if token.status != 'serving':
        return JsonResponse({'error': 'Token is not in serving state'}, status=400)

    # Already serving, just ensure started_at is set
    if not token.started_at:
        token.started_at = timezone.now()
        token.save(update_fields=['started_at'])

    # Broadcast to WebSocket consumers
    broadcast_token_update(token, 'serving')
    broadcast_queue_update(token.queue)

    return JsonResponse({'success': True})


@csrf_exempt
@require_http_methods(["POST"])
def api_admin_no_show_token(request, token_uuid):
    """Admin: Mark token as no-show"""
    token = get_object_or_404(Token, uuid=token_uuid)

    if token.status not in ['waiting', 'serving']:
        return JsonResponse({'error': 'Token cannot be marked as no-show'}, status=400)

    token.status = 'no_show'
    token.save(update_fields=['status'])

    update_queue_positions(token.queue)
    update_analytics(token.queue)

    # Broadcast to WebSocket consumers
    broadcast_token_update(token, 'no_show')
    broadcast_queue_update(token.queue)

    return JsonResponse({'success': True})


# ==================== Helper Functions ====================

def update_queue_positions(queue):
    """Update positions of all waiting tokens in a queue"""
    waiting_tokens = Token.objects.filter(queue=queue, status='waiting').order_by('token_number')
    for idx, token in enumerate(waiting_tokens, 1):
        token.position = idx
        token.estimated_wait_time = queue.get_estimated_wait_time(idx)
        token.save(update_fields=['position', 'estimated_wait_time'])


def update_analytics(queue):
    """Update daily analytics for a queue"""
    today = timezone.now().date()
    analytics, _ = QueueAnalytics.objects.get_or_create(queue=queue, date=today)

    tokens_today = Token.objects.filter(queue=queue, created_at__date=today)

    analytics.total_tokens = tokens_today.count()
    analytics.served_tokens = tokens_today.filter(status='completed').count()
    analytics.cancelled_tokens = tokens_today.filter(status='cancelled').count()
    analytics.no_show_tokens = tokens_today.filter(status='no_show').count()

    completed_tokens = tokens_today.filter(status='completed', started_at__isnull=False, completed_at__isnull=False)
    if completed_tokens.exists():
        wait_times = [(t.completed_at - t.created_at).total_seconds() / 60 for t in completed_tokens]
        analytics.avg_wait_time = sum(wait_times) / len(wait_times)
        analytics.max_wait_time = int(max(wait_times))

    analytics.save()


# ==================== WebSocket Broadcast Functions ====================

def broadcast_token_update(token, event_type):
    """Broadcast token update to WebSocket consumers"""
    channel_layer = get_channel_layer()

    if not token:
        return

    # Recalculate position if waiting
    if token.status == 'waiting':
        waiting_before = Token.objects.filter(
            queue=token.queue,
            status='waiting',
            token_number__lt=token.token_number
        ).count()
        position = waiting_before + 1
        estimated_wait_time = token.queue.get_estimated_wait_time(position)
    else:
        position = token.position
        estimated_wait_time = token.estimated_wait_time

    # Broadcast to token-specific group
    async_to_sync(channel_layer.group_send)(
        f'token_{token.uuid}',
        {
            'type': 'token_update',
            'data': {
                'token_uuid': str(token.uuid),
                'token_number': token.token_number,
                'queue_name': token.queue.name,
                'queue_id': token.queue.id,
                'user_name': token.user_name,
                'status': token.status,
                'position': position,
                'estimated_wait_time': estimated_wait_time,
                'event_type': event_type,
            }
        }
    )

    # Also broadcast to queue group
    async_to_sync(channel_layer.group_send)(
        f'queue_{token.queue.id}',
        {
            'type': 'token_update',
            'data': {
                'token_uuid': str(token.uuid),
                'token_number': token.token_number,
                'user_name': token.user_name,
                'status': token.status,
                'position': position,
                'estimated_wait_time': estimated_wait_time,
                'event_type': event_type,
            }
        }
    )


def broadcast_queue_update(queue):
    """Broadcast queue status update to WebSocket consumers"""
    channel_layer = get_channel_layer()

    waiting_count = queue.get_waiting_count()
    current_serving = queue.get_current_serving_token()

    async_to_sync(channel_layer.group_send)(
        f'queue_{queue.id}',
        {
            'type': 'queue_update',
            'data': {
                'queue_id': queue.id,
                'queue_name': queue.name,
                'status': queue.status,
                'waiting_count': waiting_count,
                'current_serving': {
                    'token_number': current_serving.token_number,
                    'user_name': current_serving.user_name,
                } if current_serving else None,
                'estimated_service_time': queue.estimated_service_time,
            }
        }
    )
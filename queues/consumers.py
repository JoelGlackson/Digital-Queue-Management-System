import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.utils import timezone
from .models import Queue, Token


class QueueConsumer(AsyncWebsocketConsumer):
    """WebSocket consumer for queue-level updates"""

    async def connect(self):
        self.queue_id = self.scope['url_route']['kwargs']['queue_id']
        self.room_group_name = f'queue_{self.queue_id}'

        # Join room group
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )

        await self.accept()

        # Send initial queue status
        queue_status = await self.get_queue_status()
        await self.send(text_data=json.dumps({
            'type': 'queue_status',
            'data': queue_status
        }))

    async def disconnect(self, close_code):
        # Leave room group
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )

    async def receive(self, text_data):
        data = json.loads(text_data)
        message_type = data.get('type')

        if message_type == 'get_status':
            queue_status = await self.get_queue_status()
            await self.send(text_data=json.dumps({
                'type': 'queue_status',
                'data': queue_status
            }))

    async def queue_update(self, event):
        """Send queue update to WebSocket"""
        await self.send(text_data=json.dumps({
            'type': 'queue_update',
            'data': event['data']
        }))

    async def token_update(self, event):
        """Send token update to WebSocket"""
        await self.send(text_data=json.dumps({
            'type': 'token_update',
            'data': event['data']
        }))

    @database_sync_to_async
    def get_queue_status(self):
        try:
            queue = Queue.objects.get(id=self.queue_id)
            waiting_count = queue.get_waiting_count()
            current_serving = queue.get_current_serving_token()

            return {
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
        except Queue.DoesNotExist:
            return {'error': 'Queue not found'}


class TokenConsumer(AsyncWebsocketConsumer):
    """WebSocket consumer for individual token updates"""

    async def connect(self):
        self.token_uuid = self.scope['url_route']['kwargs']['token_uuid']
        self.room_group_name = f'token_{self.token_uuid}'

        # Join room group
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )

        await self.accept()

        # Send initial token status
        token_status = await self.get_token_status()
        await self.send(text_data=json.dumps({
            'type': 'token_status',
            'data': token_status
        }))

    async def disconnect(self, close_code):
        # Leave room group
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )

    async def receive(self, text_data):
        data = json.loads(text_data)
        message_type = data.get('type')

        if message_type == 'get_status':
            token_status = await self.get_token_status()
            await self.send(text_data=json.dumps({
                'type': 'token_status',
                'data': token_status
            }))

    async def token_update(self, event):
        """Send token update to WebSocket"""
        await self.send(text_data=json.dumps({
            'type': 'token_update',
            'data': event['data']
        }))

    @database_sync_to_async
    def get_token_status(self):
        try:
            token = Token.objects.select_related('queue').get(uuid=self.token_uuid)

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

            return {
                'token_number': token.token_number,
                'queue_name': token.queue.name,
                'queue_id': token.queue.id,
                'user_name': token.user_name,
                'status': token.status,
                'position': token.position,
                'estimated_wait_time': token.estimated_wait_time,
                'created_at': token.created_at.isoformat(),
                'called_at': token.called_at.isoformat() if token.called_at else None,
                'started_at': token.started_at.isoformat() if token.started_at else None,
            }
        except Token.DoesNotExist:
            return {'error': 'Token not found'}
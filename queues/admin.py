from django.contrib import admin
from django.utils import timezone
from .models import ServiceCenter, Queue, Token, QueueAnalytics


@admin.register(ServiceCenter)
class ServiceCenterAdmin(admin.ModelAdmin):
    list_display = ['name', 'address', 'phone', 'email', 'is_active', 'created_at']
    list_filter = ['is_active', 'created_at']
    search_fields = ['name', 'address', 'phone', 'email']
    list_editable = ['is_active']


@admin.register(Queue)
class QueueAdmin(admin.ModelAdmin):
    list_display = ['name', 'service_center', 'status', 'current_token_number', 'estimated_service_time', 'get_waiting_count', 'created_at']
    list_filter = ['status', 'service_center', 'created_at']
    search_fields = ['name', 'service_center__name', 'description']
    list_editable = ['status', 'estimated_service_time']
    readonly_fields = ['current_token_number', 'created_at', 'updated_at']

    def get_waiting_count(self, obj):
        return obj.get_waiting_count()
    get_waiting_count.short_description = 'Waiting'


@admin.register(Token)
class TokenAdmin(admin.ModelAdmin):
    list_display = ['token_number', 'queue', 'user_name', 'user_phone', 'status', 'position', 'estimated_wait_time', 'created_at']
    list_filter = ['status', 'queue__service_center', 'queue', 'created_at']
    search_fields = ['token_number', 'user_name', 'user_phone', 'user_email', 'uuid']
    readonly_fields = ['token_number', 'uuid', 'position', 'estimated_wait_time', 'created_at', 'called_at', 'started_at', 'completed_at', 'cancelled_at']
    list_editable = ['status']
    date_hierarchy = 'created_at'

    actions = ['call_next_token', 'mark_completed', 'mark_cancelled', 'mark_no_show']

    def call_next_token(self, request, queryset):
        # This action should be used on a single queue's waiting tokens
        for token in queryset.filter(status='waiting').order_by('token_number')[:1]:
            token.status = 'serving'
            token.called_at = timezone.now()
            token.started_at = timezone.now()
            token.save()
            # Update positions of remaining waiting tokens
            self.update_positions(token.queue)
        self.message_user(request, "Next token called.")
    call_next_token.short_description = "Call next waiting token"

    def mark_completed(self, request, queryset):
        updated = queryset.update(status='completed', completed_at=timezone.now())
        for token in queryset:
            self.update_positions(token.queue)
        self.message_user(request, f"{updated} tokens marked as completed.")
    mark_completed.short_description = "Mark selected tokens as completed"

    def mark_cancelled(self, request, queryset):
        updated = queryset.update(status='cancelled', cancelled_at=timezone.now())
        for token in queryset:
            self.update_positions(token.queue)
        self.message_user(request, f"{updated} tokens marked as cancelled.")
    mark_cancelled.short_description = "Mark selected tokens as cancelled"

    def mark_no_show(self, request, queryset):
        updated = queryset.update(status='no_show')
        for token in queryset:
            self.update_positions(token.queue)
        self.message_user(request, f"{updated} tokens marked as no show.")
    mark_no_show.short_description = "Mark selected tokens as no show"

    def update_positions(self, queue):
        """Update positions of all waiting tokens in a queue"""
        waiting_tokens = Token.objects.filter(queue=queue, status='waiting').order_by('token_number')
        for idx, token in enumerate(waiting_tokens, 1):
            token.position = idx
            token.estimated_wait_time = queue.get_estimated_wait_time(idx)
            token.save(update_fields=['position', 'estimated_wait_time'])


@admin.register(QueueAnalytics)
class QueueAnalyticsAdmin(admin.ModelAdmin):
    list_display = ['queue', 'date', 'total_tokens', 'served_tokens', 'cancelled_tokens', 'no_show_tokens', 'avg_wait_time', 'max_wait_time']
    list_filter = ['queue__service_center', 'queue', 'date']
    readonly_fields = ['created_at', 'updated_at']
    date_hierarchy = 'date'
from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone
import uuid


class ServiceCenter(models.Model):
    """Represents a physical service center (hospital, bank, office, etc.)"""
    name = models.CharField(max_length=200)
    address = models.TextField()
    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Service Center'
        verbose_name_plural = 'Service Centers'

    def __str__(self):
        return self.name


class Queue(models.Model):
    """Represents a queue at a service center for a specific service"""
    STATUS_CHOICES = [
        ('open', 'Open'),
        ('closed', 'Closed'),
        ('paused', 'Paused'),
    ]

    name = models.CharField(max_length=100)
    service_center = models.ForeignKey(ServiceCenter, on_delete=models.CASCADE, related_name='queues')
    description = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='open')
    estimated_service_time = models.PositiveIntegerField(default=5, help_text='Average service time in minutes per person')
    max_capacity = models.PositiveIntegerField(default=100, help_text='Maximum tokens per day')
    current_token_number = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Queue'
        verbose_name_plural = 'Queues'
        ordering = ['service_center', 'name']

    def __str__(self):
        return f"{self.service_center.name} - {self.name}"

    def get_waiting_count(self):
        """Get count of tokens waiting in queue"""
        return self.tokens.filter(status='waiting').count()

    def get_current_serving_token(self):
        """Get the currently serving token"""
        return self.tokens.filter(status='serving').first()

    def get_estimated_wait_time(self, position):
        """Estimate wait time based on position and average service time"""
        return position * self.estimated_service_time


class Token(models.Model):
    """Represents a queue token for a user"""
    STATUS_CHOICES = [
        ('waiting', 'Waiting'),
        ('serving', 'Serving'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
        ('no_show', 'No Show'),
    ]

    queue = models.ForeignKey(Queue, on_delete=models.CASCADE, related_name='tokens')
    token_number = models.PositiveIntegerField()
    user_name = models.CharField(max_length=100)
    user_phone = models.CharField(max_length=20, blank=True)
    user_email = models.EmailField(blank=True)
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default='waiting')
    position = models.PositiveIntegerField(default=0)
    estimated_wait_time = models.PositiveIntegerField(default=0, help_text='Estimated wait time in minutes')

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    called_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    # Unique token identifier for sharing
    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)

    class Meta:
        verbose_name = 'Token'
        verbose_name_plural = 'Tokens'
        ordering = ['queue', 'token_number']
        unique_together = ['queue', 'token_number']

    def __str__(self):
        return f"{self.queue.name} - Token #{self.token_number}"

    def save(self, *args, **kwargs):
        if not self.token_number:
            # Auto-assign token number
            last_token = Token.objects.filter(queue=self.queue).order_by('-token_number').first()
            self.token_number = (last_token.token_number + 1) if last_token else 1

        # Calculate position and estimated wait time
        if self.status == 'waiting':
            waiting_before = Token.objects.filter(
                queue=self.queue,
                status='waiting',
                token_number__lt=self.token_number
            ).count()
            self.position = waiting_before + 1
            self.estimated_wait_time = self.queue.get_estimated_wait_time(self.position)

        super().save(*args, **kwargs)


class QueueAnalytics(models.Model):
    """Daily analytics for each queue"""
    queue = models.ForeignKey(Queue, on_delete=models.CASCADE, related_name='analytics')
    date = models.DateField()
    total_tokens = models.PositiveIntegerField(default=0)
    served_tokens = models.PositiveIntegerField(default=0)
    cancelled_tokens = models.PositiveIntegerField(default=0)
    no_show_tokens = models.PositiveIntegerField(default=0)
    avg_wait_time = models.FloatField(default=0.0, help_text='Average wait time in minutes')
    max_wait_time = models.PositiveIntegerField(default=0, help_text='Maximum wait time in minutes')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Queue Analytics'
        verbose_name_plural = 'Queue Analytics'
        unique_together = ['queue', 'date']
        ordering = ['-date']

    def __str__(self):
        return f"{self.queue.name} - {self.date}"
from django.urls import path
from . import views

app_name = 'queues'

urlpatterns = [
    # User-facing pages
    path('', views.index, name='index'),
    path('queue/<int:queue_id>/', views.queue_detail, name='queue_detail'),
    path('token/<uuid:token_uuid>/', views.token_detail, name='token_detail'),

    # User API endpoints
    path('api/queue/<int:queue_id>/join/', views.api_join_queue, name='api_join_queue'),
    path('api/token/<uuid:token_uuid>/cancel/', views.api_cancel_token, name='api_cancel_token'),
    path('api/token/<uuid:token_uuid>/status/', views.api_token_status, name='api_token_status'),
    path('api/queue/<int:queue_id>/status/', views.api_queue_status, name='api_queue_status'),

    # Admin pages
    path('manage/dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('manage/queue/<int:queue_id>/', views.admin_queue_detail, name='admin_queue_detail'),

    # Admin API endpoints
    path('api/manage/queue/<int:queue_id>/call-next/', views.api_admin_call_next, name='api_admin_call_next'),
    path('api/manage/token/<uuid:token_uuid>/complete/', views.api_admin_complete_token, name='api_admin_complete_token'),
    path('api/manage/queue/<int:queue_id>/status/', views.api_admin_update_queue_status, name='api_admin_update_queue_status'),
    path('api/admin/token/<uuid:token_uuid>/call/', views.api_admin_call_token, name='api_admin_call_token'),
    path('api/admin/token/<uuid:token_uuid>/serve/', views.api_admin_serve_token, name='api_admin_serve_token'),
    path('api/admin/token/<uuid:token_uuid>/complete/', views.api_admin_complete_token, name='api_admin_complete_token_alt'),
    path('api/admin/token/<uuid:token_uuid>/no_show/', views.api_admin_no_show_token, name='api_admin_no_show_token'),
]
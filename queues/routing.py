from django.urls import re_path
from . import consumers

websocket_urlpatterns = [
    re_path(r'ws/queue/(?P<queue_id>\d+)/$', consumers.QueueConsumer.as_asgi()),
    re_path(r'ws/token/(?P<token_uuid>[0-9a-f-]+)/$', consumers.TokenConsumer.as_asgi()),
]
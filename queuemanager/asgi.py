"""
ASGI config for queuemanager project.

It exposes the ASGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/6.1/howto/deployment/asgi/
"""

import os

from django.core.asgi import get_asgi_application
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.auth import AuthMiddlewareStack
import queues.routing

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'queuemanager.settings')

django_application = get_asgi_application()

application = ProtocolTypeRouter({
    'http': django_application,
    'websocket': AuthMiddlewareStack(
        URLRouter(
            queues.routing.websocket_urlpatterns
        )
    ),
})
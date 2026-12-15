
"""
ASGI config for queuemanager project.
"""

import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "queuemanager.settings")

from django.core.asgi import get_asgi_application

django_application = get_asgi_application()

from channels.auth import AuthMiddlewareStack
from channels.routing import ProtocolTypeRouter, URLRouter

import queues.routing

application = ProtocolTypeRouter({
    "http": django_application,
    "websocket": AuthMiddlewareStack(
        URLRouter(
            queues.routing.websocket_urlpatterns
        )
    ),
})

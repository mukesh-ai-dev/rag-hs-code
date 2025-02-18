"""
ASGI config for ai_training_platform project.

It exposes the ASGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/5.1/howto/deployment/asgi/
"""


import os
from django.core.asgi import get_asgi_application
from channels.routing import ProtocolTypeRouter, URLRouter
import ai_training_platform_app.routing

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ai_training_platform.settings')

application = ProtocolTypeRouter({
    "http": get_asgi_application(),
    "websocket": URLRouter(ai_training_platform_app.routing.websocket_urlpatterns),
})


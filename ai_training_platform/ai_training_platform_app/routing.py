from django.urls import path
from . import consumers

websocket_urlpatterns = [
    path('ws/query/', consumers.QueryConsumer.as_asgi()),
]

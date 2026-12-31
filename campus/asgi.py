import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "campus.settings")
from django.core.asgi import get_asgi_application

http = get_asgi_application()
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.auth import AuthMiddlewareStack
from channels.security.websocket import AllowedHostsOriginValidator
from channels.generic.websocket import JsonWebsocketConsumer
from asgiref.sync import async_to_sync
from django.urls import path


class Feed(JsonWebsocketConsumer):
    def connect(self):
        user = self.scope["user"]
        if not user.is_authenticated or not hasattr(user, "profile"):
            return self.close()
        self.group = f"person{user.profile.pk}"
        async_to_sync(self.channel_layer.group_add)(self.group, self.channel_name)
        self.accept()

    def refresh(self, event):
        self.send_json({"refresh": True})

    def disconnect(self, code):
        if hasattr(self, "group"):
            async_to_sync(self.channel_layer.group_discard)(
                self.group, self.channel_name
            )


application = ProtocolTypeRouter(
    {
        "http": http,
        "websocket": AllowedHostsOriginValidator(
            AuthMiddlewareStack(URLRouter([path("ws/", Feed.as_asgi())]))
        ),
    }
)

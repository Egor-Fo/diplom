from django.urls import path

from . import chat_proxy
from .views import AppLoginView, AppLogoutView, ChatView, RegisterView

urlpatterns = [
    path("login/", AppLoginView.as_view(), name="login"),
    path("logout/", AppLogoutView.as_view(), name="logout"),
    path("register/", RegisterView.as_view(), name="register"),
    path("api/chats/<str:chat_id>/messages/", chat_proxy.proxy_chat_messages),
    path("api/chats/<str:chat_id>/", chat_proxy.proxy_chat_detail),
    path("api/chats/", chat_proxy.proxy_chats),
    path("", ChatView.as_view(), name="chat"),
]

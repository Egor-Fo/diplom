"""
ASGI: только Django (UI + прокси /api/chats к chat-сервису).
Микросервисы login, chat, gpt запускаются отдельными процессами или через Docker Compose.
"""
import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

application = get_asgi_application()

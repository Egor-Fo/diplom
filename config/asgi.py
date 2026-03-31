"""
ASGI: Django (UI) + FastAPI (REST) в одном процессе.
"""
import os

from django.core.asgi import get_asgi_application
from starlette.applications import Starlette
from starlette.routing import Mount

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

django_asgi_app = get_asgi_application()

from api_routes.fastapi_app import app as fastapi_app  # noqa: E402

application = Starlette(
    routes=[
        Mount("/api", fastapi_app),
        Mount("/", django_asgi_app),
    ]
)

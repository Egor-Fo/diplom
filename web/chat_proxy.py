"""
Прокси к chat-сервису с тем же origin (браузер шлёт сюда, Django добавляет Bearer из сессии).
"""
from __future__ import annotations

import json

import httpx
from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.views.decorators.http import require_http_methods


def _bearer(request) -> dict[str, str] | None:
    token = request.session.get("access_token")
    if not token:
        return None
    return {"Authorization": f"Bearer {token}"}


def _forward_response(r: httpx.Response) -> HttpResponse:
    ct = r.headers.get("content-type", "application/json")
    return HttpResponse(r.content, status=r.status_code, content_type=ct)


@require_http_methods(["GET", "POST"])
def proxy_chats(request):
    h = _bearer(request)
    if not h:
        return JsonResponse({"detail": "Требуется вход"}, status=401)
    base = settings.CHAT_SERVICE_URL.rstrip("/")
    url = f"{base}/chats"
    try:
        if request.method == "GET":
            r = httpx.get(url, headers=h, timeout=30.0)
        else:
            body = json.loads(request.body) if request.body else {}
            r = httpx.post(url, headers={**h, "Content-Type": "application/json"}, json=body, timeout=30.0)
    except httpx.RequestError as e:
        return JsonResponse({"detail": str(e)}, status=502)
    return _forward_response(r)


@require_http_methods(["GET", "DELETE"])
def proxy_chat_detail(request, chat_id: str):
    h = _bearer(request)
    if not h:
        return JsonResponse({"detail": "Требуется вход"}, status=401)
    base = settings.CHAT_SERVICE_URL.rstrip("/")
    url = f"{base}/chats/{chat_id}"
    try:
        if request.method == "GET":
            r = httpx.get(url, headers=h, timeout=30.0)
        else:
            r = httpx.delete(url, headers=h, timeout=30.0)
    except httpx.RequestError as e:
        return JsonResponse({"detail": str(e)}, status=502)
    return _forward_response(r)


@require_http_methods(["POST"])
def proxy_chat_messages(request, chat_id: str):
    h = _bearer(request)
    if not h:
        return JsonResponse({"detail": "Требуется вход"}, status=401)
    base = settings.CHAT_SERVICE_URL.rstrip("/")
    url = f"{base}/chats/{chat_id}/messages"
    try:
        body = json.loads(request.body) if request.body else {}
        r = httpx.post(
            url,
            headers={**h, "Content-Type": "application/json"},
            json=body,
            timeout=120.0,
        )
    except httpx.RequestError as e:
        return JsonResponse({"detail": str(e)}, status=502)
    return _forward_response(r)

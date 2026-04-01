from __future__ import annotations

import httpx
from django.conf import settings
from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.generic import FormView, TemplateView, View

from .forms import LoginForm, RegisterForm


class SessionAuthMixin:
    """Доступ только при наличии JWT в сессии (выдан login-сервисом)."""

    def dispatch(self, request, *args, **kwargs):
        if not request.session.get("access_token"):
            return redirect("login")
        return super().dispatch(request, *args, **kwargs)


@method_decorator(ensure_csrf_cookie, name="dispatch")
class ChatView(SessionAuthMixin, TemplateView):
    template_name = "web/chat.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["username"] = self.request.session.get("username", "")
        return ctx


class RegisterView(FormView):
    template_name = "web/register.html"
    form_class = RegisterForm
    success_url = reverse_lazy("chat")

    def dispatch(self, request, *args, **kwargs):
        if request.session.get("access_token"):
            return redirect("chat")
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        base = settings.LOGIN_SERVICE_URL.rstrip("/")
        try:
            r = httpx.post(
                f"{base}/register",
                json={
                    "username": form.cleaned_data["username"].strip(),
                    "password": form.cleaned_data["password1"],
                },
                timeout=15.0,
            )
        except httpx.RequestError as e:
            form.add_error(None, f"Сервис входа недоступен: {e}")
            return self.form_invalid(form)
        if r.status_code == 400:
            err = r.json().get("detail", "Ошибка регистрации")
            form.add_error("username", str(err))
            return self.form_invalid(form)
        if not r.is_success:
            form.add_error(None, r.text or f"Ошибка {r.status_code}")
            return self.form_invalid(form)
        data = r.json()
        self.request.session["access_token"] = data["access_token"]
        self.request.session["username"] = data["username"]
        messages.success(self.request, "Аккаунт создан.")
        return redirect(self.get_success_url())


class AppLoginView(FormView):
    template_name = "web/login.html"
    form_class = LoginForm
    success_url = reverse_lazy("chat")

    def dispatch(self, request, *args, **kwargs):
        if request.session.get("access_token"):
            return redirect("chat")
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        base = settings.LOGIN_SERVICE_URL.rstrip("/")
        try:
            r = httpx.post(
                f"{base}/login",
                json={
                    "username": form.cleaned_data["username"].strip(),
                    "password": form.cleaned_data["password"],
                },
                timeout=15.0,
            )
        except httpx.RequestError as e:
            form.add_error(None, f"Сервис входа недоступен: {e}")
            return self.form_invalid(form)
        if r.status_code == 401:
            form.add_error(None, "Неверный логин или пароль")
            return self.form_invalid(form)
        if not r.is_success:
            form.add_error(None, r.text or f"Ошибка {r.status_code}")
            return self.form_invalid(form)
        data = r.json()
        self.request.session["access_token"] = data["access_token"]
        self.request.session["username"] = data["username"]
        return redirect(self.get_success_url())


class AppLogoutView(View):
    def post(self, request):
        request.session.flush()
        return redirect("login")

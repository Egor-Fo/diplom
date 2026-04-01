# Дипломный проект

Локальная рабочая копия синхронизирована с [GitHub](https://github.com/Egor-Fo/diplom).

## Архитектура (микросервисы)

| Сервис | Порт (по умолчанию) | Роль |
|--------|---------------------|------|
| **web** (Django) | 8000 | BFF: страницы входа/регистрации, UI чатов, прокси `/api/chats/` → chat-сервис |
| **login** | 8001 | Регистрация, вход, JWT (общий секрет `JWT_SECRET` с chat-сервисом) |
| **chat** | 8002 | Чаты и сообщения в своей SQLite; для ответов вызывает GPT-сервис |
| **gpt** | 8003 | Мок LLM (`POST /v1/complete`); позже заменить на реальный API |
| **quiz** | 8004 | Генерация short-answer квизов через Groq/OpenAI-compatible API (`POST /generate-quiz`) |

У одного пользователя может быть **несколько чатов**: создание, удаление, переписка в выбранном чате — через chat-сервис.

## Требования

- Python 3.10+ (рекомендуется 3.12)

## Установка

```bash
cd diplom
pip install -r requirements.txt
python manage.py migrate
```

Базы микросервисов: SQLite в `services/login_service/data/login.db` и `services/chat_service/data/chat.db` (создаются при старте). У Django остаётся свой `db.sqlite3` только для сессий и сообщений фреймворка.

## Запуск через Docker Compose

Один раз поднимает **все** сервисы с нужными `LOGIN_SERVICE_URL` / `CHAT_SERVICE_URL` для web:

```bash
docker compose up --build
```

Интерфейс: **http://localhost:8000**

Переменная `JWT_SECRET` в compose общая для login и chat (обязательно менять в проде).

Для **quiz** задайте `LLM_API_KEY` (Groq или OpenAI-совместимый ключ), иначе `POST /generate-quiz` вернёт 500. Пример переменных: `services/quiz_service/.env.example`.

## Локальный запуск (4+ процесса)

В отдельных терминалах из каталога `diplom`, с **одинаковым** `JWT_SECRET` для login и chat:

```bash
export JWT_SECRET=your-shared-secret

# 1) GPT (мок LLM)
uvicorn services.gpt_service.main:app --host 127.0.0.1 --port 8003

# 2) Login
uvicorn services.login_service.main:app --host 127.0.0.1 --port 8001

# 3) Chat (указывает URL GPT)
GPT_SERVICE_URL=http://127.0.0.1:8003 uvicorn services.chat_service.main:app --host 127.0.0.1 --port 8002

# 4) Web (BFF)
LOGIN_SERVICE_URL=http://127.0.0.1:8001 CHAT_SERVICE_URL=http://127.0.0.1:8002 \
  uvicorn config.asgi:application --host 127.0.0.1 --port 8000 --reload
```

**Quiz (опционально, порт 8004):**

```bash
export LLM_API_KEY=your-groq-or-openai-key
cd services/quiz_service
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8004 --reload
```

Пример запроса:

```bash
curl -sS -X POST http://127.0.0.1:8004/generate-quiz \
  -H "Content-Type: application/json" \
  -d '{"text":"The Sun is a star at the center of the Solar System. Earth orbits the Sun once per year.","num_questions":3,"difficulty":"easy"}'
```

Пример ответа (структура):

```json
{
  "questions": [
    {"question": "What is at the center of the Solar System?", "answer": "The Sun"},
    {"question": "What does Earth orbit?", "answer": "The Sun"}
  ]
}
```

Открыть **http://127.0.0.1:8000** — регистрация, вход, список чатов, сообщения.

## Переменные окружения (web)

| Переменная | По умолчанию | Описание |
|------------|----------------|----------|
| `LOGIN_SERVICE_URL` | `http://127.0.0.1:8001` | Базовый URL login-сервиса |
| `CHAT_SERVICE_URL` | `http://127.0.0.1:8002` | Базовый URL chat-сервиса (прокси с браузера) |
| `DJANGO_SECRET_KEY` | (dev) | Секрет Django |
| `CSRF_TRUSTED_ORIGINS` | пусто | Через запятую, для HTTPS в проде |

После входа JWT хранится в **сессии** браузера; к chat-сервису запросы идут с тем же origin через Django (заголовок `Authorization` подставляется на сервере).

## Прямые эндпоинты микросервисов (отладка)

- Login: `POST /register`, `POST /login`, `GET /health`
- Chat (нужен `Authorization: Bearer <jwt>`): `GET/POST /chats`, `GET/DELETE /chats/{id}`, `POST /chats/{id}/messages`
- GPT: `POST /v1/complete`, `GET /health`
- Quiz: `POST /generate-quiz`, `GET /health` (нужен `LLM_API_KEY`)

## UI

| URL | Описание |
|-----|----------|
| `/register/` | Регистрация (данные в БД login-сервиса) |
| `/login/` | Вход |
| `/logout/` | Выход (POST) |
| `/` | Чаты: список, новый чат, удаление, переписка |

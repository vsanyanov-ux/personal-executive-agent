# 🤖 AGENTS.md — Personal Executive Agent (@Message_Analyst_Bot)
> **Контекстный манифест для AI-агентов, ассистентов и разработчиков**  
> Версия: `1.2.0` | Стандарт: `AEBOP™ / Google ADK / Agentic Engineering`  
> Проект: `Personal Executive Agent` | Telegram: `@Message_Analyst_Bot`

Добро пожаловать в репозиторий **Personal Executive Agent**! Этот файл является главным источником правды для всех AI-агентов (Antigravity, Cursor, Claude Code, Gemini CLI, Copilot) при работе с кодовой базой и поддержке проекта.

---

## 🏛️ 1. Концепция и Архитектура

**Personal Executive Agent** — это персональный исполнительный ассистент руководителя в Telegram.  
Построен по модульной архитектуре **«Один агент — специализированные навыки (Skills)»**.

### ⚡ Ключевые принципы:
* **Полная изоляция от AIDA:** Проект является сугубо личным инструментом и **не смешивается** с корпоративным B2B-контуром платформы AIDA (салоны красоты, недвижимость и т.д.).
* **Приватность и безопасность (Zero Data Leakage):** Доступ к календарю и вычислительным мощностям строго ограничен через белый список Telegram ID владельца.
* **Автономность в РФ:** Все компоненты работают на российском VPS (`<VPS_IP>`), обходят блокировки Telegram API через выделенный IP-маршрут и используют российский LLM-шлюз **AiTunnel**.

---

## 🧩 2. Модульная структура навыков (Skills)

```text
Personal Executive Agent/
├── AGENTS.md                  # Главный контекстный манифест агентов (этот файл)
├── README.md                  # Общее описание проекта
├── bot.py                     # Telegram-бот (aiogram 3), Whitelist Middleware, роутинг
├── Dockerfile                 # Python 3.11-slim + ffmpeg + зависимости
├── docker-compose.yml         # Оркестрация контейнера на VPS с volume-монтированием
├── requirements.txt           # Зависимости проекта
├── setup_calendar.py          # Локальный скрипт OAuth-авторизации Google Календаря
├── google_calendar_token.json # OAuth Refresh Token для Google Calendar API v3
├── core/
│   ├── config.py              # Конфигурация окружения, пути, токены, whitelist
│   └── logger.py              # Централизованное логирование
└── skills/
    ├── voice_analyzer/        # 🎙️ Навык 1: Транскрибация и суммаризация голосовых заметок
    │   ├── __init__.py        # Экспорт функций анализа
    │   ├── transcriber.py     # Локальный faster-whisper (CPU int8) / Cloud Whisper
    │   ├── analyzer.py        # Анализ выжимки через DeepSeek V4 Flash
    │   └── prompts.py         # Промпты для структурирования To-Do и сути
    └── calendar/              # 📅 Навык 2: Умный Google Календарь
        ├── __init__.py        # Фасад навыка (получение расписания, создание событий)
        ├── client.py          # Клиент Google Calendar API v3 (OAuth2, list/insert)
        └── nlp_helper.py      # DeepSeek V4 Flash парсер естественного языка в даты ISO
```

### Подробное описание навыков:

#### 🎙️ Навык 1: Анализ аудио и выжимка задач (`skills/voice_analyzer`)
1. Принимает голосовые сообщения, аудиофайлы и кружки любой длины.
2. Транскрибирует аудио локально на CPU сервера через `faster-whisper` (модель `base`, квантование `int8`). При наличии ключа OpenAI умеет переключаться на облачный Whisper.
3. Передаёт текст в **DeepSeek V4 Flash** через AiTunnel.
4. Возвращает структурированный ответ:
   * **📌 Суть сообщения:** 1–2 предложения без «воды».
   * **📋 Список задач (To-Do):** конкретные шаги, поручения, дедлайны.
   * **💡 Важные детали и договорённости:** цифры, условия, факты.

#### 📅 Навык 2: Умный Google Календарь (`skills/calendar`)
1. Подключён к реальному Google Календарю через Google Calendar API v3.
2. Использует токен с долгосрочным `refresh_token` (`https://www.googleapis.com/auth/calendar`).
3. Поддерживает команды `/calendar` (расписание на сегодня/завтра) и `/add_event`.
4. **NLP-распознавание естественной речи:**
   * Понимает фразы: *«Что у меня сегодня?»*, *«Какие планы на пятницу?»*, *«Когда у меня следующее событие?»*, *«Запиши встречу с партнером завтра в 16:00»*.
   * Промпт учитывает текущую дату и время по Москве (Europe/Moscow, UTC+3) и день недели.
   * Парсер экранирован от тегов рассуждений `<think>...</think>` и извлекает чистый JSON.

> [!NOTE]
> Навык **Notion** не используется и исключён из состава агента.

---

## 🔒 3. Безопасность и Приватность (Whitelist Security)

В `bot.py` реализован глобальный middleware `WhitelistMiddleware`, перехватывающий все апдейты:
```python
class WhitelistMiddleware(BaseMiddleware):
    async def __call__(self, handler, event: TelegramObject, data: dict):
        user = data.get("event_from_user")
        if ALLOWED_TELEGRAM_USER_IDS and user.id not in ALLOWED_TELEGRAM_USER_IDS:
            # Блокировка доступа посторонним
            return
        return await handler(event, data)
```
* Переменная `ALLOWED_TELEGRAM_USER_IDS` задаётся в `.env` (через запятую указываются разрешённые Telegram ID владельцев).
* Посторонние пользователи не могут просмотреть календарь, создать встречу или израсходовать лимиты CPU/AiTunnel.

---

## 🛠️ 4. Инфраструктура и Runbook (VPS)

* **Хост:** Российский VPS `<VPS_IP>` (Ubuntu 22.04 LTS).
* **Пользователь:** `<SSH_USER>`, авторизация по SSH-ключу `~/.ssh/id_ed25519`.
* **Путь на сервере:** `/app/executive-agent`.
* **Контейнер Docker:** `executive-agent-bot`.

### Полезные команды для управления:
```bash
# Просмотр статуса контейнера на VPS
ssh -i ~/.ssh/id_ed25519 <SSH_USER>@<VPS_IP> "docker ps --filter name=executive-agent-bot"

# Просмотр логов в реальном времени
ssh -i ~/.ssh/id_ed25519 <SSH_USER>@<VPS_IP> "docker logs -f --tail 50 executive-agent-bot"

# Перезапуск бота после обновления кода
ssh -i ~/.ssh/id_ed25519 <SSH_USER>@<VPS_IP> "docker restart executive-agent-bot"

# Синхронизация измененных файлов на VPS (PowerShell)
scp -i ~/.ssh/id_ed25519 ".\bot.py" <SSH_USER>@<VPS_IP>:/app/executive-agent/bot.py
```

---

## ⚡ 5. Золотые правила (Golden Rules) для AI-агентов

1. **Skill-First Architecture:** Новые возможности добавляются исключительно как изолированные модули в директорию `skills/<имя_навыка>/` с чистым интерфейсом наружу.
2. **Никакого Notion:** Интеграция с Notion не требуется и не должна предлагаться пользователю.
3. **Безопасность скоупов Google:** При обновлении Google API использовать строго зарегистрированный скоуп `https://www.googleapis.com/auth/calendar` (без `calendar.events`, вызывающего Error 403 restricted_client).
4. **Устойчивость парсеров LLM:** Всегда очищать ответы рассуждающих моделей (DeepSeek R1/V4) от тегов `<think>...</think>` и извлекать JSON через `re.search(r"\{.*\}", text, flags=re.DOTALL)`.
5. **Сохранение приватности:** Никогда не отключать `WhitelistMiddleware`. Любые публичные доработки согласовывать отдельно.

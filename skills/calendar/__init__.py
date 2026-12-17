from datetime import datetime, timedelta, time
import zoneinfo
from typing import Optional

from skills.calendar.client import (
    is_authenticated,
    list_events,
    create_event,
    format_events,
    MSK_TZ,
    TOKEN_PATH
)
from skills.calendar.nlp_helper import parse_calendar_intent

async def get_today_and_tomorrow_summary() -> str:
    """Returns formatted agenda for today and tomorrow."""
    if not is_authenticated():
        return (
            "⚠️ **Google Календарь не подключен.**\n\n"
            "Для подключения календаря выполните первичную авторизацию через скрипт `python setup_calendar.py` "
            "или передайте `google_calendar_token.json`."
        )

    now = datetime.now(MSK_TZ)
    start_today = datetime.combine(now.date(), time.min, tzinfo=MSK_TZ)
    end_tomorrow = datetime.combine(now.date() + timedelta(days=2), time.min, tzinfo=MSK_TZ)

    events = list_events(start_today, end_tomorrow)
    today_date_str = now.strftime("%d.%m")
    return format_events(events, title_prefix=f"📅 Расписание на сегодня и завтра (с {today_date_str})")

async def handle_calendar_query_or_create(text: str) -> Optional[str]:
    """
    Parses natural language user message. If it relates to calendar,
    executes action and returns message for Telegram. If not, returns None.
    """
    intent = await parse_calendar_intent(text)
    action = intent.get("action", "none")

    if action == "none":
        return None

    if not is_authenticated():
        return (
            "⚠️ **Google Календарь пока не подключен.**\n\n"
            "Чтобы я мог проверять ваши встречи и добавлять события, подключите аккаунт Google."
        )

    if action == "list":
        try:
            start_str = intent.get("start_dt")
            end_str = intent.get("end_dt")
            title_prefix = intent.get("title_prefix", "📅 События")

            start_dt = datetime.fromisoformat(start_str) if start_str else datetime.now(MSK_TZ)
            end_dt = datetime.fromisoformat(end_str) if end_str else start_dt + timedelta(days=1)

            events = list_events(start_dt, end_dt)
            return format_events(events, title_prefix=title_prefix)
        except Exception as e:
            return f"❌ Ошибка получения событий календаря: `{str(e)}`"

    if action == "create":
        try:
            summary = intent.get("summary", "Новая встреча")
            start_str = intent.get("start_dt")
            end_str = intent.get("end_dt")
            description = intent.get("description", "")

            if not start_str or not end_str:
                return "⚠️ Не удалось определить время встречи. Уточните, пожалуйста: день и время."

            start_dt = datetime.fromisoformat(start_str)
            end_dt = datetime.fromisoformat(end_str)

            event = create_event(summary=summary, start_dt=start_dt, end_dt=end_dt, description=description)
            if not event:
                return "❌ Не удалось создать событие в Google Календаре. Проверьте права доступа."

            time_display = f"{start_dt.strftime('%d.%m.%Y с %H:%M')} до {end_dt.strftime('%H:%M')}"
            link = event.get("htmlLink", "")

            res = (
                f"✅ **Событие успешно создано в Google Календаре!**\n\n"
                f"📌 **{summary}**\n"
                f"⏰ **Время:** {time_display}\n"
            )
            if description:
                res += f"📝 **Детали:** {description}\n"
            if link:
                res += f"\n🔗 [Открыть в Google Календаре]({link})"

            return res
        except Exception as e:
            return f"❌ Ошибка создания события в календаре: `{str(e)}`"

    return None

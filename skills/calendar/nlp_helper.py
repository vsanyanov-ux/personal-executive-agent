import json
import re
from datetime import datetime, timedelta
import zoneinfo
from openai import AsyncOpenAI

from core.config import (
    AITUNNEL_API_KEY,
    AITUNNEL_BASE_URL,
    AITUNNEL_MODEL,
)
from core.logger import logger

MSK_TZ = zoneinfo.ZoneInfo("Europe/Moscow")

CALENDAR_PARSER_SYSTEM_PROMPT = """
Ты — AI-модуль распознавания команд для Google Календаря персонального исполнительного ассистента.
Текущее точное время и дата пользователя (Europe/Moscow, UTC+3): {current_datetime}.
Сегодняшний день недели: {day_of_week}.

Твоя задача — проанализировать входящее сообщение пользователя и определить, относится ли оно к Google Календарю:
1. Запрос расписания / событий (например: "что у меня сегодня?", "какие встречи завтра?", "планы на пятницу", "покажи календарь", "когда у меня следующее событие?", "какая ближайшая встреча?", "что следующее в календаре?").
2. Создание / запись события (например: "поставь созвон с инвестором завтра в 14:00", "запиши встречу в пятницу с 12 до 13", "добавь напоминание к 18:00").

Если сообщение НЕ относится к календарю (например, просто мысль, длинный текст для анализа задач, лекция, отвлеченный вопрос) — верни action: "none".

Отвечай СТРОГО валидным JSON-объектом без лишнего текста, markdown-тегов и рассуждений:
Формат ответа:
1. Для просмотра расписания:
{
  "action": "list",
  "start_dt": "YYYY-MM-DDTHH:MM:SS+03:00",
  "end_dt": "YYYY-MM-DDTHH:MM:SS+03:00",
  "title_prefix": "📅 События на сегодня (29 ноября)"
}
*Примечание: Если пользователь спрашивает про "следующее событие", "ближайшую встречу" или события без указания точного дня, ищи от текущего момента на 14 дней вперед, а title_prefix сделай "📅 Ближайшие события".

2. Для создания события:
{
  "action": "create",
  "summary": "Название встречи",
  "description": "Дополнительные детали",
  "start_dt": "YYYY-MM-DDTHH:MM:SS+03:00",
  "end_dt": "YYYY-MM-DDTHH:MM:SS+03:00"
}
Если длительность встречи не указана, сделай её по умолчанию 1 час.

3. Если не относится к календарю:
{
  "action": "none"
}
"""

async def parse_calendar_intent(text: str) -> dict:
    """Uses DeepSeek V4 Flash to determine calendar intent and parse dates/times."""
    if not text or len(text.strip()) < 3:
        return {"action": "none"}

    try:
        now_msk = datetime.now(MSK_TZ)
        days_ru = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]
        day_of_week = days_ru[now_msk.weekday()]
        formatted_now = now_msk.strftime("%Y-%m-%d %H:%M:%S")

        prompt = (
            CALENDAR_PARSER_SYSTEM_PROMPT
            .replace("{current_datetime}", formatted_now)
            .replace("{day_of_week}", day_of_week)
        )

        client = AsyncOpenAI(api_key=AITUNNEL_API_KEY, base_url=AITUNNEL_BASE_URL)
        response = await client.chat.completions.create(
            model=AITUNNEL_MODEL or "deepseek-v4-flash",
            messages=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": text}
            ],
            temperature=0.1,
            max_tokens=800
        )

        msg = response.choices[0].message
        content = msg.content or ""

        # Check for reasoning field if content is empty
        if not content.strip():
            content = getattr(msg, "reasoning_content", "") or getattr(msg, "reasoning", "") or ""

        # 1. Clean <think>...</think> tags from thinking models
        content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL).strip()

        # 2. Extract JSON object bounded by outermost { ... }
        json_match = re.search(r"\{.*\}", content, flags=re.DOTALL)
        if json_match:
            clean_json = json_match.group(0).strip()
            data = json.loads(clean_json)
            logger.info(f"Parsed calendar intent: {data.get('action')} for query '{text[:40]}'")
            return data

        # Fallback if no JSON brackets found
        if content.strip().startswith("{") and content.strip().endswith("}"):
            data = json.loads(content.strip())
            return data

        logger.warning(f"No JSON object found in LLM intent response: {content[:100]}")
        return {"action": "none"}
    except Exception as e:
        logger.error(f"Failed to parse calendar intent with LLM: {e}")
        return {"action": "none"}

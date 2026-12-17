import re
from openai import AsyncOpenAI
from core.config import (
    AITUNNEL_API_KEY,
    AITUNNEL_BASE_URL,
    AITUNNEL_MODEL,
)
from core.logger import logger
from skills.voice_analyzer.prompts import VOICE_ANALYSIS_SYSTEM_PROMPT

async def analyze_transcript(transcript: str) -> str:
    """
    Analyzes voice transcript and extracts summary + To-Do tasks
    using AiTunnel (DeepSeek V4 Flash).
    """
    if not transcript or not transcript.strip():
        return "⚠️ Не удалось распознать речь в сообщении."

    model_to_use = AITUNNEL_MODEL or "deepseek-v4-flash"
    logger.info(f"Analyzing transcript ({len(transcript)} chars) with AiTunnel model '{model_to_use}'")

    if not AITUNNEL_API_KEY:
        logger.error("AITUNNEL_API_KEY is not set in .env!")
        return "❌ Ошибка конфигурации: AITUNNEL_API_KEY не задан в .env."

    try:
        client = AsyncOpenAI(
            api_key=AITUNNEL_API_KEY,
            base_url=AITUNNEL_BASE_URL
        )

        response = await client.chat.completions.create(
            model=model_to_use,
            messages=[
                {"role": "system", "content": VOICE_ANALYSIS_SYSTEM_PROMPT},
                {"role": "user", "content": f"Текст голосового сообщения:\n\n{transcript}"}
            ],
            max_tokens=4096,
            temperature=0.3
        )

        choice = response.choices[0]
        content = (choice.message.content or "").strip()

        # Strip <think>...</think> reasoning tags if present in content
        content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL).strip()

        # Fallback for models returning output in reasoning or empty content
        if not content and hasattr(choice.message, "reasoning") and choice.message.reasoning:
            logger.warning(
                f"Content empty (finish_reason={choice.finish_reason}), falling back to reasoning output from {model_to_use}"
            )
            content = choice.message.reasoning.strip()

        if not content:
            return "⚠️ Модель вернула пустой ответ. Попробуйте еще раз."

        return content.strip()

    except Exception as e:
        logger.error(f"AiTunnel API call failed for model {model_to_use}: {e}", exc_info=True)
        return f"❌ Ошибка анализа через AiTunnel ({model_to_use}): `{str(e)}`"

import os
import asyncio
from pathlib import Path
from aiogram import Bot, Dispatcher, F, BaseMiddleware
from aiogram.types import Message, TelegramObject
from aiogram.filters import Command
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest

from core.config import (
    TELEGRAM_BOT_TOKEN,
    DOWNLOADS_DIR,
    AITUNNEL_MODEL,
    ALLOWED_TELEGRAM_USER_IDS,
)
from aiogram.types import BotCommand
from core.logger import logger
from skills.voice_analyzer import transcribe_voice, analyze_transcript
from skills.calendar import (
    get_today_and_tomorrow_summary,
    handle_calendar_query_or_create,
    is_authenticated as is_calendar_authenticated,
)

if not TELEGRAM_BOT_TOKEN:
    logger.warning("TELEGRAM_BOT_TOKEN is not set! Please check .env file.")

bot = Bot(token=TELEGRAM_BOT_TOKEN) if TELEGRAM_BOT_TOKEN else None
dp = Dispatcher()

class WhitelistMiddleware(BaseMiddleware):
    """Protects personal calendar data and AI compute from unauthorized users."""
    async def __call__(self, handler, event: TelegramObject, data: dict):
        user = data.get("event_from_user")
        if not user:
            return await handler(event, data)

        if ALLOWED_TELEGRAM_USER_IDS and user.id not in ALLOWED_TELEGRAM_USER_IDS:
            logger.warning(
                f"Unauthorized access blocked: user_id={user.id}, username=@{user.username}, name='{user.full_name}'"
            )
            if isinstance(event, Message):
                await event.answer(
                    "🔒 **Доступ ограничен**\n\n"
                    "Это персональный исполнительный ассистент (*Personal Executive Agent*). "
                    "Бот работает в приватном режиме и доступен только владельцу.\n\n"
                    f"Ваш Telegram ID: `{user.id}`",
                    parse_mode=ParseMode.MARKDOWN
                )
            return

        return await handler(event, data)

dp.message.outer_middleware(WhitelistMiddleware())

TELEGRAM_MAX_MESSAGE_LENGTH = 4000


def split_telegram_message(text: str, max_length: int = TELEGRAM_MAX_MESSAGE_LENGTH) -> list[str]:
    """Split a long message into chunks within Telegram's 4096-char limit."""
    if not text:
        return [""]
    if len(text) <= max_length:
        return [text]

    chunks: list[str] = []
    remaining = text
    min_split = max_length // 2

    while len(remaining) > max_length:
        window = remaining[:max_length]
        split_at = -1
        for sep in ("\n\n", "\n", " "):
            idx = window.rfind(sep)
            if idx >= min_split:
                split_at = idx + len(sep)
                break
        if split_at == -1:
            split_at = max_length

        chunk = remaining[:split_at].rstrip()
        if chunk:
            chunks.append(chunk)
        remaining = remaining[split_at:].lstrip()

    if remaining:
        chunks.append(remaining)

    return chunks or [text[:max_length]]


async def send_long_message(
    message: Message,
    text: str,
    status_msg: Message | None = None,
    parse_mode: str | None = ParseMode.MARKDOWN,
    disable_web_page_preview: bool = False,
) -> None:
    """Send or edit a potentially long message, splitting into chunks and falling back to plain text on Markdown errors."""
    chunks = split_telegram_message(text)
    for idx, chunk in enumerate(chunks):
        use_edit = idx == 0 and status_msg is not None
        try:
            if use_edit:
                await status_msg.edit_text(
                    chunk,
                    parse_mode=parse_mode,
                    disable_web_page_preview=disable_web_page_preview,
                )
            else:
                await message.answer(
                    chunk,
                    parse_mode=parse_mode,
                    disable_web_page_preview=disable_web_page_preview,
                )
        except TelegramBadRequest as e:
            if parse_mode is not None and "can't parse entities" in str(e).lower():
                logger.warning(f"Markdown parse failed for chunk {idx + 1}/{len(chunks)}, retrying as plain text: {e}")
                if use_edit:
                    await status_msg.edit_text(
                        chunk,
                        parse_mode=None,
                        disable_web_page_preview=disable_web_page_preview,
                    )
                else:
                    await message.answer(
                        chunk,
                        parse_mode=None,
                        disable_web_page_preview=disable_web_page_preview,
                    )
            else:
                raise

@dp.message(Command("start"))
async def cmd_start(message: Message):
    text = (
        "👋 **Привет! Я твой Personal Executive Assistant.**\n\n"
        "Я создан для того, чтобы беречь ваше время и объединять работу с задачами и расписанием в одном окне.\n\n"
        "🎙 **Навык 1: Анализ аудио и выжимка задач**\n"
        "• Отправьте голосовое сообщение или аудиофайл любой длины.\n"
        "• Я переведу его в текст (Whisper), срежу «воду» и соберу конкретный список To-Do.\n\n"
        "📅 **Навык 2: Умный Google Календарь**\n"
        "• Спросите: _«Что у меня на сегодня?»_ или _«Какие встречи завтра?»_ (команда /calendar).\n"
        "• Попросите: _«Запиши созвон с партнером завтра в 15:00»_ — я создам событие прямо в календаре.\n\n"
        "🚀 **Попробуйте прямо сейчас:**\n"
        "Запишите голосовое или отправьте /calendar!"
    )
    await message.answer(text, parse_mode=ParseMode.MARKDOWN)

@dp.message(Command("help"))
async def cmd_help(message: Message):
    text = (
        "💡 **Как работать с ассистентом:**\n\n"
        "🎙 **Аудио и заметки:**\n"
        "• **Голосовое:** запишите мысль на ходу — получите сухой остаток и To-Do чек-лист.\n"
        "• **Пересылка:** перешлите аудиосообщение от клиента или коллеги из другого чата.\n"
        "• **Длинный текст:** пришлите большую простыню текста для суммаризации.\n\n"
        "📅 **Google Календарь:**\n"
        "• /calendar — Показать расписание на сегодня и завтра.\n"
        "• На естественном языке: _«Какие планы на пятницу?»_ или _«Поставь встречу 1 декабря в 14:00»_.\n"
        "• /add_event <описание> — Быстрое добавление встречи.\n\n"
        "⚙️ **Служебные команды:**\n"
        "/status — Состояние подключенных навыков и нейросети"
    )
    await message.answer(text, parse_mode=ParseMode.MARKDOWN)

@dp.message(Command("status"))
async def cmd_status(message: Message):
    cal_status = "✅ Подключен и активен" if is_calendar_authenticated() else "⚠️ Ожидает авторизации (setup_calendar.py)"
    text = (
        "⚙️ **Статус системы Personal Executive Agent:**\n\n"
        "🟢 **Сервер:** Активно (Docker / Russian VPS)\n"
        f"🤖 **Нейросеть анализа:** AiTunnel (`{AITUNNEL_MODEL}`)\n"
        "🎙 **Распознавание речи:** Whisper (Dual-Mode: Cloud / CPU)\n"
        "✅ **Навык 1:** Выжимка и To-Do анализ аудио/текста\n"
        f"📅 **Навык 2:** Google Календарь ({cal_status})"
    )
    await message.answer(text, parse_mode=ParseMode.MARKDOWN)

@dp.message(Command("calendar"))
async def cmd_calendar(message: Message):
    status_msg = await message.answer("🔄 Запрашиваю события из Google Календаря...")
    summary = await get_today_and_tomorrow_summary()
    await send_long_message(
        message, summary, status_msg=status_msg, parse_mode=ParseMode.MARKDOWN, disable_web_page_preview=True
    )

@dp.message(Command("add_event"))
async def cmd_add_event(message: Message):
    args = message.text.replace("/add_event", "").strip()
    if not args:
        await message.answer(
            "💡 Укажите детали события, например:\n`/add_event Завтра в 15:00 созвон с инвестором`",
            parse_mode=ParseMode.MARKDOWN
        )
        return
    status_msg = await message.answer("⏳ Создаю событие в календаре...")
    res = await handle_calendar_query_or_create(args)
    if res:
        await send_long_message(
            message, res, status_msg=status_msg, parse_mode=ParseMode.MARKDOWN, disable_web_page_preview=True
        )
    else:
        await status_msg.edit_text("⚠️ Не удалось разобрать дату или время события. Уточните, пожалуйста.")

@dp.message(F.voice)
async def handle_voice(message: Message):
    status_msg = await message.answer("⏳ Скачиваю аудиосообщение...")
    file_id = message.voice.file_id
    file_path = DOWNLOADS_DIR / f"{file_id}.ogg"

    try:
        # 1. Скачивание аудио
        file_info = await bot.get_file(file_id)
        await bot.download_file(file_info.file_path, destination=file_path)

        # 2. Транскрибация речи
        await status_msg.edit_text("🎧 Перевожу голос в текст (Whisper)...")
        transcript = await transcribe_voice(file_path)

        # 3. Анализ сути и задач
        await status_msg.edit_text("🧠 Анализирую суть и формирую задачи...")
        analysis = await analyze_transcript(transcript)

        # 4. Формирование финального ответа
        display_transcript = transcript if len(transcript) <= 600 else transcript[:600] + "..."
        final_text = (
            f"🗣 **Оригинал (расшифровка):**\n"
            f"_{display_transcript}_\n\n"
            f"━━━━━━━━━━━━━━━━━━━━\n\n"
            f"{analysis}"
        )
        await send_long_message(message, final_text, status_msg=status_msg, parse_mode=ParseMode.MARKDOWN)

    except Exception as e:
        logger.error(f"Error handling voice message: {e}", exc_info=True)
        await status_msg.edit_text(
            f"❌ Не удалось обработать аудио\n\n"
            f"Ошибка: {str(e)[:1000]}\n"
            f"Пожалуйста, попробуйте еще раз."
        )
    finally:
        if file_path.exists():
            try:
                os.remove(file_path)
            except Exception as ex:
                logger.warning(f"Failed to remove temp file {file_path}: {ex}")

@dp.message(F.audio)
async def handle_audio(message: Message):
    status_msg = await message.answer("⏳ Скачиваю аудиофайл...")
    file_id = message.audio.file_id
    file_ext = Path(message.audio.file_name or "audio.mp3").suffix or ".mp3"
    file_path = DOWNLOADS_DIR / f"{file_id}{file_ext}"

    try:
        file_info = await bot.get_file(file_id)
        await bot.download_file(file_info.file_path, destination=file_path)

        await status_msg.edit_text("🎧 Перевожу аудиофайл в текст...")
        transcript = await transcribe_voice(file_path)

        await status_msg.edit_text("🧠 Анализирую суть и формирую задачи...")
        analysis = await analyze_transcript(transcript)

        final_text = (
            f"🎵 **Аудиозапись:** `{message.audio.file_name or 'Запись'}`\n\n"
            f"🗣 **Транскрипция:**\n_{transcript[:600]}_\n\n"
            f"━━━━━━━━━━━━━━━━━━━━\n\n"
            f"{analysis}"
        )
        await send_long_message(message, final_text, status_msg=status_msg, parse_mode=ParseMode.MARKDOWN)
    except Exception as e:
        logger.error(f"Error handling audio file: {e}", exc_info=True)
        await status_msg.edit_text(f"❌ Ошибка при обработке аудиофайла: {str(e)[:1000]}")
    finally:
        if file_path.exists():
            try:
                os.remove(file_path)
            except: pass

@dp.message(F.text & ~F.command)
async def handle_text(message: Message):
    user_text = message.text.strip()

    # 1. Проверяем запрос к Google Календарю на естественном языке
    try:
        cal_res = await handle_calendar_query_or_create(user_text)
        if cal_res:
            await send_long_message(
                message, cal_res, parse_mode=ParseMode.MARKDOWN, disable_web_page_preview=True
            )
            return
    except Exception as e:
        logger.error(f"Error handling calendar query: {e}", exc_info=True)

    # 2. Проверяем, упоминается ли календарь (фоллбэк, если LLM не выделил точные даты)
    calendar_keywords = ["календар", "встреч", "расписани", "план на", "событи"]
    if any(kw in user_text.lower() for kw in calendar_keywords):
        logger.info(f"Fallback calendar summary triggered for: {user_text}")
        summary = await get_today_and_tomorrow_summary()
        await send_long_message(
            message,
            f"📅 Похоже, вы спрашиваете о расписании:\n\n{summary}",
            parse_mode=ParseMode.MARKDOWN,
            disable_web_page_preview=True,
        )
        return

    # 3. Анализ входящего текста и формирование задач (To-Do)
    # Запускаем только если это пересланное сообщение, или длинный текст (заметка/транскрипт от 150 символов)
    is_forwarded = bool(message.forward_origin)
    is_long_text = len(user_text) >= 150

    if not is_forwarded and not is_long_text:
        # Для коротких обычных реплик не спамим шаблонным "Анализ сообщения"
        return

    status_msg = await message.answer("🧠 Анализирую текст и формирую задачи...")
    try:
        analysis = await analyze_transcript(user_text)
        final_text = (
            f"📝 **Анализ сообщения:**\n\n"
            f"{analysis}"
        )
        await send_long_message(message, final_text, status_msg=status_msg, parse_mode=ParseMode.MARKDOWN)
    except Exception as e:
        logger.error(f"Error analyzing text: {e}", exc_info=True)
        await status_msg.edit_text(f"❌ Ошибка анализа текста: {str(e)[:1000]}")

async def set_bot_commands():
    """Регистрирует команды бота в Telegram, чтобы они отображались в меню /."""
    commands = [
        BotCommand(command="start", description="Запустить бота и краткая справка"),
        BotCommand(command="help", description="Как работать с ассистентом"),
        BotCommand(command="status", description="Статус навыков и нейросети"),
        BotCommand(command="calendar", description="Расписание на сегодня и завтра"),
        BotCommand(command="add_event", description="Добавить событие в календарь"),
    ]
    await bot.set_my_commands(commands)
    logger.info("Bot commands registered in Telegram menu")


async def main():
    if not bot:
        logger.error("Bot instance not initialized! Set TELEGRAM_BOT_TOKEN in .env.")
        return
    await bot.delete_webhook(drop_pending_updates=True)
    await set_bot_commands()
    logger.info("Starting Personal Executive Agent Telegram Bot polling...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())

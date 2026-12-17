import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env file
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

# Telegram
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()

# AI Tunnel Configuration (Primary LLM Engine: DeepSeek V4 Flash)
AITUNNEL_API_KEY = os.getenv("AITUNNEL_API_KEY", "").strip()
AITUNNEL_BASE_URL = os.getenv("AITUNNEL_BASE_URL", "https://api.aitunnel.ru/v1").strip()
AITUNNEL_MODEL = os.getenv("AITUNNEL_MODEL", "deepseek-v4-flash").strip()

# Whisper / OpenAI Configuration (Optional Cloud STT, otherwise faster-whisper CPU is used)
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").strip()
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "whisper-1").strip()
PROXY_URL = os.getenv("PROXY_URL", "").strip()

# Storage
DOWNLOADS_DIR = BASE_DIR / "downloads"
DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)

# Whitelist Security (Personal Executive Agent access control)
raw_allowed_users = os.getenv("ALLOWED_TELEGRAM_USER_IDS", "504826449,1424993494").strip()
ALLOWED_TELEGRAM_USER_IDS = [
    int(uid.strip()) for uid in raw_allowed_users.split(",") if uid.strip().isdigit()
]

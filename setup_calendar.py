import os
import sys
import subprocess
from pathlib import Path
from google_auth_oauthlib.flow import InstalledAppFlow

# Force unbuffered output so the link appears immediately
sys.stdout.reconfigure(line_buffering=True)

BASE_DIR = Path(__file__).resolve().parent
TOKEN_FILE = BASE_DIR / "google_calendar_token.json"

# Google Calendar OAuth Scopes (строго зарегистрированный скоуп клиента)
SCOPES = [
    "https://www.googleapis.com/auth/calendar",
]

# Client configuration
CLIENT_CONFIG = {
    "installed": {
        "client_id": "1071006060591-tmhssin2h21lcre235vtolojh4g403ep.apps.googleusercontent.com",
        "client_secret": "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",
        "auth_uri": "https://accounts.google.com/o/oauth2/v2/auth",
        "token_uri": "https://oauth2.googleapis.com/token",
    }
}

def authenticate():
    print("🚀 Запуск авторизации Google Calendar для Personal Executive Agent...")
    print("👉 Открываем окно браузера для входа в Google...")

    flow = InstalledAppFlow.from_client_config(CLIENT_CONFIG, SCOPES)
    creds = flow.run_local_server(port=0, prompt="consent", access_type="offline")

    with open(TOKEN_FILE, "w", encoding="utf-8") as f:
        f.write(creds.to_json())

    print(f"\n✅ Токен успешно получен и сохранен в: {TOKEN_FILE}")

    # Опционально: автоматическая загрузка на VPS (если задана переменная VPS_IP)
    vps_ip = os.getenv("VPS_IP", "").strip()
    vps_user = os.getenv("VPS_USER", "ubuntu").strip()
    if not vps_ip:
        print("\nℹ️ Переменная VPS_IP не задана — токен сохранён только локально.")
        return

    print(f"\n📤 Синхронизируем токен с российским VPS ({vps_ip})...")
    try:
        cmd = f'scp -i ~/.ssh/id_ed25519 -o BatchMode=yes "{TOKEN_FILE}" {vps_user}@{vps_ip}:/app/executive-agent/google_calendar_token.json'
        res = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        if res.returncode == 0:
            print("✅ Токен успешно доставлен в контейнер на VPS!")
            # Перезапуск бота на VPS
            subprocess.run(f'ssh -i ~/.ssh/id_ed25519 {vps_user}@{vps_ip} "docker restart executive-agent-bot"', shell=True)
            print("🎉 Бот на сервере перезапущен и теперь подключен к Google Календарю!")
        else:
            print(f"⚠️ Не удалось автоматически передать на VPS: {res.stderr}")
    except Exception as e:
        print(f"⚠️ Ошибка синхронизации с сервером: {e}")

if __name__ == "__main__":
    authenticate()

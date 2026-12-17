import os
import json
from datetime import datetime, date, timedelta, time
from pathlib import Path
from typing import List, Dict, Any, Optional
import zoneinfo

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from core.config import BASE_DIR
from core.logger import logger

TOKEN_PATH = BASE_DIR / "google_calendar_token.json"
MSK_TZ = zoneinfo.ZoneInfo("Europe/Moscow")

def get_credentials() -> Optional[Credentials]:
    """Loads and refreshes OAuth2 credentials from token file."""
    if not TOKEN_PATH.exists():
        logger.warning(f"Google Calendar token file not found at {TOKEN_PATH}")
        return None

    try:
        creds = Credentials.from_authorized_user_file(str(TOKEN_PATH))
        if creds and creds.expired and creds.refresh_token:
            logger.info("Refreshing expired Google Calendar access token...")
            creds.refresh(Request())
            # Save refreshed credentials
            with open(TOKEN_PATH, "w", encoding="utf-8") as f:
                f.write(creds.to_json())
            logger.info("Google Calendar access token refreshed and saved.")
        return creds
    except Exception as e:
        logger.error(f"Error loading Google Calendar credentials: {e}", exc_info=True)
        return None

def is_authenticated() -> bool:
    """Checks if Google Calendar credentials exist and are valid."""
    creds = get_credentials()
    return creds is not None and creds.valid

def get_calendar_service():
    """Builds and returns Google Calendar v3 service."""
    creds = get_credentials()
    if not creds:
        return None
    return build("calendar", "v3", credentials=creds, cache_discovery=False)

def list_events(start_dt: datetime, end_dt: datetime, calendar_id: str = "primary", max_results: int = 20) -> List[Dict[str, Any]]:
    """Fetches events between start_dt and end_dt."""
    service = get_calendar_service()
    if not service:
        return []

    try:
        # Convert to RFC3339 strings
        time_min = start_dt.isoformat()
        time_max = end_dt.isoformat()

        logger.info(f"Fetching Google Calendar events from {time_min} to {time_max}")
        events_result = service.events().list(
            calendarId=calendar_id,
            timeMin=time_min,
            timeMax=time_max,
            singleEvents=True,
            orderBy="startTime",
            maxResults=max_results
        ).execute()

        return events_result.get("items", [])
    except Exception as e:
        logger.error(f"Failed to fetch calendar events: {e}", exc_info=True)
        return []

def create_event(
    summary: str,
    start_dt: datetime,
    end_dt: datetime,
    description: str = "",
    calendar_id: str = "primary"
) -> Optional[Dict[str, Any]]:
    """Creates a new event in Google Calendar."""
    service = get_calendar_service()
    if not service:
        return None

    try:
        body = {
            "summary": summary,
            "description": description,
            "start": {
                "dateTime": start_dt.isoformat(),
                "timeZone": "Europe/Moscow",
            },
            "end": {
                "dateTime": end_dt.isoformat(),
                "timeZone": "Europe/Moscow",
            },
        }

        logger.info(f"Creating event '{summary}' from {start_dt} to {end_dt}")
        event = service.events().insert(calendarId=calendar_id, body=body).execute()
        logger.info(f"Event created successfully: id={event.get('id')}, link={event.get('htmlLink')}")
        return event
    except Exception as e:
        logger.error(f"Failed to create calendar event: {e}", exc_info=True)
        return None

def format_events(events: List[Dict[str, Any]], title_prefix: str = "📅 Расписание") -> str:
    """Formats event list into readable Markdown for Telegram."""
    if not events:
        if "ближайш" in title_prefix.lower():
            return f"{title_prefix}:\n\nВ ближайшее время встреч и событий не запланировано. Свободно! 🎉"
        return f"{title_prefix}:\n\nСобытий и встреч не запланировано. Свободный день! 🎉"

    lines = [f"{title_prefix} ({len(events)} событий):\n"]
    for i, ev in enumerate(events, 1):
        summary = ev.get("summary", "Без названия")
        start = ev.get("start", {})
        dt_str = start.get("dateTime") or start.get("date")

        if dt_str:
            try:
                # Full datetime: e.g. 2026-11-29T14:00:00+03:00
                if "T" in dt_str:
                    dt = datetime.fromisoformat(dt_str)
                    time_part = dt.strftime("%H:%M")
                    date_part = dt.strftime("%d.%m")
                    time_display = f"⏰ {time_part} ({date_part})"
                else:
                    # All day event: 2026-11-29
                    time_display = "🗓 Весь день"
            except:
                time_display = f"⏰ {dt_str}"
        else:
            time_display = "⏰ Время не указано"

        link = ev.get("htmlLink", "")
        if link:
            lines.append(f"{i}. **[{summary}]({link})** — {time_display}")
        else:
            lines.append(f"{i}. **{summary}** — {time_display}")

        desc = ev.get("description", "").strip()
        if desc:
            # First line of description if short
            short_desc = desc.split("\n")[0][:60]
            lines.append(f"   _{short_desc}_")

    return "\n".join(lines)

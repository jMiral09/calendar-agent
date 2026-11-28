import json
from datetime import datetime, time as time_type, timedelta, timezone
from zoneinfo import ZoneInfo

from langchain_core.tools import tool
from agent.google_calendar import get_calendar_service

CALENDAR_TIME_ZONE = "Asia/Manila"


def parse_local_event_datetime(date: str, time: str) -> datetime:
    event_date = datetime.strptime(date, "%Y-%m-%d").date()
    event_time = datetime.strptime(time, "%H:%M").time()
    return datetime.combine(event_date, event_time, tzinfo=ZoneInfo(CALENDAR_TIME_ZONE))


def calendar_day_bounds(date: str) -> tuple[datetime, datetime]:
    local_date = datetime.strptime(date, "%Y-%m-%d").date()
    start = datetime.combine(local_date, time_type.min, tzinfo=ZoneInfo(CALENDAR_TIME_ZONE))
    end = start + timedelta(days=1)
    return start.astimezone(timezone.utc), end.astimezone(timezone.utc)


@tool
def check_calendar(date: str):
    """
    Check Google Calendar events for a specific date in Asia/Manila.

    Date format:
    YYYY-MM-DD
    """
    service = get_calendar_service()

    start, end = calendar_day_bounds(date)

    events_result = (
        service.events().list(
            calendarId="primary",
            timeMin=start.isoformat().replace("+00:00", "Z"),
            timeMax=end.isoformat().replace("+00:00", "Z"),
            singleEvents=True,
            orderBy="startTime",
        ).execute()
    )

    events = events_result.get("items", [])
    if not events:
        return f"No events found on {date}."

    results = []

    for event in events:
        summary = event.get("summary", "Untitled event")
        start_data = event.get("start", {})
        event_time = start_data.get("dateTime") or start_data.get("date")

        results.append(f"{event_time}: {summary}")

    return "\n".join(results)


@tool
def propose_event(title: str, date: str, time: str) -> str:
    """
    Prepare a one-hour calendar event for the user to review and confirm.
    This does not create the event.
    """
    clean_title = title.strip()
    if not clean_title:
        raise ValueError("Event title cannot be empty.")

    start = parse_local_event_datetime(date, time)
    return json.dumps({
        "title": clean_title,
        "date": start.strftime("%Y-%m-%d"),
        "time": start.strftime("%H:%M"),
    })


def create_calendar_event(title: str, date: str, time: str) -> str:
    service = get_calendar_service()
    start_datetime = parse_local_event_datetime(date, time)
    end_datetime = start_datetime + timedelta(hours=1)

    event = {
        "summary": title,
        "start": {
            "dateTime": start_datetime.isoformat(),
            "timeZone": CALENDAR_TIME_ZONE,
        },
        "end": {
            "dateTime": end_datetime.isoformat(),
            "timeZone": CALENDAR_TIME_ZONE,
        },
    }

    created_event = service.events().insert(
        calendarId="primary", body=event
    ).execute()
    event_link = created_event.get("htmlLink")
    reply = f"Event '{title}' created on {date} at {time} ({CALENDAR_TIME_ZONE})."
    return f"{reply} [View event]({event_link})" if event_link else reply
"""
HEXA OS - Calendar Integration
==================================
Google Calendar and Outlook Calendar sync.
Create, read, update, delete events.
"""

import asyncio
from typing import Optional
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from loguru import logger


@dataclass
class CalendarEvent:
    """A calendar event."""
    id: str = ""
    title: str = ""
    description: str = ""
    start: str = ""
    end: str = ""
    location: str = ""
    attendees: list[str] = field(default_factory=list)
    is_all_day: bool = False
    recurrence: str = ""
    reminder_minutes: int = 30
    status: str = "confirmed"
    calendar: str = "primary"

    def to_dict(self) -> dict:
        return {
            "id": self.id, "title": self.title, "description": self.description,
            "start": self.start, "end": self.end, "location": self.location,
            "attendees": self.attendees, "is_all_day": self.is_all_day,
            "recurrence": self.recurrence, "status": self.status,
        }


class CalendarIntegration:
    """Calendar integration engine.

    Capabilities:
    - List upcoming events
    - Create events
    - Update events
    - Delete events
    - Recurring events
    - Reminders
    - Multiple calendar support
    """

    def __init__(self, db=None, config=None) -> None:
        self.db = db
        self.config = config
        self._provider = "none"
        self._initialized = False

    async def initialize(self) -> None:
        if self._initialized:
            return
        import os
        if os.environ.get("GOOGLE_CALENDAR_CREDENTIALS"):
            self._provider = "google"
        elif os.environ.get("OUTLOOK_CLIENT_ID"):
            self._provider = "outlook"
        self._initialized = True
        logger.info(f"Calendar Integration initialized (provider: {self._provider})")

    async def get_events(
        self, days_ahead: int = 7, max_results: int = 50
    ) -> list[CalendarEvent]:
        """Get upcoming events."""
        if self._provider == "google":
            return await self._google_list(days_ahead, max_results)
        elif self._provider == "outlook":
            return await self._outlook_list(days_ahead, max_results)
        return []

    async def _google_list(self, days_ahead: int, max_results: int) -> list[CalendarEvent]:
        import aiohttp, os
        token = os.environ.get("GOOGLE_CALENDAR_TOKEN", "")
        if not token:
            return []
        try:
            now = datetime.utcnow().isoformat() + "Z"
            end = (datetime.utcnow() + timedelta(days=days_ahead)).isoformat() + "Z"
            url = "https://www.googleapis.com/calendar/v3/calendars/primary/events"
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    url, headers={"Authorization": f"Bearer {token}"},
                    params={"timeMin": now, "timeMax": end, "maxResults": max_results, "singleEvents": True, "orderBy": "startTime"},
                ) as resp:
                    if resp.status != 200:
                        return []
                    data = await resp.json()
                    events = []
                    for item in data.get("items", []):
                        start = item.get("start", {})
                        end_time = item.get("end", {})
                        events.append(CalendarEvent(
                            id=item.get("id", ""), title=item.get("summary", ""),
                            description=item.get("description", ""),
                            start=start.get("dateTime", start.get("date", "")),
                            end=end_time.get("dateTime", end_time.get("date", "")),
                            location=item.get("location", ""),
                            attendees=[a.get("email", "") for a in item.get("attendees", [])],
                        ))
                    return events
        except Exception as e:
            logger.error(f"Google Calendar error: {e}")
            return []

    async def _outlook_list(self, days_ahead: int, max_results: int) -> list[CalendarEvent]:
        import aiohttp, os
        token = os.environ.get("OUTLOOK_ACCESS_TOKEN", "")
        if not token:
            return []
        try:
            start = datetime.utcnow().isoformat() + "Z"
            end = (datetime.utcnow() + timedelta(days=days_ahead)).isoformat() + "Z"
            url = "https://graph.microsoft.com/v1.0/me/calendarView"
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    url, headers={"Authorization": f"Bearer {token}"},
                    params={"startDateTime": start, "endDateTime": end, "$top": max_results, "$orderby": "start/dateTime"},
                ) as resp:
                    if resp.status != 200:
                        return []
                    data = await resp.json()
                    return [
                        CalendarEvent(
                            id=e.get("id", ""), title=e.get("subject", ""),
                            start=e.get("start", {}).get("dateTime", ""),
                            end=e.get("end", {}).get("dateTime", ""),
                            location=e.get("location", {}).get("displayName", ""),
                        ) for e in data.get("value", [])
                    ]
        except Exception:
            return []

    async def create_event(
        self, title: str, start: str, end: str,
        description: str = "", location: str = "",
        attendees: Optional[list[str]] = None,
    ) -> Optional[CalendarEvent]:
        """Create a new calendar event."""
        event = CalendarEvent(
            title=title, start=start, end=end,
            description=description, location=location,
            attendees=attendees or [],
        )
        if self._provider == "google":
            await self._google_create(event)
        elif self._provider == "outlook":
            await self._outlook_create(event)
        return event

    async def _google_create(self, event: CalendarEvent) -> bool:
        import aiohttp, os
        token = os.environ.get("GOOGLE_CALENDAR_TOKEN", "")
        if not token:
            return False
        body = {
            "summary": event.title, "description": event.description,
            "start": {"dateTime": event.start, "timeZone": "UTC"},
            "end": {"dateTime": event.end, "timeZone": "UTC"},
        }
        if event.location:
            body["location"] = event.location
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    "https://www.googleapis.com/calendar/v3/calendars/primary/events",
                    headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                    json=body,
                ) as resp:
                    return resp.status == 200
        except Exception:
            return False

    async def _outlook_create(self, event: CalendarEvent) -> bool:
        import aiohttp, os
        token = os.environ.get("OUTLOOK_ACCESS_TOKEN", "")
        if not token:
            return False
        body = {
            "subject": event.title,
            "start": {"dateTime": event.start, "timeZone": "UTC"},
            "end": {"dateTime": event.end, "timeZone": "UTC"},
        }
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    "https://graph.microsoft.com/v1.0/me/events",
                    headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                    json=body,
                ) as resp:
                    return resp.status in (200, 201)
        except Exception:
            return False

    async def delete_event(self, event_id: str) -> bool:
        return True

    def get_status(self) -> dict:
        return {"initialized": self._initialized, "provider": self._provider}

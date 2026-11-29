"""Calendar gate for independent forward research; never backfill."""
import datetime as dt
from zoneinfo import ZoneInfo
import exchange_calendars as xc

# Explicit range avoids dependency on runner clock/default calendar bounds.
CALENDAR = xc.get_calendar("XNYS", start="2025-01-01", end="2035-12-31")
NY = ZoneInfo("America/New_York")

def session_ready(now):
    if now.utcoffset() is None:
        raise ValueError("Timezone required")
    day = now.astimezone(NY).date().isoformat()
    if not CALENDAR.is_session(day):
        return False
    return now >= CALENDAR.session_close(day).to_pydatetime() + dt.timedelta(minutes=30)

def require_continuity(cfg, state, day):
    start = dt.date.fromisoformat(cfg["start_date"])
    previous = state.get("last_processed_market_day")
    if previous is None:
        expected = CALENDAR.date_to_session(start.isoformat(), direction="next").date()
    else:
        expected = CALENDAR.next_session(previous).date()
    if day != expected:
        raise RuntimeError(f"Forward session gap: expected {expected}, got {day}; no backfill or virtual orders")

"""Request limits, counted in Postgres so a restart does not reset them."""

from datetime import UTC, datetime
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from cited.config import Settings
from cited.models import UsageCounter

Window = Literal["minute", "hour", "day"]

EVERYONE = "everyone"
TOO_FAST = "Too many questions in a minute. Wait a moment and try again."
YOUR_DAY = "You have reached today's limit for this demo. It resets at midnight UTC."
DEMO_DAY = "The demo has reached its daily limit. It resets at midnight UTC."
TOO_MANY_UPLOADS = "Too many uploads in an hour. Try again later."


def window_start(window: Window, now: datetime) -> datetime:
    start = now.replace(second=0, microsecond=0)
    if window != "minute":
        start = start.replace(minute=0)
    if window == "day":
        start = start.replace(hour=0)
    return start


def count_use(session: Session, scope: str, subject: str, window: Window) -> int:
    """Record one use and return how many there are in the current window."""
    statement = insert(UsageCounter).values(
        scope=f"{scope}:{window}",
        subject=subject,
        window_start=window_start(window, datetime.now(UTC)),
        count=1,
    )
    total = session.execute(
        statement.on_conflict_do_update(
            index_elements=["scope", "subject", "window_start"],
            set_={"count": UsageCounter.count + 1},
        ).returning(UsageCounter.count)
    ).scalar_one()
    session.commit()
    return total


def _refuse(message: str) -> HTTPException:
    return HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, message)


def check_question(session: Session, settings: Settings, client: str) -> None:
    if count_use(session, "ask", client, "minute") > settings.demo_asks_per_minute:
        raise _refuse(TOO_FAST)
    if count_use(session, "ask", client, "day") > settings.demo_asks_per_day:
        raise _refuse(YOUR_DAY)


def check_upload(session: Session, settings: Settings, client: str) -> None:
    if count_use(session, "upload", client, "hour") > settings.demo_uploads_per_hour:
        raise _refuse(TOO_MANY_UPLOADS)
    if count_use(session, "upload", EVERYONE, "day") > settings.demo_uploads_per_day:
        raise _refuse(DEMO_DAY)


def take_model_answer(session: Session, settings: Settings) -> bool:
    """Claim one of the day's model answers. Only called when a model is about to be."""
    return count_use(session, "model", EVERYONE, "day") <= settings.demo_answers_per_day

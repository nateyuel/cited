"""Remove what the demo only keeps for a while."""

import asyncio
import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete
from sqlalchemy.orm import Session

from cited.config import Settings
from cited.db import get_engine
from cited.models import Document, UsageCounter

INTERVAL_SECONDS = 600
COUNTER_DAYS = 3

logger = logging.getLogger(__name__)


def remove_expired(session: Session, settings: Settings) -> None:
    """Visitor uploads past their time, and counters nobody will read again."""
    now = datetime.now(UTC)
    session.execute(
        delete(Document).where(
            Document.owner_id.is_not(None),
            Document.protected.is_(False),
            Document.created_at < now - timedelta(hours=settings.demo_upload_ttl_hours),
        )
    )
    session.execute(
        delete(UsageCounter).where(UsageCounter.window_start < now - timedelta(days=COUNTER_DAYS))
    )
    session.commit()


async def cleanup_forever(settings: Settings) -> None:
    def once() -> None:
        with Session(get_engine()) as session:
            remove_expired(session, settings)

    while True:
        try:
            await asyncio.to_thread(once)
        except Exception:
            # The database may be restarting; the next round will catch up.
            logger.exception("cleanup failed")
        await asyncio.sleep(INTERVAL_SECONDS)

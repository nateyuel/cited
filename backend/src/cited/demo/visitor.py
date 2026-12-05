"""Who is asking, and which documents they may see.

A visitor id is not authentication. The browser makes one up and sends it back, which
only keeps one visitor's uploads out of another's view.
"""

import hashlib
import re
from typing import Annotated

from fastapi import Depends, Header, Request
from sqlalchemy import ColumnElement, or_, select, true
from sqlalchemy.orm import Session

from cited.config import Settings, get_settings
from cited.models import Document

_VISITOR_ID = re.compile(r"[0-9a-fA-F-]{32,36}")


def get_visitor(x_visitor_id: Annotated[str | None, Header()] = None) -> str | None:
    if x_visitor_id and _VISITOR_ID.fullmatch(x_visitor_id):
        return x_visitor_id.lower()
    return None


def get_client_key(request: Request, settings: Annotated[Settings, Depends(get_settings)]) -> str:
    """A stand-in for the client's address, which the limits count by. The address
    itself is not stored."""
    address = request.client.host if request.client else "unknown"
    forwarded = request.headers.get("x-forwarded-for")
    if settings.trust_proxy and forwarded:
        # Our proxy appends the address it saw; anything before that is the client's claim.
        address = forwarded.rsplit(",", 1)[-1].strip()
    return hashlib.sha256(address.encode()).hexdigest()[:32]


Visitor = Annotated[str | None, Depends(get_visitor)]
ClientKey = Annotated[str, Depends(get_client_key)]


def visible(settings: Settings, visitor: str | None) -> ColumnElement[bool]:
    """A filter on `Document` for what this visitor may see."""
    if not settings.demo_mode:
        return true()
    if visitor is None:
        return Document.protected.is_(True)
    return or_(Document.protected, Document.owner_id == visitor)


def find_visible(
    session: Session, settings: Settings, visitor: str | None, document_id: int
) -> Document | None:
    return session.scalars(
        select(Document).where(Document.id == document_id, visible(settings, visitor))
    ).first()


def searchable_ids(
    session: Session, settings: Settings, visitor: str | None, requested: list[int] | None
) -> list[int] | None:
    """The documents a search may use. None means all of them, as outside demo mode."""
    if not settings.demo_mode:
        return requested
    allowed = list(
        session.scalars(select(Document.id).where(visible(settings, visitor)).order_by(Document.id))
    )
    if requested is None:
        return allowed
    return [i for i in allowed if i in requested]

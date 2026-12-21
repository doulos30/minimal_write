"""Small, UI-independent domain types for the prototype."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import uuid4


def new_id() -> str:
    """Return a stable identifier suitable for persisted content."""

    return str(uuid4())


def new_timestamp() -> str:
    """Return an unambiguous creation timestamp for persisted content."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass(slots=True)
class Clip:
    """An independently editable piece of source writing."""

    title: str = "Untitled"
    body: str = ""
    id: str = field(default_factory=new_id)
    created_at: str = field(default_factory=new_timestamp)


@dataclass(frozen=True, slots=True)
class ContentReference:
    """A non-destructive reference to a clip or another chunk."""

    content_id: str


@dataclass(frozen=True, slots=True)
class Placement:
    """One source clip assigned to a fixed sequencer position."""

    clip_id: str
    position: int = 0
    id: str = field(default_factory=new_id)


@dataclass(slots=True)
class Page:
    """A named arrangement of up to twelve source chunk references."""

    title: str = "Page 1"
    placements: list[Placement] = field(default_factory=list)
    id: str = field(default_factory=new_id)


@dataclass(slots=True)
class Chunk:
    """An ordered group of references shown in the reusable sequencer."""

    title: str = "Untitled chunk"
    items: list[ContentReference] = field(default_factory=list)
    id: str = field(default_factory=new_id)

    def append(self, content_id: str) -> None:
        """Append a reference while leaving its source content untouched."""

        self.items.append(ContentReference(content_id=content_id))


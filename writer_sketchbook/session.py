"""Framework-independent application state and writing commands."""

from __future__ import annotations

import re

from writer_sketchbook.domain import Clip, Page, Placement
from writer_sketchbook.repository import Repository


class WritingSession:
    def __init__(self, repository: Repository) -> None:
        self.repository = repository
        self.clips = repository.list_clips()
        self.pages = repository.list_pages()
        self.active_page_id = self.pages[0].id if self.pages else None
        self.manuscript = repository.load_manuscript()
        # Opening the application never opens writing automatically. The user
        # explicitly creates or opens a chunk from the closed shell.
        self.active_clip_id: str | None = None
        self.capturing_title = False
        self.next_untitled_number = self._find_next_untitled_number()
        self._recover_blank_titles()

    @property
    def active_clip(self) -> Clip | None:
        return self.clip_by_id(self.active_clip_id) if self.active_clip_id else None

    def clip_by_id(self, clip_id: str | None) -> Clip | None:
        return next((clip for clip in self.clips if clip.id == clip_id), None)

    @property
    def active_page(self) -> Page | None:
        return self.page_by_id(self.active_page_id)

    @property
    def placements(self) -> list[Placement]:
        page = self.active_page
        return page.placements if page is not None else []

    def page_by_id(self, page_id: str | None) -> Page | None:
        return next((page for page in self.pages if page.id == page_id), None)

    def create_page(self, title: str = "") -> Page:
        title = title.strip() or f"Page {len(self.pages) + 1}"
        page = Page(title=title)
        self.repository.save_page(page)
        self.pages.append(page)
        self.active_page_id = page.id
        return page

    def open_page(self, page_id: str) -> bool:
        if self.page_by_id(page_id) is None:
            return False
        self.active_page_id = page_id
        return True

    def rename_page(self, page_id: str, title: str) -> None:
        page = self.page_by_id(page_id)
        if page is not None and title.strip():
            updated = Page(id=page.id, title=title.strip(), placements=page.placements)
            self.repository.save_page(updated)
            page.title = updated.title

    def save_active_page(self) -> bool:
        page = self.active_page
        if page is None:
            return False
        self.repository.save_page(page)
        return True

    def delete_page(self, page_id: str) -> bool:
        if self.page_by_id(page_id) is None:
            return False
        self.repository.delete_page(page_id)
        self.pages = [page for page in self.pages if page.id != page_id]
        self.manuscript = {
            position: reference_id for position, reference_id in self.manuscript.items()
            if reference_id != page_id
        }
        if self.active_page_id == page_id:
            self.active_page_id = self.pages[0].id if self.pages else None
        return True

    def assign_page(self, position: int, page_id: str) -> None:
        if not 0 <= position < 100:
            raise ValueError(f"Invalid page sequence position: {position}")
        if self.page_by_id(page_id) is None:
            raise ValueError(f"Unknown page: {page_id}")
        updated = {**self.manuscript, position: page_id}
        self.repository.save_manuscript(updated)
        self.manuscript = updated

    def clear_page_position(self, position: int) -> None:
        updated = self.manuscript.copy()
        updated.pop(position, None)
        self.repository.save_manuscript(updated)
        self.manuscript = updated

    def sequenced_pages(self) -> list[Page]:
        return [
            page for position, page_id in sorted(self.manuscript.items())
            if (page := self.page_by_id(page_id)) is not None
        ]

    def create_chunk(self) -> Clip:
        if self.capturing_title:
            self.finish_title()
        clip = Clip(title="", body="")
        self.clips.append(clip)
        self.active_clip_id = clip.id
        self.capturing_title = True
        self.repository.save_clip(clip)
        return clip

    def begin_rename(self) -> None:
        if self.active_clip is not None:
            self.capturing_title = True

    def finish_title(self) -> None:
        clip = self.active_clip
        if clip is None or not self.capturing_title:
            return
        title = clip.title.strip()
        if not title:
            title = f"Untitled {self.next_untitled_number:03d}"
            self.next_untitled_number += 1
        clip.title = title
        self.capturing_title = False
        self.repository.save_clip(clip)

    def update_title(self, title: str) -> None:
        clip = self.active_clip
        if clip is not None:
            clip.title = title
            self.repository.save_clip(clip)

    def update_body(self, body: str) -> None:
        clip = self.active_clip
        if clip is not None:
            clip.body = body
            self.repository.save_clip(clip)

    def save_active_clip(self) -> bool:
        """Persist the current chunk, even when autosave has nothing new to do."""
        clip = self.active_clip
        if clip is None:
            return False
        self.repository.save_clip(clip)
        return True

    def open_clip(self, clip_id: str) -> None:
        if self.clip_by_id(clip_id) is not None:
            self.active_clip_id = clip_id
            self.capturing_title = False

    def close_active_clip(self) -> None:
        """Leave the editor without deleting the current chunk."""
        if self.capturing_title:
            self.finish_title()
        self.save_active_clip()
        self.active_clip_id = None
        self.capturing_title = False

    def delete_clip(self, clip_id: str) -> bool:
        """Permanently remove a chunk and every sequence reference to it."""
        if self.clip_by_id(clip_id) is None:
            return False
        self.repository.delete_clip(clip_id)
        self.clips = [clip for clip in self.clips if clip.id != clip_id]
        # SQLite cascades the deletion across every page. Mirror that in memory.
        for page in self.pages:
            page.placements = [
                placement for placement in page.placements if placement.clip_id != clip_id
            ]
        if self.active_clip_id == clip_id:
            self.active_clip_id = None
            self.capturing_title = False
        return True

    def placement_at(self, position: int) -> Placement | None:
        return next(
            (
                placement
                for placement in self.placements
                if placement.position == position
            ),
            None,
        )

    def assign_to_sequence(self, position: int, clip_id: str) -> Placement:
        if not 0 <= position < 12:
            raise ValueError(f"Invalid sequence position: {position}")
        if self.clip_by_id(clip_id) is None:
            raise ValueError(f"Unknown clip: {clip_id}")
        previous = self.placement_at(position)
        placement = (
            Placement(clip_id=clip_id, position=position, id=previous.id)
            if previous is not None
            else Placement(clip_id=clip_id, position=position)
        )
        placements = [
            item for item in self.placements if item.position != position
        ]
        placements.append(placement)
        placements.sort(key=lambda item: item.position)
        self._save_placements(placements)
        return placement

    def remove_placement(self, placement_id: str) -> None:
        placements = [
            placement
            for placement in self.placements
            if placement.id != placement_id
        ]
        self._save_placements(placements)

    def clear_sequence(self) -> bool:
        """Clear every placement from the active page without deleting chunks."""
        if self.active_page is None or not self.placements:
            return False
        self._save_placements([])
        return True

    def _save_placements(self, placements: list[Placement]) -> None:
        page = self.active_page
        if page is None:
            raise ValueError("Open a page before editing its sequence")
        updated = Page(id=page.id, title=page.title, placements=placements)
        self.repository.save_page(updated)
        page.placements = placements

    def page_clips(self, page: Page) -> list[Clip]:
        return [
            clip for placement in sorted(page.placements, key=lambda item: item.position)
            if (clip := self.clip_by_id(placement.clip_id)) is not None
        ]

    def compiled_text(self) -> str:
        bodies: list[str] = []
        for clip in self.sequenced_clips():
            if clip.body.strip():
                bodies.append(clip.body.strip())
        return "\n\n".join(bodies)

    def sequenced_clips(self) -> list[Clip]:
        """Resolve page slots, then chunk slots, retaining repeated references."""
        return [clip for page in self.sequenced_pages() for clip in self.page_clips(page)]

    def _find_next_untitled_number(self) -> int:
        numbers = [
            int(match.group(1))
            for clip in self.clips
            if (match := re.fullmatch(r"Untitled (\d+)", clip.title))
        ]
        return max(numbers, default=0) + 1

    def _recover_blank_titles(self) -> None:
        for clip in self.clips:
            if not clip.title.strip():
                clip.title = f"Untitled {self.next_untitled_number:03d}"
                self.next_untitled_number += 1
                self.repository.save_clip(clip)


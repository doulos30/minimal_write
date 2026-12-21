"""Framework-independent application state and writing commands."""

from __future__ import annotations

import re

from writer_sketchbook.domain import Clip, Placement
from writer_sketchbook.repository import Repository


class WritingSession:
    def __init__(self, repository: Repository) -> None:
        self.repository = repository
        self.clips = repository.list_clips()
        self.placements = sorted(
            repository.load_sequence(), key=lambda placement: placement.position
        )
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
        self.placements = [
            placement
            for placement in self.placements
            if placement.clip_id != clip_id
        ]
        self.repository.save_sequence(self.placements)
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
        self.placements = [
            item for item in self.placements if item.position != position
        ]
        self.placements.append(placement)
        self.placements.sort(key=lambda item: item.position)
        self.repository.save_sequence(self.placements)
        return placement

    def remove_placement(self, placement_id: str) -> None:
        self.placements = [
            placement
            for placement in self.placements
            if placement.id != placement_id
        ]
        self.repository.save_sequence(self.placements)

    def compiled_text(self) -> str:
        bodies: list[str] = []
        for placement in self.placements:
            clip = self.clip_by_id(placement.clip_id)
            if clip is not None and clip.body.strip():
                bodies.append(clip.body.strip())
        return "\n\n".join(bodies)

    def sequenced_clips(self) -> list[Clip]:
        """Return clips in placement order, retaining repeated placements."""
        clips: list[Clip] = []
        for placement in self.placements:
            clip = self.clip_by_id(placement.clip_id)
            if clip is not None:
                clips.append(clip)
        return clips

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


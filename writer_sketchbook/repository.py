"""Persistence contracts and the local SQLite implementation."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from typing import Protocol

from writer_sketchbook.domain import Clip, Page, Placement


class Repository(Protocol):
    def list_clips(self) -> list[Clip]: ...

    def save_clip(self, clip: Clip) -> None: ...

    def delete_clip(self, clip_id: str) -> None: ...

    def list_pages(self) -> list[Page]: ...

    def save_page(self, page: Page) -> None: ...

    def delete_page(self, page_id: str) -> None: ...

    def load_manuscript(self) -> dict[int, str]: ...

    def save_manuscript(self, placements: dict[int, str]) -> None: ...


class SQLiteRepository:
    """Store writing locally in a small, transaction-backed SQLite database."""

    def __init__(self, database_path: Path | str) -> None:
        if isinstance(database_path, Path):
            database_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = RLock()
        self._connection = sqlite3.connect(database_path, check_same_thread=False)
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._connection.execute("PRAGMA journal_mode = WAL")
        self._create_schema()

    def _create_schema(self) -> None:
        with self._connection:
            self._connection.execute("BEGIN IMMEDIATE")
            existing_tables = {
                row[0] for row in self._connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                )
            }
            self._connection.execute(
                """
                CREATE TABLE IF NOT EXISTS clips (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    body TEXT NOT NULL,
                    created_order INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            clip_columns = {
                row[1] for row in self._connection.execute("PRAGMA table_info(clips)")
            }
            if "created_at" not in clip_columns:
                self._connection.execute("ALTER TABLE clips ADD COLUMN created_at TEXT")
            migration_timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
            self._connection.execute(
                "UPDATE clips SET created_at = ? WHERE created_at IS NULL OR created_at = ''",
                (migration_timestamp,),
            )
            self._connection.execute(
                """
                CREATE TABLE IF NOT EXISTS pages (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    created_order INTEGER NOT NULL
                )
                """
            )
            self._connection.execute(
                """
                CREATE TABLE IF NOT EXISTS page_placements (
                    page_id TEXT NOT NULL,
                    position INTEGER NOT NULL CHECK(position BETWEEN 0 AND 11),
                    id TEXT NOT NULL UNIQUE,
                    clip_id TEXT NOT NULL,
                    PRIMARY KEY (page_id, position),
                    FOREIGN KEY (page_id) REFERENCES pages(id) ON DELETE CASCADE,
                    FOREIGN KEY (clip_id) REFERENCES clips(id) ON DELETE CASCADE
                )
                """
            )
            self._connection.execute(
                """
                CREATE TABLE IF NOT EXISTS manuscript_pages (
                    position INTEGER PRIMARY KEY CHECK(position BETWEEN 0 AND 99),
                    page_id TEXT NOT NULL,
                    FOREIGN KEY (page_id) REFERENCES pages(id) ON DELETE CASCADE
                )
                """
            )
            if "pages" not in existing_tables:
                # Migrate the original sequence into Page 1, retaining its table.
                page = Page()
                self._connection.execute(
                    "INSERT INTO pages (id, title, created_order) VALUES (?, ?, 1)",
                    (page.id, page.title),
                )
                if "sequence_placements" in existing_tables:
                    self._connection.execute(
                        """
                        INSERT INTO page_placements (page_id, position, id, clip_id)
                        SELECT ?, position, id, clip_id FROM sequence_placements
                        """,
                        (page.id,),
                    )
                self._connection.execute(
                    "INSERT INTO manuscript_pages (position, page_id) VALUES (0, ?)",
                    (page.id,),
                )

    def list_clips(self) -> list[Clip]:
        with self._lock:
            rows = self._connection.execute(
                "SELECT id, title, body, created_at FROM clips ORDER BY created_order"
            ).fetchall()
        return [
            Clip(id=row[0], title=row[1], body=row[2], created_at=row[3])
            for row in rows
        ]

    def save_clip(self, clip: Clip) -> None:
        with self._lock, self._connection:
            next_order = self._connection.execute(
                "SELECT COALESCE(MAX(created_order), 0) + 1 FROM clips"
            ).fetchone()[0]
            self._connection.execute(
                """
                INSERT INTO clips (id, title, body, created_order, created_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    title = excluded.title,
                    body = excluded.body
                """,
                (clip.id, clip.title, clip.body, next_order, clip.created_at),
            )

    def delete_clip(self, clip_id: str) -> None:
        with self._lock, self._connection:
            self._connection.execute("DELETE FROM clips WHERE id = ?", (clip_id,))

    def list_pages(self) -> list[Page]:
        with self._lock:
            pages = [
                Page(id=row[0], title=row[1])
                for row in self._connection.execute(
                    "SELECT id, title FROM pages ORDER BY created_order"
                )
            ]
            by_id = {page.id: page for page in pages}
            for page_id, position, placement_id, clip_id in self._connection.execute(
                """
                SELECT page_id, position, id, clip_id
                FROM page_placements ORDER BY position
                """
            ):
                by_id[page_id].placements.append(
                    Placement(position=position, id=placement_id, clip_id=clip_id)
                )
            return pages

    def save_page(self, page: Page) -> None:
        with self._lock, self._connection:
            next_order = self._connection.execute(
                "SELECT COALESCE(MAX(created_order), 0) + 1 FROM pages"
            ).fetchone()[0]
            self._connection.execute(
                """
                INSERT INTO pages (id, title, created_order) VALUES (?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET title = excluded.title
                """,
                (page.id, page.title, next_order),
            )
            self._connection.execute(
                "DELETE FROM page_placements WHERE page_id = ?", (page.id,)
            )
            self._connection.executemany(
                """
                INSERT INTO page_placements (page_id, position, id, clip_id)
                VALUES (?, ?, ?, ?)
                """,
                [
                    (page.id, placement.position, placement.id, placement.clip_id)
                    for placement in page.placements
                ],
            )

    def delete_page(self, page_id: str) -> None:
        with self._lock, self._connection:
            self._connection.execute("DELETE FROM pages WHERE id = ?", (page_id,))

    def load_manuscript(self) -> dict[int, str]:
        with self._lock:
            return dict(self._connection.execute(
                "SELECT position, page_id FROM manuscript_pages ORDER BY position"
            ))

    def save_manuscript(self, placements: dict[int, str]) -> None:
        with self._lock, self._connection:
            self._connection.execute("DELETE FROM manuscript_pages")
            self._connection.executemany(
                "INSERT INTO manuscript_pages (position, page_id) VALUES (?, ?)",
                sorted(placements.items()),
            )

    def load_sequence(self) -> list[Placement]:
        """Compatibility access to the first page for the original sequencer."""
        pages = self.list_pages()
        return pages[0].placements if pages else []

    def save_sequence(self, placements: list[Placement]) -> None:
        pages = self.list_pages()
        page = pages[0] if pages else Page()
        page.placements = placements
        self.save_page(page)

    def close(self) -> None:
        with self._lock:
            self._connection.close()


"""Persistence contracts and the local SQLite implementation."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from threading import RLock
from typing import Protocol

from writer_sketchbook.domain import Clip, Placement


class Repository(Protocol):
    def list_clips(self) -> list[Clip]: ...

    def save_clip(self, clip: Clip) -> None: ...

    def delete_clip(self, clip_id: str) -> None: ...

    def load_sequence(self) -> list[Placement]: ...

    def save_sequence(self, placements: list[Placement]) -> None: ...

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
            self._connection.execute(
                """
                CREATE TABLE IF NOT EXISTS clips (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    body TEXT NOT NULL,
                    created_order INTEGER NOT NULL
                )
                """
            )
            self._connection.execute(
                """
                CREATE TABLE IF NOT EXISTS sequence_placements (
                    position INTEGER PRIMARY KEY,
                    id TEXT NOT NULL UNIQUE,
                    clip_id TEXT NOT NULL,
                    FOREIGN KEY (clip_id) REFERENCES clips(id) ON DELETE CASCADE
                )
                """
            )

    def list_clips(self) -> list[Clip]:
        with self._lock:
            rows = self._connection.execute(
                "SELECT id, title, body FROM clips ORDER BY created_order"
            ).fetchall()
        return [Clip(id=row[0], title=row[1], body=row[2]) for row in rows]

    def save_clip(self, clip: Clip) -> None:
        with self._lock, self._connection:
            next_order = self._connection.execute(
                "SELECT COALESCE(MAX(created_order), 0) + 1 FROM clips"
            ).fetchone()[0]
            self._connection.execute(
                """
                INSERT INTO clips (id, title, body, created_order)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    title = excluded.title,
                    body = excluded.body
                """,
                (clip.id, clip.title, clip.body, next_order),
            )

    def delete_clip(self, clip_id: str) -> None:
        with self._lock, self._connection:
            self._connection.execute("DELETE FROM clips WHERE id = ?", (clip_id,))

    def load_sequence(self) -> list[Placement]:
        with self._lock:
            rows = self._connection.execute(
                """
                SELECT position, id, clip_id
                FROM sequence_placements
                ORDER BY position
                """
            ).fetchall()
        return [
            Placement(position=row[0], id=row[1], clip_id=row[2]) for row in rows
        ]

    def save_sequence(self, placements: list[Placement]) -> None:
        with self._lock, self._connection:
            self._connection.execute("DELETE FROM sequence_placements")
            self._connection.executemany(
                """
                INSERT INTO sequence_placements (position, id, clip_id)
                VALUES (?, ?, ?)
                """,
                [
                    (placement.position, placement.id, placement.clip_id)
                    for placement in placements
                ],
            )

    def close(self) -> None:
        with self._lock:
            self._connection.close()


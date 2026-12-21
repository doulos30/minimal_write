"""SQLite persistence and application-session tests."""

import sqlite3
import tempfile
import unittest
from pathlib import Path

from writer_sketchbook.repository import SQLiteRepository
from writer_sketchbook.session import WritingSession


class PersistenceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        database_path = Path(self.temporary_directory.name) / "test.db"
        self.repository = SQLiteRepository(database_path)

    def tearDown(self) -> None:
        self.repository.close()
        self.temporary_directory.cleanup()

    def test_chunk_survives_a_new_session(self) -> None:
        session = WritingSession(self.repository)
        created = session.create_chunk()
        created_at = created.created_at
        session.update_title("Opening")
        session.finish_title()
        session.update_body("The first line.")

        reloaded = WritingSession(self.repository)

        self.assertEqual(reloaded.clips[0].title, "Opening")
        self.assertEqual(reloaded.clips[0].body, "The first line.")
        self.assertEqual(reloaded.clips[0].created_at, created_at)
        self.assertIsNone(reloaded.active_clip)

    def test_sequence_order_controls_compiled_text(self) -> None:
        session = WritingSession(self.repository)
        first = session.create_chunk()
        session.update_title("First")
        session.finish_title()
        session.update_body("One")
        session.assign_to_sequence(9, first.id)
        second = session.create_chunk()
        session.update_title("Second")
        session.finish_title()
        session.update_body("Two")
        session.assign_to_sequence(2, second.id)

        self.assertEqual(session.compiled_text(), "Two\n\nOne")
        reloaded = WritingSession(self.repository)
        self.assertEqual(reloaded.compiled_text(), "Two\n\nOne")

    def test_removing_a_placement_preserves_its_clip(self) -> None:
        session = WritingSession(self.repository)
        clip = session.create_chunk()
        session.assign_to_sequence(7, clip.id)

        session.remove_placement(session.placement_at(7).id)

        self.assertIsNotNone(session.clip_by_id(clip.id))
        self.assertEqual(session.placements, [])
        reloaded = WritingSession(self.repository)
        self.assertIsNotNone(reloaded.clip_by_id(clip.id))
        self.assertEqual(reloaded.placements, [])

    def test_clearing_sequence_preserves_all_source_chunks(self) -> None:
        session = WritingSession(self.repository)
        first = session.create_chunk()
        second = session.create_chunk()
        session.assign_to_sequence(1, first.id)
        session.assign_to_sequence(10, second.id)

        self.assertTrue(session.clear_sequence())
        self.assertFalse(session.clear_sequence())
        self.assertEqual(session.placements, [])
        self.assertEqual({clip.id for clip in session.clips}, {first.id, second.id})

        reloaded = WritingSession(self.repository)
        self.assertEqual(reloaded.placements, [])
        self.assertEqual({clip.id for clip in reloaded.clips}, {first.id, second.id})

    def test_interrupted_title_capture_recovers_with_a_name(self) -> None:
        session = WritingSession(self.repository)
        session.create_chunk()

        reloaded = WritingSession(self.repository)

        self.assertEqual(reloaded.clips[0].title, "Untitled 001")

    def test_sequence_view_retains_repeated_chunks(self) -> None:
        session = WritingSession(self.repository)
        clip = session.create_chunk()
        session.update_title("Refrain")
        session.finish_title()
        session.assign_to_sequence(1, clip.id)
        session.assign_to_sequence(11, clip.id)

        self.assertEqual(
            [item.title for item in session.sequenced_clips()],
            ["Refrain", "Refrain"],
        )

    def test_new_chunk_does_not_enter_the_sequence_automatically(self) -> None:
        session = WritingSession(self.repository)

        session.create_chunk()

        self.assertEqual(session.placements, [])

    def test_sequence_rejects_positions_outside_twelve_steps(self) -> None:
        session = WritingSession(self.repository)
        clip = session.create_chunk()

        with self.assertRaisesRegex(ValueError, "Invalid sequence position"):
            session.assign_to_sequence(12, clip.id)

    def test_fixed_position_and_gap_survive_reload(self) -> None:
        session = WritingSession(self.repository)
        clip = session.create_chunk()
        session.assign_to_sequence(8, clip.id)

        reloaded = WritingSession(self.repository)

        self.assertIsNone(reloaded.placement_at(0))
        self.assertEqual(reloaded.placement_at(8).clip_id, clip.id)

    def test_assigning_an_occupied_position_replaces_only_that_position(self) -> None:
        session = WritingSession(self.repository)
        first = session.create_chunk()
        second = session.create_chunk()
        session.assign_to_sequence(4, first.id)

        session.assign_to_sequence(4, second.id)

        self.assertEqual(len(session.placements), 1)
        self.assertEqual(session.placement_at(4).clip_id, second.id)

    def test_closing_a_chunk_preserves_it_without_leaving_it_open(self) -> None:
        session = WritingSession(self.repository)
        clip = session.create_chunk()
        session.update_title("Saved draft")

        session.close_active_clip()

        self.assertIsNone(session.active_clip)
        self.assertEqual(session.clip_by_id(clip.id).title, "Saved draft")

    def test_deleting_a_chunk_removes_it_and_its_sequence_references(self) -> None:
        session = WritingSession(self.repository)
        deleted = session.create_chunk()
        session.assign_to_sequence(1, deleted.id)
        session.assign_to_sequence(8, deleted.id)
        preserved = session.create_chunk()
        session.assign_to_sequence(4, preserved.id)
        session.open_clip(deleted.id)

        self.assertTrue(session.delete_clip(deleted.id))

        self.assertIsNone(session.clip_by_id(deleted.id))
        self.assertIsNone(session.active_clip)
        self.assertIsNone(session.placement_at(1))
        self.assertIsNone(session.placement_at(8))
        self.assertEqual(session.placement_at(4).clip_id, preserved.id)

        reloaded = WritingSession(self.repository)
        self.assertIsNone(reloaded.clip_by_id(deleted.id))
        self.assertEqual(reloaded.placement_at(4).clip_id, preserved.id)

    def test_deleting_an_unknown_chunk_changes_nothing(self) -> None:
        session = WritingSession(self.repository)
        clip = session.create_chunk()

        self.assertFalse(session.delete_clip("missing"))
        self.assertIsNotNone(session.clip_by_id(clip.id))

    def test_pages_are_independent_and_manuscript_resolves_slots_in_order(self) -> None:
        session = WritingSession(self.repository)
        first_page = session.active_page
        first = session.create_chunk()
        session.update_body("First body")
        session.finish_title()
        session.assign_to_sequence(11, first.id)

        second_page = session.create_page("Second page")
        self.assertEqual(session.placements, [])
        second = session.create_chunk()
        session.update_body("Second body")
        session.finish_title()
        session.assign_to_sequence(0, second.id)
        self.assertEqual(session.compiled_text(), "First body")
        session.assign_page(3, second_page.id)
        session.assign_page(99, first_page.id)
        session.clear_page_position(0)
        self.assertEqual(session.compiled_text(), "Second body\n\nFirst body")

        reloaded = WritingSession(self.repository)
        self.assertEqual(reloaded.manuscript, {3: second_page.id, 99: first_page.id})
        self.assertEqual(reloaded.compiled_text(), "Second body\n\nFirst body")
        reloaded.open_page(second_page.id)
        self.assertEqual(reloaded.placement_at(0).clip_id, second.id)
        reloaded.open_page(first_page.id)
        self.assertEqual(reloaded.placement_at(11).clip_id, first.id)

    def test_repeated_page_references_and_source_edits(self) -> None:
        session = WritingSession(self.repository)
        page = session.active_page
        clip = session.create_chunk()
        session.update_body("Original")
        session.finish_title()
        session.assign_to_sequence(0, clip.id)
        session.assign_page(99, page.id)
        session.update_body("Revised")
        self.assertEqual(session.compiled_text(), "Revised\n\nRevised")
        session.clear_page_position(0)
        self.assertEqual(session.compiled_text(), "Revised")
        self.assertIsNotNone(session.page_by_id(page.id))
        with self.assertRaisesRegex(ValueError, "Invalid page sequence position"):
            session.assign_page(100, page.id)
        with self.assertRaisesRegex(ValueError, "Unknown page"):
            session.assign_page(1, "missing")

    def test_deleting_chunk_removes_references_from_every_page(self) -> None:
        session = WritingSession(self.repository)
        first_page = session.active_page
        clip = session.create_chunk()
        session.assign_to_sequence(2, clip.id)
        second_page = session.create_page("Other")
        session.assign_to_sequence(5, clip.id)
        session.assign_page(10, second_page.id)
        session.delete_clip(clip.id)
        self.assertEqual(first_page.placements, [])
        self.assertEqual(second_page.placements, [])
        reloaded = WritingSession(self.repository)
        self.assertTrue(all(not page.placements for page in reloaded.pages))
        self.assertEqual(reloaded.compiled_text(), "")

    def test_delete_page_removes_all_page_references_and_preserves_chunks(self) -> None:
        session = WritingSession(self.repository)
        first_page = session.active_page
        clip = session.create_chunk()
        session.update_body("Keep this source")
        session.finish_title()
        session.assign_to_sequence(0, clip.id)
        session.assign_page(99, first_page.id)
        second_page = session.create_page("Keep page")
        session.assign_to_sequence(0, clip.id)
        session.assign_page(3, second_page.id)

        self.assertTrue(session.delete_page(first_page.id))
        self.assertEqual(session.manuscript, {3: second_page.id})
        self.assertEqual(session.compiled_text(), "Keep this source")
        self.assertIsNotNone(session.clip_by_id(clip.id))
        reloaded = WritingSession(self.repository)
        self.assertEqual(reloaded.manuscript, {3: second_page.id})
        self.assertEqual([page.id for page in reloaded.pages], [second_page.id])
        self.assertTrue(reloaded.delete_page(second_page.id))
        self.assertFalse(reloaded.delete_page("missing"))

        empty = WritingSession(self.repository)
        self.assertEqual(empty.pages, [])
        self.assertIsNone(empty.active_page)
        self.assertEqual(empty.manuscript, {})
        self.assertIsNotNone(empty.clip_by_id(clip.id))
        self.assertFalse(empty.save_active_page())
        replacement = empty.create_page("Fresh")
        self.assertEqual(empty.active_page.id, replacement.id)
        empty.assign_to_sequence(11, clip.id)
        empty.rename_page(replacement.id, "Renamed")
        self.assertTrue(empty.save_active_page())
        self.assertEqual(WritingSession(self.repository).active_page.title, "Renamed")

    def test_legacy_sequence_migrates_to_first_page_without_losing_gaps(self) -> None:
        database_path = Path(self.temporary_directory.name) / "legacy.db"
        with sqlite3.connect(database_path) as connection:
            connection.executescript("""
                CREATE TABLE clips (id TEXT PRIMARY KEY, title TEXT NOT NULL,
                    body TEXT NOT NULL, created_order INTEGER NOT NULL);
                CREATE TABLE sequence_placements (position INTEGER PRIMARY KEY,
                    id TEXT NOT NULL UNIQUE, clip_id TEXT NOT NULL,
                    FOREIGN KEY (clip_id) REFERENCES clips(id) ON DELETE CASCADE);
                INSERT INTO clips VALUES ('a', 'Original', 'Original body', 1);
                INSERT INTO sequence_placements VALUES (2, 'old-a', 'a');
                INSERT INTO sequence_placements VALUES (11, 'old-b', 'a');
            """)
        connection.close()

        repository = SQLiteRepository(database_path)
        try:
            session = WritingSession(repository)
            page = session.active_page
            self.assertEqual([p.title for p in session.pages], ["Page 1"])
            self.assertEqual(session.manuscript, {0: page.id})
            self.assertEqual([(p.position, p.id) for p in page.placements], [(2, "old-a"), (11, "old-b")])
            self.assertTrue(session.clips[0].created_at)
            self.assertEqual(session.compiled_text(), "Original body\n\nOriginal body")
            session.create_page("New page")
            session.rename_page(page.id, "Migrated page")
        finally:
            repository.close()

        repository = SQLiteRepository(database_path)
        try:
            reloaded = WritingSession(repository)
            self.assertEqual([p.title for p in reloaded.pages], ["Migrated page", "New page"])
            self.assertEqual(reloaded.manuscript, {0: page.id})
            self.assertEqual(reloaded.compiled_text(), "Original body\n\nOriginal body")
        finally:
            repository.close()

if __name__ == "__main__":
    unittest.main()

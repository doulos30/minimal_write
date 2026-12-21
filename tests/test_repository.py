"""SQLite persistence and application-session tests."""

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
        session.create_chunk()
        session.update_title("Opening")
        session.finish_title()
        session.update_body("The first line.")

        reloaded = WritingSession(self.repository)

        self.assertEqual(reloaded.clips[0].title, "Opening")
        self.assertEqual(reloaded.clips[0].body, "The first line.")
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

if __name__ == "__main__":
    unittest.main()

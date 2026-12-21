"""Smoke tests for the initial domain model."""

import unittest

from writer_sketchbook.domain import Chunk, Clip


class DomainTests(unittest.TestCase):
    def test_new_clips_receive_distinct_ids(self) -> None:
        first = Clip()
        second = Clip()

        self.assertNotEqual(first.id, second.id)

    def test_chunk_keeps_reference_order_without_copying_content(self) -> None:
        first = Clip(title="First", body="One")
        second = Clip(title="Second", body="Two")
        chunk = Chunk(title="Opening")

        chunk.append(first.id)
        chunk.append(second.id)

        self.assertEqual(
            [reference.content_id for reference in chunk.items],
            [first.id, second.id],
        )


if __name__ == "__main__":
    unittest.main()


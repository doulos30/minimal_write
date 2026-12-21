"""Appearance preference persistence tests."""

import tempfile
import unittest
from pathlib import Path

from writer_sketchbook.preferences import AppearancePreferences, PreferenceStore


class PreferenceStoreTests(unittest.TestCase):
    def test_appearance_preferences_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = PreferenceStore(Path(directory) / "preferences.json")
            expected = AppearancePreferences(
                background_color="#aabbcc",
                backlight_color="#112233",
                backlight_intensity=42,
                font_family="monospace",
                font_size=24,
                toolbar_color="#334455",
                toolbar_intensity=70,
                interface_font_family="sans",
                interface_font_size=18,
            )

            store.save(expected)

            self.assertEqual(store.load(), expected)

    def test_invalid_preferences_return_safe_values(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "preferences.json"
            path.write_text(
                '{"background_color":"bad","backlight_color":"#ffffff",'
                '"backlight_intensity":500}',
                encoding="utf-8",
            )

            loaded = PreferenceStore(path).load()

            self.assertEqual(loaded.background_color, "#bfc0b7")
            self.assertEqual(loaded.backlight_intensity, 100)


if __name__ == "__main__":
    unittest.main()

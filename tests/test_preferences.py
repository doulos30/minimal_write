"""Appearance preference persistence tests."""

import tempfile
import unittest
from pathlib import Path

from writer_sketchbook.preferences import (
    AppearancePreferences,
    PreferenceStore,
    ThemeStore,
)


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
                focus_screen_zoom=1.7,
                focus_screen_lines=3,
                focus_screen_panel_intensity=45,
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

    def test_named_theme_round_trip_preserves_every_setting(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = ThemeStore(Path(directory) / "themes.json")
            expected = AppearancePreferences(
                background_color="#101820",
                backlight_color="#fff4c2",
                backlight_intensity=35,
                font_family="sans",
                font_size=27,
                toolbar_color="#334455",
                toolbar_intensity=62,
                interface_font_family="serif",
                interface_font_size=19,
                focus_screen_zoom=2.2,
                focus_screen_lines=4,
                focus_screen_panel_intensity=20,
            )

            saved_name = store.save_theme("  Night   Writing  ", expected)

            self.assertEqual(saved_name, "Night Writing")
            self.assertEqual(store.load_all()[saved_name], expected)

    def test_saving_an_existing_theme_updates_its_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = ThemeStore(Path(directory) / "themes.json")
            store.save_theme("Kindle", AppearancePreferences(font_size=18))
            updated = AppearancePreferences(font_size=26)

            store.save_theme("Kindle", updated)

            self.assertEqual(store.load_all(), {"Kindle": updated})


if __name__ == "__main__":
    unittest.main()

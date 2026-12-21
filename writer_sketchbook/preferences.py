"""Device-level appearance preferences."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path


HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")


@dataclass(slots=True)
class AppearancePreferences:
    background_color: str = "#bfc0b7"
    backlight_color: str = "#d7d3a8"
    backlight_intensity: int = 0
    font_family: str = "serif"
    font_size: int = 20
    toolbar_color: str = "#bfc0b7"
    toolbar_intensity: int = 100
    interface_font_family: str = "monospace"
    interface_font_size: int = 16


class PreferenceStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> AppearancePreferences:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            preferences = AppearancePreferences(**data)
        except (OSError, ValueError, TypeError):
            return AppearancePreferences()
        if not HEX_COLOR.fullmatch(preferences.background_color):
            preferences.background_color = AppearancePreferences().background_color
        if not HEX_COLOR.fullmatch(preferences.backlight_color):
            preferences.backlight_color = AppearancePreferences().backlight_color
        if not HEX_COLOR.fullmatch(preferences.toolbar_color):
            preferences.toolbar_color = AppearancePreferences().toolbar_color
        preferences.backlight_intensity = max(
            0, min(100, int(preferences.backlight_intensity))
        )
        if preferences.font_family not in {"serif", "sans", "monospace", "system"}:
            preferences.font_family = "serif"
        preferences.font_size = max(14, min(32, int(preferences.font_size)))
        preferences.toolbar_intensity = max(
            0, min(100, int(preferences.toolbar_intensity))
        )
        if preferences.interface_font_family not in {
            "serif",
            "sans",
            "monospace",
            "system",
        }:
            preferences.interface_font_family = "monospace"
        preferences.interface_font_size = max(
            12, min(22, int(preferences.interface_font_size))
        )
        return preferences

    def save(self, preferences: AppearancePreferences) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(asdict(preferences), indent=2) + "\n",
            encoding="utf-8",
        )
        temporary.replace(self.path)

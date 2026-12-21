"""Device-level appearance preferences."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path


HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")
FONT_FAMILIES = {"serif", "sans", "monospace", "system"}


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
    focus_screen_zoom: float = 1.0
    focus_screen_lines: int = 1
    focus_screen_panel_intensity: int = 100


def _validated_preferences(data: object) -> AppearancePreferences | None:
    if not isinstance(data, dict):
        return None
    try:
        preferences = AppearancePreferences(**data)
    except (TypeError, ValueError):
        return None
    defaults = AppearancePreferences()
    if not HEX_COLOR.fullmatch(preferences.background_color):
        preferences.background_color = defaults.background_color
    if not HEX_COLOR.fullmatch(preferences.backlight_color):
        preferences.backlight_color = defaults.backlight_color
    if not HEX_COLOR.fullmatch(preferences.toolbar_color):
        preferences.toolbar_color = defaults.toolbar_color
    preferences.backlight_intensity = max(
        0, min(100, int(preferences.backlight_intensity))
    )
    if preferences.font_family not in FONT_FAMILIES:
        preferences.font_family = defaults.font_family
    preferences.font_size = max(14, min(32, int(preferences.font_size)))
    preferences.toolbar_intensity = max(
        0, min(100, int(preferences.toolbar_intensity))
    )
    if preferences.interface_font_family not in FONT_FAMILIES:
        preferences.interface_font_family = defaults.interface_font_family
    preferences.interface_font_size = max(
        12, min(22, int(preferences.interface_font_size))
    )
    preferences.focus_screen_zoom = max(
        1.0, min(2.5, round(float(preferences.focus_screen_zoom), 1))
    )
    preferences.focus_screen_lines = max(
        1, min(4, int(preferences.focus_screen_lines))
    )
    preferences.focus_screen_panel_intensity = max(
        0, min(100, int(preferences.focus_screen_panel_intensity))
    )
    return preferences


class PreferenceStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> AppearancePreferences:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return AppearancePreferences()
        return _validated_preferences(data) or AppearancePreferences()

    def save(self, preferences: AppearancePreferences) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(asdict(preferences), indent=2) + "\n",
            encoding="utf-8",
        )
        temporary.replace(self.path)


class ThemeStore:
    """Persist named, complete appearance snapshots on the local device."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def load_all(self) -> dict[str, AppearancePreferences]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        if not isinstance(data, dict):
            return {}
        themes: dict[str, AppearancePreferences] = {}
        for name, values in data.items():
            preferences = _validated_preferences(values)
            if isinstance(name, str) and name.strip() and preferences is not None:
                themes[name] = preferences
        return themes

    def save_theme(
        self,
        name: str,
        preferences: AppearancePreferences,
    ) -> str:
        clean_name = " ".join(name.strip().split())
        if not clean_name or clean_name.casefold() == "custom":
            raise ValueError("Enter a theme name other than Custom")
        if len(clean_name) > 60:
            raise ValueError("Theme names are limited to 60 characters")
        themes = self.load_all()
        themes[clean_name] = AppearancePreferences(**asdict(preferences))
        self._write(themes)
        return clean_name

    def _write(self, themes: dict[str, AppearancePreferences]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(
                {name: asdict(preferences) for name, preferences in themes.items()},
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        temporary.replace(self.path)

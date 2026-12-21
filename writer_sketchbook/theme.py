"""Load the external prototype stylesheet."""

from pathlib import Path


STYLESHEET = Path(__file__).with_name("static") / "app.css"
APP_CSS = STYLESHEET.read_text(encoding="utf-8")


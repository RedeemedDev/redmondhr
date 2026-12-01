"""Shared Jinja environment, including cache-busting versions for static files."""
from __future__ import annotations

from pathlib import Path

from fastapi.templating import Jinja2Templates

APP_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = APP_DIR / "templates"
STATIC_DIR = APP_DIR / "static"


def asset_version(filename: str) -> str:
    """Change the query string whenever the file contents change on disk.

    A git pull plus relaunch then loads fresh CSS and JS instead of a cached copy.
    """
    path = STATIC_DIR / filename
    try:
        return str(path.stat().st_mtime_ns)
    except OSError:
        return "0"


def make_templates() -> Jinja2Templates:
    templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
    templates.env.globals["asset_version"] = asset_version
    return templates

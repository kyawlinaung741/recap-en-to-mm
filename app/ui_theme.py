"""Shared desktop palettes. The selected palette is loaded at application startup."""
import json
from pathlib import Path

PALETTES = {
    "Light Blue": dict(bg="#e9ebf0", panel="#fafbfc", field="#f0f2f7", border="#d9dee8",
                       fg="#202736", muted="#596579", accent="#284ddd", hover="#2041c1"),
    "Dark Navy": dict(bg="#101624", panel="#192337", field="#111c2e", border="#33445e",
                      fg="#edf3ff", muted="#a7b8d1", accent="#3567df", hover="#2854c3"),
    "Lavender": dict(bg="#eee9f6", panel="#faf7ff", field="#f0eafa", border="#dcd0ed",
                     fg="#29223a", muted="#675777", accent="#7041bd", hover="#59309e"),
    "Mint Teal": dict(bg="#e2efec", panel="#f6fbf9", field="#e8f3ef", border="#c9e0d9",
                      fg="#19342e", muted="#47675f", accent="#08796d", hover="#086358"),
}

def selected_theme():
    try:
        config = json.loads((Path(__file__).resolve().parents[1] / "config.json").read_text(encoding="utf-8"))
        name = config.get("ui_theme", "Light Blue")
        return name if name in PALETTES else "Light Blue"
    except (OSError, ValueError, AttributeError):
        return "Light Blue"

THEME_NAME = selected_theme()
_palette = PALETTES[THEME_NAME]
BG, PANEL, FIELD, BORDER = (_palette[k] for k in ("bg", "panel", "field", "border"))
FG, MUTED, ACCENT, ACCENT_HOVER = (_palette[k] for k in ("fg", "muted", "accent", "hover"))
DANGER = "#ef6678" if THEME_NAME == "Dark Navy" else "#b42336"
SUCCESS = "#65d6a0" if THEME_NAME == "Dark Navy" else "#20734b"

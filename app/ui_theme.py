"""Dark desktop palettes. Legacy selections map to a dark equivalent."""
import json
from pathlib import Path

PALETTES = {
    "Graphite Orange": dict(bg="#101216", panel="#191c22", field="#14171c", border="#303641",
                            fg="#c4ccd8", muted="#8d99ab", accent="#ed8247", hover="#ff995b"),
    "Midnight Blue": dict(bg="#0d121c", panel="#161f2d", field="#101824", border="#2b394d",
                         fg="#c4ccd8", muted="#8b9bb1", accent="#5594eb", hover="#73a9f2"),
    "Deep Violet": dict(bg="#121019", panel="#1d192a", field="#171421", border="#393147",
                        fg="#c9c3d7", muted="#9b90ae", accent="#a384e8", hover="#b59af2"),
    "Tri Accent": dict(bg="#101216", panel="#191c22", field="#14171c", border="#303641",
                       fg="#c4ccd8", muted="#8d99ab", accent="#ed8247", hover="#ff995b"),
}
LEGACY = {"Light Blue": "Tri Accent", "Dark Navy": "Midnight Blue",
          "Lavender": "Deep Violet", "Mint Teal": "Tri Accent"}
TAB_COLORS = ("#ed8247", "#5594eb", "#a384e8")
ON_ACCENT = "#171a21"

def selected_theme():
    try:
        config = json.loads((Path(__file__).resolve().parents[1] / "config.json").read_text(encoding="utf-8"))
        name = config.get("ui_theme", "Tri Accent")
        name = LEGACY.get(name, name)
        return name if name in PALETTES else "Tri Accent"
    except (OSError, ValueError, AttributeError, TypeError):
        return "Tri Accent"

THEME_NAME = selected_theme()
_palette = PALETTES[THEME_NAME]
BG, PANEL, FIELD, BORDER = (_palette[k] for k in ("bg", "panel", "field", "border"))
FG, MUTED, ACCENT, ACCENT_HOVER = (_palette[k] for k in ("fg", "muted", "accent", "hover"))
DANGER = "#ef7785"
SUCCESS = "#65c69c"

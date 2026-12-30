"""Palette checks that do not require a Tk display."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from ui_theme import PALETTES, TAB_COLORS, ON_ACCENT


class DarkPaletteTests(unittest.TestCase):
    def test_all_surfaces_are_dark(self):
        for name, palette in PALETTES.items():
            for role in ("bg", "panel", "field", "border"):
                with self.subTest(theme=name, role=role):
                    color = palette[role]
                    self.assertLess(max(int(color[i:i+2], 16) for i in (1, 3, 5)), 85)

    def test_three_distinct_tab_accents(self):
        self.assertEqual(len(set(TAB_COLORS)), 3)
        self.assertLess(max(int(ON_ACCENT[i:i+2], 16) for i in (1, 3, 5)), 50)


if __name__ == "__main__":
    unittest.main()

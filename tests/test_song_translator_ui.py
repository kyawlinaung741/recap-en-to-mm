"""Tk layout/interaction smoke checks, skipped when no display is available."""
import sys
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from tkinter import ttk
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from song_translator_tab import SongTranslatorTab


class SongTranslatorUITests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tk display unavailable: {exc}")
        self.addCleanup(self.root.destroy)
        ttk.Style(self.root).theme_use("clam")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.cfg = {}
        self.root.geometry("1580x850")
        self.ui = SongTranslatorTab(self.root, cfg=self.cfg, save=lambda: None, tool=lambda _: "ffmpeg",
                                    jobs_dir=Path(self.tmp.name) / "jobs", env_path=lambda: "", can_start=lambda: True)
        self.addCleanup(self.ui.shutdown)
        self.ui.pack(fill="both", expand=True)
        self.root.update()

    def populate(self):
        self.ui.rows = [
            {"id": 1, "start": 0., "end": 2., "original": "Demo text", "translation": "စာ", "flags": []},
            {"id": 2, "start": 2., "end": 4., "original": "Another line", "translation": "စာ", "flags": ["Check meaning"]},
        ]
        self.ui.folder = Path(self.tmp.name)
        self.ui._refresh()
        self.ui._set_running(False)
        self.root.update()

    def test_layout_at_both_sizes(self):
        self.assertEqual(self.ui.target.get(), "Myanmar")
        self.assertEqual(self.ui.asr_name.get(), "Faster Whisper")
        for size in ("1580x850", "1100x660"):
            self.root.geometry(size)
            self.root.update()
            self.assertTrue(self.ui.start_btn.winfo_ismapped())
            self.assertTrue(self.ui.export_srt.winfo_ismapped())
            self.assertLessEqual(self.ui.export_srt.winfo_rootx() + self.ui.export_srt.winfo_width(),
                                 self.root.winfo_rootx() + self.root.winfo_width())
        self.assertEqual(self.ui.table["columns"], ("number", "time", "original", "translation"))

    def test_review_filter_and_editor(self):
        self.populate()
        self.assertEqual(self.ui.table.get_children(), ("1", "2"))
        self.ui.review_only.set(True)
        self.ui._refresh_table()
        self.assertEqual(self.ui.table.get_children(), ("2",))
        self.ui.table.selection_set("2")
        self.ui._select()
        self.ui._edit_selected()
        self.root.update()
        self.assertTrue(self.ui.editor.winfo_exists())
        self.ui.editor.destroy()
        self.ui.review_only.set(False)
        self.ui._refresh_table()
        self.assertEqual(self.ui.table.get_children(), ("1", "2"))

    def test_output_folder_used_for_export(self):
        self.populate()
        self.ui.rows[1]["flags"] = []
        output = Path(self.tmp.name) / "exports"
        self.ui.output_folder.set(str(output))
        out_file = output / "demo_my.txt"
        with patch("song_translator_tab.filedialog.asksaveasfilename", return_value=str(out_file)) as dialog:
            self.ui._export("txt")
        self.assertEqual(dialog.call_args.kwargs["initialdir"], str(output))
        self.assertTrue(out_file.exists())
        self.assertTrue((output / "demo_my_original.txt").exists())


if __name__ == "__main__":
    unittest.main()

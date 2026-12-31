"""Song Translator tab. Tk stays on its main thread; GPU work runs in a child."""
from __future__ import annotations

import json
import os
import queue
import signal
import subprocess
import sys
import threading
import time
import tkinter as tk
import wave
from pathlib import Path
from tkinter import font as tkfont, filedialog, messagebox, ttk
from uuid import uuid4

from song_translator_worker import EVENT, GPU_CHOICES, MODES, export_srt, export_subtitled_mp4, export_text, extract_audio, custom_model_ids, waveform, readable_subtitles, import_myanmar_srt, srt_time, write_json, parse_time, Translator

from recap_planner import GEMINI_MODEL_FALLBACK_CHAIN
from ui_theme import BG, PANEL, FIELD, FG, MUTED, ACCENT, BORDER, SUCCESS, DANGER, ON_ACCENT
LANGUAGES = {"Auto-detect": "auto", "English": "en", "Chinese": "zh", "Japanese": "ja",
             "Korean": "ko", "Thai": "th", "Hindi": "hi", "Spanish": "es", "French": "fr",
             "Vietnamese": "vi", "Myanmar": "my", "Indonesian": "id", "Russian": "ru"}


def protect_custom_key(value, *, decrypt=False):
    """Store credentials using Windows DPAPI for the current user."""
    import base64
    import ctypes
    from ctypes import wintypes

    if not value:
        return value
    if os.name != "nt":
        raise OSError("Remembering API keys requires Windows.")

    class Blob(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("data", ctypes.c_void_p)]

    raw = base64.b64decode(value, validate=True) if decrypt else value.encode("utf-8")
    buffer = ctypes.create_string_buffer(raw)
    source = Blob(len(raw), ctypes.addressof(buffer))
    target = Blob()
    library = ctypes.WinDLL("crypt32", use_last_error=True)
    operation = library.CryptUnprotectData if decrypt else library.CryptProtectData
    if not operation(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(target)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        result = ctypes.string_at(target.data, target.size)
        return result.decode("utf-8") if decrypt else base64.b64encode(result).decode("ascii")
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(target.data))


class SongTranslatorTab(ttk.Frame):
    def __init__(self, master, *, cfg, save, tool, jobs_dir, env_path, can_start):
        super().__init__(master, padding=8)
        self.cfg, self.save, self.tool, self.jobs_dir = cfg, save, tool, jobs_dir
        self.env_path, self.can_start = env_path, can_start
        saved = cfg.setdefault("song_translator", {})
        self.video_review_layout = saved.setdefault("video_review_layout", {})
        self.source = tk.StringVar()
        self.preview_token = None
        self.preview_audio = None
        self.target = tk.StringVar(value="Myanmar")
        self.asr_name = tk.StringVar(value="Faster Whisper")
        self.output_folder = tk.StringVar(value=saved.get("output_folder") or str(jobs_dir.parent / "output"))
        self.mood = tk.StringVar(value="Not analyzed")
        self.theme = tk.StringVar(value="Not analyzed")
        self.review_only = tk.BooleanVar(value=False)
        self.run_state = "idle"
        self.log_lines = []
        self.installed_models = ()
        self.custom_models = ()
        self.custom_api_key = None
        try:
            self.custom_api_key = protect_custom_key(saved.get("custom_key_protected"), decrypt=True)
        except (OSError, ValueError, TypeError):
            pass
        self.custom_url = tk.StringVar(value=saved.get("custom_url", "http://127.0.0.1:1234/v1"))
        self.custom_model = tk.StringVar(value=saved.get("custom_model", ""))
        self.log_view = self.editor = None
        self.language = tk.StringVar(value=saved.get("language", "Auto-detect"))
        self.whisper = tk.StringVar(value=saved.get("whisper", "medium"))
        self.device = tk.StringVar(value=saved["device"] if saved.get("device") in GPU_CHOICES else GPU_CHOICES[0])
        self.engine = tk.StringVar(value=saved.get("engine", "Ollama"))
        self.ollama_model = tk.StringVar(value=saved.get("ollama_model", "qwen3-local:8b"))
        self.gemini_model = tk.StringVar(value=saved.get("gemini_model", cfg.get("gemini_text_model", "gemini-4-hydrogen")))
        self.mode = tk.StringVar(value=saved.get("mode", "Natural + Poetic"))
        self.ollama_prompt = str(saved.get("ollama_prompt", saved.get("custom_prompt")) or "")
        self.gemini_prompt = str(saved.get("gemini_prompt", saved.get("custom_prompt")) or "")
        self.temperature = float(saved.get("temperature", 0.3))
        self.keep_names = bool(saved.get("keep_names", False))
        self.romanize = bool(saved.get("romanize", False))
        self.separate = tk.BooleanVar(value=saved.get("separate", False))
        self.status = tk.StringVar(value="Select a local audio or video file")
        self.percent = tk.DoubleVar()
        self.events = queue.Queue()
        self.proc = None
        self.thread = None
        self.stopping = False
        self.rows, self.context, self.peaks = [], "", []
        self.audio, self.folder = None, None
        self.duration = 0.
        self.play_started = None
        self.play_offset = 0.
        self.play_end = 0.
        self.selected_id = None
        self.closed = False
        self._log_restore_job = None
        self._build()
        self._pump_job = self.after(100, self._pump)
        for key in ("output_folder", "language", "whisper", "device", "engine",
                    "ollama_model", "gemini_model", "custom_url", "custom_model", "mode", "separate"):
            getattr(self, key).trace_add("write", lambda *_, setting=key: self._remember_setting(setting))

    def _remember_setting(self, setting):
        self.cfg["song_translator"][setting] = getattr(self, setting).get()
        self._save_song_preferences()

    def _save_song_preferences(self):
        try:
            self.save()
        except OSError as exc:
            self._log(f"Could not save Song Translator settings: {exc}")

    @property
    def busy(self):
        return self.proc is not None

    def _combo(self, parent, **options):
        options.pop("style", None)
        widget = ttk.Combobox(parent, **options)
        style_name = f"{widget.winfo_id()}.Song.TCombobox"

        def fit_choices():
            popup = widget.tk.call("ttk::combobox::PopdownWindow", str(widget))
            font = tkfont.Font(root=widget, font=widget.tk.call(popup + ".f.l", "cget", "-font"))
            requested = max((font.measure(value) + 36 for value in widget["values"]), default=0)
            screen = widget.winfo_screenwidth()
            width = max(widget.winfo_width(), min(requested, screen))
            shift = min(0, screen - widget.winfo_rootx() - width)
            ttk.Style(widget).configure(style_name, postoffset=(shift, 0, width-widget.winfo_width(), 0))

        widget.configure(style=style_name, postcommand=fit_choices)
        return widget

    def _build(self):
        """Source bar, three workspace panels and a fixed progress/export footer."""
        style = ttk.Style(self)
        style.configure("Song.TLabel", background=PANEL, foreground=FG, font=("Segoe UI", 11))
        style.configure("Song.Muted.TLabel", background=PANEL, foreground=MUTED, font=("Segoe UI", 9))
        style.configure("Song.Title.TLabel", background=PANEL, foreground=FG, font=("Segoe UI Semibold", 15))
        style.configure("Song.TEntry", fieldbackground=FIELD, foreground=FG, padding=5, bordercolor=BORDER,
                        lightcolor=BORDER, darkcolor=BORDER, insertcolor=FG)
        style.map("Song.TEntry", fieldbackground=[("readonly", FIELD), ("disabled", PANEL)],
                  foreground=[("readonly", FG), ("disabled", MUTED)],
                  bordercolor=[("focus", ACCENT)])
        for orientation in ("Vertical", "Horizontal"):
            style.configure(f"Song.{orientation}.TScrollbar", background=BORDER, troughcolor=FIELD,
                            arrowcolor=MUTED, bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER)
            style.map(f"Song.{orientation}.TScrollbar", background=[("active", BORDER)])
        style.configure("Song.TCombobox", fieldbackground=FIELD, foreground=FG, background=PANEL,
                        arrowcolor=FG, padding=5, bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER)
        style.map("Song.TCombobox", fieldbackground=[("readonly", FIELD)], foreground=[("readonly", FG)],
                  selectbackground=[("readonly", FIELD)], selectforeground=[("readonly", FG)])
        style.configure("Song.TButton", background="#274463", foreground="#f1f6ff", padding=(10, 6),
                        bordercolor="#1a324c", lightcolor="#6488aa", darkcolor="#14283f",
                        relief="raised", borderwidth=2, font=("Segoe UI", 11))
        style.map("Song.TButton", background=[("disabled", FIELD), ("pressed", "#203953"), ("active", "#365b80")],
                  relief=[("pressed", "sunken")],
                  foreground=[("disabled", MUTED)])
        style.configure("Song.Start.TButton", background=ACCENT, foreground=ON_ACCENT,
                        font=("Segoe UI Semibold", 12), padding=(8, 10), bordercolor=ACCENT, lightcolor=FG, darkcolor=BORDER, relief="raised", borderwidth=2)
        style.map("Song.Start.TButton", background=[("disabled", BORDER), ("active", ACCENT)], relief=[("pressed", "sunken")])
        style.configure("Song.TRadiobutton", background=PANEL, foreground=FG, font=("Segoe UI", 11))
        style.configure("Song.TCheckbutton", background=PANEL, foreground=FG, font=("Segoe UI", 11))
        style.map("Song.TCheckbutton", background=[("active", PANEL)], indicatorcolor=[("selected", ACCENT), ("!selected", FIELD)])
        style.map("Song.TRadiobutton", background=[("active", PANEL)], indicatorcolor=[("selected", ACCENT), ("!selected", FIELD)])
        style.configure("Song.Treeview", background=FIELD, fieldbackground=PANEL, foreground=FG,
                        rowheight=43, font=("Myanmar Text", 11), bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER)
        style.configure("Song.Treeview.Heading", background=BG, foreground=FG,
                        font=("Segoe UI Semibold", 11), padding=(7, 8), relief="flat", bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER)
        style.map("Song.Treeview", background=[("selected", ACCENT)], foreground=[("selected", ON_ACCENT)])

        def panel(parent, **kwargs):
            return tk.Frame(parent, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, **kwargs)

        def label(parent, text, **kwargs):
            return ttk.Label(parent, text=text, style="Song.TLabel", **kwargs)

        def button(parent, text, command, **kwargs):
            return ttk.Button(parent, text=text, command=command, style="Song.TButton", **kwargs)

        self.settings = []
        def track(widget, state="normal"):
            self.settings.append((widget, state))
            return widget

        def combo(parent, var, choices, width=10):
            return track(self._combo(parent, textvariable=var, values=choices, state="readonly",
                                      style="Song.TCombobox", width=width), "readonly")

        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        top = panel(self, padx=12, pady=10)
        top.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        # Source file spans the top row, then language and output settings share the second row.
        for col, weight in ((1, 2), (3, 1), (5, 3)):
            top.columnconfigure(col, weight=weight)
        label(top, "Source file:").grid(row=0, column=0, sticky="w", padx=(0, 8))
        track(ttk.Entry(top, textvariable=self.source, style="Song.TEntry")).grid(
            row=0, column=1, columnspan=5, sticky="ew", padx=(0, 8))
        track(button(top, "Browse…", self._browse)).grid(row=0, column=6, sticky="ew")
        label(top, "Source language:").grid(row=1, column=0, sticky="w", pady=(10, 0), padx=(0, 8))
        combo(top, self.language, list(LANGUAGES), 13).grid(row=1, column=1, sticky="ew", pady=(10, 0), padx=(0, 12))
        label(top, "Target language:").grid(row=1, column=2, sticky="w", pady=(10, 0), padx=(0, 8))
        ttk.Entry(top, textvariable=self.target, state="readonly", style="Song.TEntry", width=9).grid(
            row=1, column=3, sticky="ew", pady=(10, 0), padx=(0, 12))
        label(top, "Output folder:").grid(row=1, column=4, sticky="w", pady=(10, 0), padx=(0, 8))
        track(ttk.Entry(top, textvariable=self.output_folder, style="Song.TEntry", width=12)).grid(
            row=1, column=5, sticky="ew", pady=(10, 0), padx=(0, 8))
        track(button(top, "Browse…", self._browse_output)).grid(row=1, column=6, sticky="ew", pady=(10, 0))

        workspace = ttk.Panedwindow(self, orient="horizontal")
        workspace.grid(row=1, column=0, sticky="nsew")
        left = panel(workspace, padx=10, pady=10)
        workspace.add(left, weight=0)
        left.columnconfigure(0, weight=1)
        left.rowconfigure(0, weight=1)
        center = panel(workspace, padx=7, pady=7)
        workspace.add(center, weight=1)
        center.columnconfigure(0, weight=1)
        center.rowconfigure(1, weight=1)
        sidebar = ttk.Panedwindow(workspace, orient="vertical")
        workspace.add(sidebar, weight=0)
        right = panel(sidebar, padx=10, pady=10)
        sidebar.add(right, weight=1)
        right.columnconfigure(0, weight=1, minsize=218)
        right.rowconfigure(5, weight=1)

        # Scroll only the settings section on short screens; Start/Stop remain visible.
        settings_canvas = tk.Canvas(left, bg=PANEL, width=318, height=340, highlightthickness=0)
        settings_canvas.grid(row=0, column=0, sticky="nsew")
        settings_scroll = ttk.Scrollbar(left, orient="vertical", command=settings_canvas.yview, style="Song.Vertical.TScrollbar")
        settings_canvas.configure(yscrollcommand=settings_scroll.set)
        settings = tk.Frame(settings_canvas, bg=PANEL)
        window = settings_canvas.create_window((0, 0), window=settings, anchor="nw")
        settings.columnconfigure(1, weight=1)

        def fit_settings(_=None):
            settings_canvas.configure(scrollregion=settings_canvas.bbox("all"))
            if settings.winfo_reqheight() > settings_canvas.winfo_height():
                settings_scroll.grid(row=0, column=1, sticky="ns")
            else:
                settings_scroll.grid_remove()
                settings_canvas.yview_moveto(0)
        settings.bind("<Configure>", fit_settings)
        settings_canvas.bind("<Configure>", lambda e: (settings_canvas.itemconfigure(window, width=e.width), fit_settings()))
        settings_canvas.bind("<MouseWheel>", lambda e: settings_canvas.yview_scroll(-int(e.delta/120), "units"))

        def setting(row, text, widget, compact=False):
            label(settings, text).grid(row=row, column=0, sticky="w", pady=5, padx=(0, 8))
            if compact:
                slot = tk.Frame(settings, bg=PANEL, height=widget.winfo_reqheight())
                slot.grid(row=row, column=1, sticky="ew", pady=5)
                widget.place(in_=slot, relwidth=2/3, relheight=1)
                widget.lift(slot)

            else:
                widget.grid(row=row, column=1, sticky="ew", pady=5)

        self.separation_choice = tk.StringVar(value="Demucs (optional)" if self.separate.get() else "Off")
        separation = combo(settings, self.separation_choice, ("Off", "Demucs (optional)"), 16)
        separation.bind("<<ComboboxSelected>>", lambda _: (self.separate.set(self.separation_choice.get() != "Off"), self._draw_stages()))
        setting(0, "Vocal separation:", separation)
        setting(1, "ASR:", ttk.Entry(settings, textvariable=self.asr_name, style="Song.TEntry", width=13, state="readonly"))
        setting(2, "Model:", combo(settings, self.whisper, ("small", "medium", "large-v3", "turbo"), 13), compact=True)
        setting(3, "GPU chips:", combo(settings, self.device, GPU_CHOICES, 22), compact=True)
        provider = combo(settings, self.engine, ("Ollama", "Gemini", "Custom AI"), 16)
        provider.bind("<<ComboboxSelected>>", self._engine_changed)
        setting(4, "Translation AI", provider)
        self.model_entry = track(self._combo(settings, textvariable=self.ollama_model, style="Song.TCombobox", width=13))
        setting(5, "Model:", self.model_entry, compact=True)
        self.refresh_models = track(button(settings, "Refresh Ollama models", self._refresh_models))
        self.refresh_models.grid(row=6, column=1, sticky="w", pady=(0, 5))
        track(button(settings, "Custom AI settings…", self._custom_settings)).grid(row=12, column=0, columnspan=2, sticky="ew")
        setting(7, "Style:", combo(settings, self.mode, MODES, 13), compact=True)
        label(settings, "✓  Preserve meaning & imagery", foreground=ACCENT).grid(
            row=8, column=0, columnspan=2, sticky="w", pady=(8, 5))
        self.translation_options = track(button(settings, "Translation options…", self._translation_options))
        self.translation_options.grid(row=9, column=0, columnspan=2, sticky="ew", pady=(8, 4))
        track(button(settings, "AI model manager…", self._model_manager)).grid(
            row=10, column=0, columnspan=2, sticky="ew", pady=(3, 4))
        track(button(settings, "Advanced audio settings…", self._audio_options)).grid(
            row=11, column=0, columnspan=2, sticky="ew", pady=(3, 4))
        self._engine_changed()

        def scroll_options(event):
            if settings_scroll.winfo_ismapped():
                steps = max(1, abs(event.delta) // 120)
                settings_canvas.yview_scroll(-steps if event.delta > 0 else steps, "units")
            return "break"

        children = [settings_canvas, settings_scroll]
        while children:
            widget = children.pop()
            widget.bind("<MouseWheel>", scroll_options)
            children.extend(widget.winfo_children())

        self.start_btn = ttk.Button(left, text="START TRANSLATION", style="Song.Start.TButton", command=self._start)
        self.start_btn.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 7))
        self.stop_btn = button(left, "STOP", self._stop, state="disabled")
        self.stop_btn.grid(row=2, column=0, columnspan=2, sticky="ew")

        player = tk.Frame(center, bg=FIELD, highlightbackground=BORDER, highlightthickness=1, padx=8, pady=7)
        player.grid(row=0, column=0, sticky="ew", pady=(0, 7))
        player.columnconfigure(3, weight=1)
        # Draw simple transport icons as Tk images (no font-specific playback glyph).
        self.play_icon = tk.PhotoImage(master=self, width=22, height=22)
        self.pause_icon = tk.PhotoImage(master=self, width=22, height=22)
        for y in range(3, 19):
            width = 1 + min(y - 3, 18 - y) * 2
            self.play_icon.put(FG, to=(5, y, 5 + width, y + 1))
        for x in (5, 13):
            self.pause_icon.put(FG, to=(x, 3, x + 4, 19))
        self.play_button = ttk.Button(player, image=self.play_icon, command=self._toggle_play,
                                      style="Song.TButton", state="disabled", takefocus=True)
        self.play_button.grid(row=0, column=0, rowspan=2, sticky="ns", padx=(0, 9))
        self.clock = tk.Label(player, text="00:00 / 00:00", bg=FIELD, fg=FG, font=("Segoe UI", 11))
        self.clock.grid(row=0, column=1, sticky="w", padx=(0, 8))
        self.play_line_button = button(player, "Play line", self._play_line, state="disabled")
        self.play_line_button.grid(row=1, column=1, sticky="w", padx=(0, 8))
        self.canvas = tk.Canvas(player, height=52, width=1, bg=FIELD, highlightthickness=0, cursor="hand2")
        self.canvas.grid(row=0, column=3, sticky="ew")
        self.seekbar = tk.Canvas(player, height=18, width=1, bg=FIELD, highlightthickness=0, cursor="hand2")
        self.seekbar.grid(row=1, column=3, sticky="ew")
        for canvas in (self.canvas, self.seekbar):
            canvas.bind("<Configure>", lambda _: self._draw_wave())
            canvas.bind("<Button-1>", self._seek)

        table_box = tk.Frame(center, bg=PANEL)
        table_box.grid(row=1, column=0, sticky="nsew")
        table_box.rowconfigure(0, weight=1)
        table_box.columnconfigure(0, weight=1)
        self.table = tk.Text(table_box, wrap="word", width=1, height=8, bg=FIELD, fg=FG,
                             font=("Myanmar Text", 11), relief="flat", padx=10, pady=6,
                             cursor="arrow", state="disabled")
        self.table.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(table_box, orient="vertical", command=self.table.yview, style="Song.Vertical.TScrollbar")
        scroll.grid(row=0, column=1, sticky="ns")
        self.table.configure(yscrollcommand=scroll.set)
        self.table.tag_configure("caption_time", foreground=MUTED, spacing1=8)
        self.table.tag_configure("myanmar", spacing3=8)
        self.table.tag_configure("picked", background=BORDER)
        self.table.tag_configure("playing", background=ACCENT, foreground=ON_ACCENT)
        self.visible_lyrics = {}
        self.active_lyric = None
        self.table.bind("<Button-1>", self._pick_lyric)
        self.table.bind("<Double-1>", self._edit_at_pointer)
        self.table.bind("<Return>", lambda _: self._edit_selected())
        table_tools = tk.Frame(center, bg=PANEL)
        table_tools.grid(row=2, column=0, sticky="ew", pady=(5, 0))
        self.line_hint = ttk.Label(table_tools, text="Double-click a lyric to edit", style="Song.Muted.TLabel")
        self.line_hint.pack(side="left", fill="x", expand=True)
        button(table_tools, "Import SRT", self._import_srt).pack(side="right", padx=4)
        button(table_tools, "Video review", self._video_review).pack(side="right", padx=4)
        self.edit_btn = button(table_tools, "Edit selected line", self._edit_selected, state="disabled")
        self.edit_btn.pack(side="right")

        ttk.Label(right, text="Song context", style="Song.Title.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 7))
        tk.Frame(right, bg=BORDER, height=1).grid(row=1, column=0, sticky="ew", pady=(0, 9))
        label(right, "Mood:").grid(row=2, column=0, sticky="w")
        ttk.Entry(right, textvariable=self.mood, state="readonly", style="Song.TEntry", width=19).grid(
            row=3, column=0, sticky="ew", pady=(3, 9))
        theme_group = tk.Frame(right, bg=PANEL)
        theme_group.grid(row=4, column=0, sticky="ew")
        label(theme_group, "Theme:").pack(anchor="w")
        ttk.Entry(theme_group, textvariable=self.theme, state="readonly", style="Song.TEntry", width=19).pack(
            fill="x", pady=(3, 7))
        self.context_view = tk.Text(right, width=23, height=4, bg=FIELD, fg=FG, wrap="word",
                                    font=("Myanmar Text", 11), relief="flat", padx=6, pady=6, highlightthickness=1, highlightbackground=BORDER)
        self.context_view.grid(row=5, column=0, sticky="nsew", pady=(0, 7))
        self.context_view.configure(state="disabled")
        ttk.Checkbutton(right, text="Review uncertain lines", variable=self.review_only,
                        command=self._refresh_table, style="Song.TCheckbutton").grid(row=6, column=0, sticky="w")
        self.review = ttk.Label(right, text="No transcript", style="Song.Muted.TLabel")
        self.review.grid(row=7, column=0, sticky="w", pady=(4, 6))
        logs = panel(sidebar, padx=10, pady=8)
        sidebar.add(logs, weight=1)

        def restore_log_size(_event):
            self._log_restore_job = None
            fraction = self.cfg["song_translator"].get("log_divider")
            if isinstance(fraction, (int, float)):
                sidebar.sashpos(0, round(sidebar.winfo_height() * fraction))

        def save_log_size(_event):
            height = sidebar.winfo_height()
            if height > 1:
                self.cfg["song_translator"]["log_divider"] = sidebar.sashpos(0) / height
                self._save_song_preferences()

        def schedule_log_restore(_event):
            if not self.closed and self._log_restore_job is None:
                self._log_restore_job = self.after_idle(restore_log_size, None)

        sidebar.bind("<Map>", schedule_log_restore, add="+")
        sidebar.bind("<ButtonRelease-1>", save_log_size, add="+")
        logs.columnconfigure(0, weight=1)
        logs.rowconfigure(1, weight=1)
        label(logs, "Run log · Drag divider to resize").grid(row=0, column=0, sticky="w", pady=(0, 4))
        log_panel = tk.Frame(logs, bg=PANEL)
        log_panel.grid(row=1, column=0, sticky="nsew")
        self.log_view = tk.Text(log_panel, width=23, height=5, bg=FIELD, fg=FG,
                                wrap="word", font=("Consolas", 9), state="disabled")
        scroll = ttk.Scrollbar(log_panel, command=self.log_view.yview)
        scroll.pack(side="right", fill="y")
        self.log_view.configure(yscrollcommand=scroll.set)
        self.log_view.pack(side="left", fill="both", expand=True)
        actions = ttk.Frame(logs)
        actions.grid(row=2, column=0, sticky="ew", pady=(4, 0))
        button(actions, "Copy", self._copy_log).pack(side="left")
        button(actions, "Save log…", self._save_log).pack(side="left", padx=(4, 0))

        footer = panel(self, padx=10, pady=8)
        footer.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        footer.columnconfigure(0, weight=1)
        self.stages = tk.Canvas(footer, width=1, height=38, bg=PANEL, highlightthickness=0)
        self.stages.grid(row=0, column=0, columnspan=4, sticky="ew")
        self.stages.bind("<Configure>", lambda _: self._draw_stages())
        self.progress_status = tk.StringVar()
        def update_progress(*_):
            self.progress_status.set(f"{self.percent.get():.0f}% · {self.status.get()}")
        self.percent.trace_add("write", update_progress)
        self.status.trace_add("write", update_progress)
        update_progress()
        self.status_label = ttk.Label(footer, textvariable=self.progress_status, style="Song.Muted.TLabel")
        self.status_label.grid(row=1, column=0, sticky="ew", padx=(0, 8))
        self.export_txt = button(footer, "Export TXT", lambda: self._export("txt"), state="disabled")
        self.export_srt = button(footer, "Export SRT", lambda: self._export("srt"), state="disabled")
        self.export_txt.grid(row=1, column=1, padx=(4, 0), sticky="e")
        self.export_srt.grid(row=1, column=2, padx=(6, 0), sticky="e")
        self.export_video = button(footer, "Export MP4", lambda: self._export("mp4"), state="disabled")
        self.export_video.grid(row=2, column=0, columnspan=4, sticky="e", pady=(4, 0))
        self._wide_footer = None
        def place_footer(event):
            wide = event.width >= 1350
            if wide != self._wide_footer:
                self._wide_footer = wide
                if wide:
                    self.stages.grid_configure(row=0, column=0, columnspan=1, padx=(0, 12))
                    self.status_label.grid_configure(row=0, column=1, columnspan=1, padx=(0, 8))
                    self.export_txt.grid_configure(row=0, column=2)
                    self.export_srt.grid_configure(row=0, column=3)
                else:
                    self.stages.grid_configure(row=0, column=0, columnspan=4, padx=0)
                    self.status_label.grid_configure(row=1, column=0, columnspan=2, padx=(0, 8))
                    self.export_txt.grid_configure(row=1, column=2)
                    self.export_srt.grid_configure(row=1, column=3)
            self.status_label.configure(wraplength=200 if wide else max(200, event.width-290))
        footer.bind("<Configure>", place_footer)
        self.percent.trace_add("write", lambda *_: self._draw_stages())

    def _settings_window(self, title, height):
        window = tk.Toplevel(self)
        window.title(title)
        window.configure(bg=PANEL)
        window.transient(self.winfo_toplevel())
        window.geometry(f"490x{height}")
        window.minsize(400, 240)
        body = ttk.Frame(window, padding=18)
        body.pack(fill="both", expand=True)
        body.columnconfigure(1, weight=1)
        ttk.Label(body, text=title, font=("Segoe UI Semibold", 15)).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 14))
        return window, body

    def _model_manager(self):
        if self.busy:
            return
        window, body = self._settings_window("AI model manager", 300)
        engine = tk.StringVar(value=self.engine.get() if self.engine.get() != "Custom AI" else "Ollama")
        ollama = tk.StringVar(value=self.ollama_model.get())
        gemini = tk.StringVar(value=self.gemini_model.get())
        ttk.Label(body, text="Provider").grid(row=1, column=0, sticky="w", pady=6)
        provider = self._combo(body, textvariable=engine, values=("Ollama", "Gemini"), state="readonly")
        provider.grid(row=1, column=1, sticky="ew", pady=6)
        ttk.Label(body, text="Model").grid(row=2, column=0, sticky="w", pady=6)
        model = self._combo(body)
        model.grid(row=2, column=1, sticky="ew", pady=6)
        def sync(*_):
            model.configure(textvariable=ollama if engine.get() == "Ollama" else gemini,
                            values=self.installed_models if engine.get() == "Ollama" else GEMINI_MODEL_FALLBACK_CHAIN)
            refresh.configure(state="normal" if engine.get() == "Ollama" else "disabled")
        refresh = ttk.Button(body, text="Refresh installed Ollama models", style="Song.TButton", command=self._refresh_models)
        refresh.grid(row=3, column=1, sticky="ew", pady=6)
        ttk.Label(body, text="Refresh reads the local Ollama model list. No model is downloaded.",
                  wraplength=420).grid(row=4, column=0, columnspan=2, sticky="w", pady=8)
        actions = ttk.Frame(body)
        actions.grid(row=5, column=0, columnspan=2, sticky="e", pady=10)
        def save():
            self.engine.set(engine.get())
            self.ollama_model.set(ollama.get().strip())
            self.gemini_model.set(gemini.get().strip())
            self._engine_changed()
            self.cfg.setdefault("song_translator", {}).update(
                engine=self.engine.get(), ollama_model=self.ollama_model.get(), gemini_model=self.gemini_model.get())
            self.save()
            window.destroy()
        ttk.Button(actions, text="Cancel", style="Song.TButton", command=window.destroy).pack(side="right")
        ttk.Button(actions, text="Save", style="Song.Start.TButton", command=save).pack(side="right", padx=8)
        sync()
        provider.bind("<<ComboboxSelected>>", sync)
        window.grab_set()

    def _audio_options(self):
        if self.busy:
            return
        window, body = self._settings_window("Advanced audio settings", 290)
        whisper = tk.StringVar(value=self.whisper.get())
        device = tk.StringVar(value=self.device.get())
        separate = tk.BooleanVar(value=self.separate.get())
        for row, title, var, choices in (
            (1, "Whisper model", whisper, ("small", "medium", "large-v3", "turbo")),
            (2, "GPU chips", device, GPU_CHOICES),
        ):
            ttk.Label(body, text=title).grid(row=row, column=0, sticky="w", padx=(0, 10), pady=6)
            self._combo(body, textvariable=var, values=choices, state="readonly").grid(
                row=row, column=1, sticky="ew", pady=6)
        ttk.Checkbutton(body, text="Separate vocals with Demucs (optional)", variable=separate).grid(
            row=3, column=0, columnspan=2, sticky="w", pady=8)
        ttk.Label(body, text="Demucs requires the optional Song Extras installation.",
                  wraplength=420).grid(row=4, column=0, columnspan=2, sticky="w")
        actions = ttk.Frame(body)
        actions.grid(row=5, column=0, columnspan=2, sticky="e", pady=12)
        def save():
            self.whisper.set(whisper.get())
            self.device.set(device.get())
            self.separate.set(separate.get())
            self.separation_choice.set("Demucs (optional)" if separate.get() else "Off")
            self._draw_stages()
            self.cfg.setdefault("song_translator", {}).update(
                whisper=whisper.get(), device=device.get(), separate=separate.get())
            self.save()
            window.destroy()
        ttk.Button(actions, text="Cancel", style="Song.TButton", command=window.destroy).pack(side="right")
        ttk.Button(actions, text="Save", style="Song.Start.TButton", command=save).pack(side="right", padx=8)
        window.grab_set()

    def _translation_options(self):
        if self.busy:
            return
        window = tk.Toplevel(self)
        window.title("Translation options")
        window.configure(bg=PANEL)
        window.transient(self.winfo_toplevel())
        window.geometry("620x540")
        window.minsize(460, 440)
        body = ttk.Frame(window, padding=16)
        body.pack(fill="both", expand=True)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(2, weight=1)
        ttk.Label(body, text="Custom translation instructions", font=("Segoe UI Semibold", 14)).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))
        ttk.Label(body, text="Extra instructions for each engine").grid(
            row=1, column=0, columnspan=2, sticky="w")
        editors = ttk.Notebook(body)
        editors.grid(row=2, column=0, columnspan=2, sticky="nsew", pady=(4, 8))
        def prompt_editor(label, value):
            page = ttk.Frame(editors)
            editors.add(page, text=label)
            text = tk.Text(page, wrap="word", bg=FIELD, fg=FG, insertbackground=FG, height=5,
                           relief="flat", padx=8, pady=8, font=("Myanmar Text", 11))
            text.pack(fill="both", expand=True)
            text.insert("1.0", value)
            return text
        ollama = prompt_editor("Ollama draft", self.ollama_prompt)
        gemini = prompt_editor("Gemini translation / review", self.gemini_prompt)
        ttk.Label(body, text="Style").grid(row=3, column=0, sticky="w")
        mode = tk.StringVar(value=self.mode.get())
        self._combo(body, textvariable=mode, values=MODES, state="readonly").grid(row=3, column=1, sticky="ew")
        ttk.Label(body, text="Temperature").grid(row=4, column=0, sticky="w", pady=8)
        temp = tk.StringVar(value=str(self.temperature))
        ttk.Spinbox(body, from_=0, to=1, increment=0.05, textvariable=temp, width=8).grid(row=4, column=1, sticky="w")
        names = tk.BooleanVar(value=self.keep_names)
        roman = tk.BooleanVar(value=self.romanize)
        ttk.Checkbutton(body, text="Keep artist and place names in original script", variable=names).grid(
            row=5, column=0, columnspan=2, sticky="w", pady=3)
        ttk.Label(body, text="One translation per source line · timestamps preserved").grid(
            row=6, column=0, columnspan=2, sticky="w", pady=3)
        ttk.Checkbutton(body, text="Add romanized pronunciation", variable=roman).grid(
            row=7, column=0, columnspan=2, sticky="w", pady=3)
        actions = ttk.Frame(body)
        actions.grid(row=8, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        def reset():
            ollama.delete("1.0", "end")
            gemini.delete("1.0", "end")
            mode.set("Natural + Poetic")
            temp.set("0.30")
            names.set(False)
            roman.set(False)
        def save_options():
            try:
                value = float(temp.get())
                if not 0 <= value <= 1:
                    raise ValueError
            except ValueError:
                messagebox.showerror("Translation options", "Temperature must be between 0 and 1.", parent=window)
                return
            self.mode.set(mode.get())
            self.ollama_prompt = ollama.get("1.0", "end-1c").strip()[:4000]
            self.gemini_prompt = gemini.get("1.0", "end-1c").strip()[:4000]
            self.temperature = value
            self.keep_names, self.romanize = names.get(), roman.get()
            saved = self.cfg.setdefault("song_translator", {})
            saved.update(mode=self.mode.get(), ollama_prompt=self.ollama_prompt, gemini_prompt=self.gemini_prompt, temperature=value,
                         keep_names=self.keep_names, romanize=self.romanize)
            self.save()
            window.destroy()
        ttk.Button(actions, text="Reset defaults", style="Song.TButton", command=reset).pack(side="left")
        ttk.Button(actions, text="Cancel", style="Song.TButton", command=window.destroy).pack(side="right")
        ttk.Button(actions, text="Apply", style="Song.Start.TButton", command=save_options).pack(side="right", padx=8)
        window.grab_set()

    def _selected_model(self):
        return {"Gemini": self.gemini_model, "Ollama": self.ollama_model,
                "Custom AI": self.custom_model}[self.engine.get()]

    def _engine_changed(self, _event=None):
        engine = self.engine.get()
        models = {"Gemini": GEMINI_MODEL_FALLBACK_CHAIN, "Ollama": self.installed_models,
                  "Custom AI": self.custom_models}[engine]
        self.model_entry.configure(textvariable=self._selected_model(), values=models)
        self.refresh_models.configure(text="Refresh models", state="disabled" if engine == "Gemini" else "normal")
        if engine == "Custom AI" and not models:
            self._refresh_models()

    def _custom_settings(self):
        window, body = self._settings_window("Custom AI", 280)
        url = tk.StringVar(value=self.custom_url.get())
        ttk.Label(body, text="OpenAI-compatible API URL (including /v1)").grid(row=1, column=0, columnspan=2, sticky="w")
        ttk.Entry(body, textvariable=url).grid(row=2, column=0, columnspan=2, sticky="ew", pady=8)
        key = tk.StringVar(value=self.custom_api_key or "")
        ttk.Label(body, text="API key (optional)").grid(
            row=3, column=0, columnspan=2, sticky="w")
        ttk.Entry(body, textvariable=key, show="*").grid(
            row=4, column=0, columnspan=2, sticky="ew", pady=8)

        def connect():
            entered = key.get().strip()
            endpoint = url.get().strip().rstrip("/")
            saved = self.cfg["song_translator"]
            try:
                saved["custom_key_protected"] = protect_custom_key(entered)
            except OSError:
                messagebox.showerror("Custom AI", "Could not securely save the API key.", parent=window)
                return
            self.custom_api_key = entered
            if endpoint != self.custom_url.get():
                self.custom_model.set("")
            self.custom_url.set(endpoint)
            self.custom_models = ()
            self.engine.set("Custom AI")
            self._engine_changed()
            window.destroy()

        ttk.Button(body, text="Save and load models", style="Song.TButton", command=connect).grid(row=5, column=1, sticky="e", pady=8)

    def _refresh_models(self):
        engine = self.engine.get()
        url, env_path = self.custom_url.get(), self.env_path()
        api_key = self.custom_api_key
        def fetch():
            if engine == "Custom AI":
                try:
                    names = custom_model_ids(url, env_path, api_key)
                    self.events.put(dict(kind="custom_models", url=url, names=names))
                except Exception as exc:
                    self.events.put(dict(kind="log", text=f"Custom AI model list failed: {type(exc).__name__}"))
                return
            try:
                import requests
                session = requests.Session()
                session.trust_env = False
                response = session.get("http://127.0.0.1:11434/api/tags", timeout=5)
                response.raise_for_status()
                names = [m["name"] for m in response.json().get("models", []) if not m.get("remote_model")
                         and not m.get("remote_host") and not m["name"].endswith(":cloud")]
                self.events.put({"kind": "models", "names": names})
            except Exception as exc:
                self.events.put({"kind": "log", "text": "Ollama unavailable: " + str(exc)})
        threading.Thread(target=fetch, daemon=True).start()

    def _browse(self):
        path = filedialog.askopenfilename(filetypes=[("Audio / video", "*.mp3 *.wav *.m4a *.flac *.ogg *.aac *.mp4 *.mkv *.webm *.mov"), ("All", "*.*")])
        if not path or self.busy:
            return
        self._stop_audio()
        self.source.set(path)
        if self.preview_audio:
            self.preview_audio.unlink(missing_ok=True)
            self.preview_audio.with_suffix(".playback.wav").unlink(missing_ok=True)
            self.preview_audio = None
        self.rows, self.context, self.peaks = [], "", []
        self.audio, self.duration, self.selected_id = None, 0., None
        self.play_offset = 0.
        self.run_state = "idle"
        self.percent.set(0)
        self._refresh()
        self.play_button.configure(state="disabled")
        self._draw_wave()
        self.status.set("Preparing preview…")
        token = self.preview_token = uuid4().hex
        ffmpeg, ffprobe = self.tool("ffmpeg"), self.tool("ffprobe")

        def prepare_preview():
            import tempfile
            from core import probe_video_size
            preview = None
            try:
                with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as handle:
                    preview = Path(handle.name)
                extract_audio(ffmpeg, Path(path), preview)
                duration, peaks = waveform(preview)
                try:
                    width, height = probe_video_size(ffprobe, Path(path))
                    video = bool(width and height)
                except (OSError, RuntimeError, ValueError):
                    video = False
                if self.closed:
                    preview.unlink(missing_ok=True)
                    return
                self.events.put(dict(kind="source_preview", token=token, path=preview,
                                     duration=duration, peaks=peaks, video=video))
            except (OSError, RuntimeError, ValueError) as exc:
                if preview:
                    preview.unlink(missing_ok=True)
                self.events.put(dict(kind="source_preview", token=token, error=str(exc)))

        threading.Thread(target=prepare_preview, daemon=True).start()

    def _browse_output(self):
        path = filedialog.askdirectory(initialdir=self.output_folder.get() or str(self.jobs_dir.parent))
        if path:
            self.output_folder.set(path)
            self.cfg.setdefault("song_translator", {})["output_folder"] = path
            self.save()

    def _log(self, text):
        self.log_lines.append(f"[{time.strftime('%H:%M:%S')}] {text}")
        self.log_lines = self.log_lines[-2000:]
        if self.log_view is not None and self.log_view.winfo_exists():
            self.log_view.configure(state="normal")
            self.log_view.insert("end", self.log_lines[-1] + "\n")
            if int(self.log_view.index("end-1c").split(".")[0]) > 2001:
                self.log_view.delete("1.0", "2.0")
            self.log_view.see("end")
            self.log_view.configure(state="disabled")

    def _set_running(self, running):
        for widget, state in self.settings:
            widget.configure(state="disabled" if running else state)
        self.start_btn.configure(state="disabled" if running else "normal")
        self.stop_btn.configure(state="normal" if running else "disabled")
        for w in (self.export_txt, self.export_srt, self.export_video):
            w.configure(state="disabled" if running or not self.rows else "normal")
        self.edit_btn.configure(state="disabled" if running or self.selected_id is None else "normal")
        self.refresh_models.configure(state="disabled" if running or self.engine.get() == "Gemini" else "normal")
        self.status_label.configure(foreground=SUCCESS if self.run_state == "ready" else DANGER if self.run_state == "error" else MUTED)
        self._draw_stages()

    def _start(self):
        if self.busy:
            return
        if not self.can_start():
            messagebox.showwarning("Song Translator", "Wait for the current Recap/Splitter job to finish.")
            return
        source = Path(self.source.get().strip())
        if not source.is_file():
            messagebox.showerror("Song Translator", "Choose a valid local file.")
            return
        model = self._selected_model().get().strip()
        if not model:
            messagebox.showerror("Song Translator", "Enter the model name first.")
            return
        self._stop_audio()
        if self.editor is not None and self.editor.winfo_exists():
            self.editor.destroy()
        self.run_state = "running"
        self.mood.set("Not analyzed")
        self.theme.set("Not analyzed")
        self.log_lines.clear()
        self.log_view.configure(state="normal")
        self.log_view.delete("1.0", "end")
        self.log_view.configure(state="disabled")
        self.review_only.set(False)
        self.folder = self.jobs_dir / "songs" / uuid4().hex
        self.folder.mkdir(parents=True)
        config = {"source": str(source.resolve()), "folder": str(self.folder), "ffmpeg": self.tool("ffmpeg"),
                  "language": LANGUAGES.get(self.language.get(), "auto"), "whisper": self.whisper.get(),
                  "device": self.device.get(), "engine": self.engine.get(), "model": model,
                  "env_path": self.env_path(), "custom_url": self.custom_url.get(), "gemini_model": self.gemini_model.get().strip(), "mode": self.mode.get(), "separate": self.separate.get(),
                  "ollama_prompt": self.ollama_prompt, "gemini_prompt": self.gemini_prompt, "temperature": self.temperature,
                  "keep_names": self.keep_names, "romanize": self.romanize}
        self.cfg["song_translator"].update({"ollama_prompt": self.ollama_prompt, "gemini_prompt": self.gemini_prompt, "temperature": self.temperature,
            "keep_names": self.keep_names, "romanize": self.romanize, **{k: getattr(self, k).get() for k in
            ("language", "whisper", "device", "engine", "ollama_model", "gemini_model", "mode", "separate", "output_folder")}})
        self.save()
        config_file = self.folder / "settings.json"
        write_json(config_file, config)
        self.rows, self.context, self.peaks = [], "", []
        self.audio, self.duration, self.selected_id = None, 0., None
        self.play_offset = 0.
        self._refresh()
        self.play_button.configure(state="disabled")
        self._draw_wave()
        self.percent.set(0)
        self.stopping = False
        self._set_running(True)
        self.status.set("Starting worker…")
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        if config["engine"] == "Custom AI" and self.custom_api_key is not None:
            env["RECAP_CUSTOM_SESSION_KEY"] = self.custom_api_key
        options = {"creationflags": subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
        try:
            self.proc = subprocess.Popen([sys.executable, "-u", str(Path(__file__).with_name("song_translator_worker.py")),
                                         str(config_file)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                         text=True, encoding="utf-8", errors="replace", env=env, **options)
        except OSError as exc:
            self.run_state = "error"
            self._set_running(False)
            self.status.set("Could not start")
            messagebox.showerror("Song Translator", str(exc))
            return
        proc = self.proc
        def reader():
            for line in proc.stdout:
                line = line.rstrip()
                if line.startswith(EVENT):
                    try:
                        self.events.put(json.loads(line[len(EVENT):]))
                    except ValueError:
                        self.events.put({"kind": "log", "text": line})
                else:
                    self.events.put({"kind": "log", "text": line})
            self.events.put({"kind": "done", "code": proc.wait()})
        self.thread = threading.Thread(target=reader, daemon=True)
        self.thread.start()

    def _stop(self):
        self.stopping = True
        self.status.set("Stopping…")
        proc = self.proc
        if proc is None or proc.poll() is not None:
            return
        try:
            if os.name == "nt":
                result = subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], timeout=8,
                                        capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
                if result.returncode and proc.poll() is None:
                    proc.kill()
            else:
                os.killpg(proc.pid, signal.SIGKILL)
        except (OSError, subprocess.TimeoutExpired):
            proc.kill()

    def _pump(self):
        if self.closed:
            return
        while True:
            try:
                event = self.events.get_nowait()
            except queue.Empty:
                break
            kind = event["kind"]
            if kind == "progress":
                self.percent.set(event["percent"])
                self.status.set(event["text"])
            elif kind == "video_export":
                self.export_video.configure(state="disabled" if self.busy else "normal")
                self.status.set(event["text"])
                self._log(event["text"])
            elif kind in ("status", "log", "error"):
                self._log(event["text"])
                if kind != "log":
                    self.status.set(event["text"])
            elif kind == "custom_models":
                if event["url"] == self.custom_url.get():
                    self.custom_models = tuple(event["names"])
                    if self.engine.get() == "Custom AI":
                        self.model_entry.configure(values=self.custom_models)
                        if not self.custom_model.get() and self.custom_models:
                            self.custom_model.set(self.custom_models[0])
                    self._log(f"Custom AI: {len(self.custom_models)} models found.")
            elif kind == "models":
                self.installed_models = tuple(event["names"])
                if self.engine.get() == "Ollama" and not self.busy:
                    self.model_entry.configure(values=event["names"])
                    self.status.set(f"{len(event['names'])} installed local Ollama models")
            elif kind == "source_preview":
                if event["token"] != self.preview_token or self.busy:
                    if "path" in event:
                        event["path"].unlink(missing_ok=True)
                    continue
                if "error" in event:
                    self.status.set("Preview unavailable")
                    self._log(event["error"])
                    continue
                self.audio = self.preview_audio = event["path"]
                self.duration, self.peaks = event["duration"], event["peaks"]
                self.play_button.configure(state="normal")
                self._draw_wave()
                self.status.set("Preview ready · Start Translation when ready")
                if event["video"]:
                    self._video_review()
            elif kind == "audio":
                self.audio, self.duration, self.peaks = Path(event["path"]), event["duration"], event["peaks"]
                self.play_button.configure(state="normal")
                self._select()
                self._draw_wave()
            elif kind == "result":
                try:
                    data = json.loads(Path(event["path"]).read_text(encoding="utf-8"))
                    self.rows, self.context = data["rows"], data["context"]
                    self.mood.set(data.get("mood") or "Not analyzed")
                    self.theme.set(data.get("theme") or "Not analyzed")
                    self._refresh()
                except (OSError, ValueError, KeyError) as exc:
                    self._log(exc)
            elif kind == "done":
                self.proc = None
                self.thread = None
                self.run_state = "stopped" if self.stopping else "error" if event["code"] else "ready"
                self._set_running(False)
                if self.stopping:
                    self.status.set("Stopped — partial results kept if available")
                elif event["code"]:
                    self.status.set("Failed — see run log; partial results kept if available")
                else:
                    self.status.set("Ready for manual review")
        if self.play_started is not None:
            if self._position() >= self.play_end:
                self._stop_audio()
            self._draw_wave()
        self._pump_job = self.after(100, self._pump)

    def _refresh(self):
        self.context_view.configure(state="normal")
        self.context_view.delete("1.0", "end")
        self.context_view.insert("1.0", self.context)
        self.context_view.configure(state="disabled")
        self._refresh_table()

    def _refresh_table(self):
        self.table.configure(state="normal")
        self.table.delete("1.0", "end")
        if self.visible_lyrics:
            self.table.tag_delete(*(f"cue_{cue_id}" for cue_id in self.visible_lyrics))
        self.visible_lyrics.clear()
        self.active_lyric = None
        for i, row in enumerate(self.rows):
            if self.review_only.get() and not row["flags"] and row["translation"].strip():
                continue
            cue_id = row["id"]
            self.visible_lyrics[cue_id] = row
            tag = f"cue_{cue_id}"
            start, end = (self._short_clock(row[key]) for key in ("start", "end"))
            self.table.insert("end", f"{i + 1}   {start} – {end}\n", (tag, "caption_time"))
            if row["original"]:
                self.table.insert("end", row["original"] + "\n", (tag,))
            self.table.insert("end", (row["translation"] or "…") + "\n", (tag, "myanmar"))
        self.table.configure(state="disabled")
        self.review.configure(text=f"{len(self.rows)} lines • {sum(bool(r['flags']) or not r['translation'].strip() for r in self.rows)} uncertain")
        if self.selected_id not in self.visible_lyrics:
            self.selected_id = None
        self._select()
        self._follow_lyrics(self._position())

    def _select(self, _=None):
        row = self.visible_lyrics.get(self.selected_id)
        self.table.tag_remove("picked", "1.0", "end")
        if row:
            self.table.tag_add("picked", *self.table.tag_ranges(f"cue_{self.selected_id}"))
        self.edit_btn.configure(state="normal" if row is not None and not self.busy else "disabled")
        self.play_line_button.configure(state="normal" if row is not None and self.audio else "disabled")
        self.line_hint.configure(text=(" • ".join(row["flags"]) or "Double-click to edit this line") if row
                                 else "Double-click a lyric to edit")

    def _pick_lyric(self, event):
        self.table.focus_set()
        tags = self.table.tag_names(f"@{event.x},{event.y}")
        self.selected_id = next((int(tag[4:]) for tag in tags if tag.startswith("cue_")), None)
        self._select()

    def _follow_lyrics(self, position):
        active = next((key for key, row in self.visible_lyrics.items()
                       if row["start"] <= position < row["end"]), None)
        if active == self.active_lyric:
            return
        self.active_lyric = active
        self.table.tag_remove("playing", "1.0", "end")
        if active is not None:
            ranges = self.table.tag_ranges(f"cue_{active}")
            self.table.tag_add("playing", *ranges)
            self.table.tag_raise("playing")
            self.table.see(f"{ranges[-1]} - 1c")

    def _edit_at_pointer(self, event):
        self._pick_lyric(event)
        self._edit_selected()

    def _edit_selected(self):
        if self.busy or self.selected_id is None:
            return
        if self.editor is not None and self.editor.winfo_exists():
            self.editor.lift()
            return
        row = next((r for r in self.rows if r["id"] == self.selected_id), None)
        if row is None:
            return
        window = self.editor = tk.Toplevel(self)
        window.title("Edit lyric line")
        window.configure(bg=PANEL)
        window.transient(self.winfo_toplevel())
        window.geometry("720x510")
        window.minsize(480, 390)
        window.columnconfigure(0, weight=1)
        window.rowconfigure(2, weight=1)
        window.rowconfigure(4, weight=1)
        timing = ttk.Frame(window, padding=12)
        timing.grid(row=0, column=0, sticky="ew")
        ttk.Label(timing, text=f"Line {row['id']}", style="Song.Title.TLabel").pack(side="left", padx=(0, 12))
        start = tk.StringVar(value=srt_time(row["start"]))
        end = tk.StringVar(value=srt_time(row["end"]))
        for title, var in (("Start", start), ("End", end)):
            ttk.Label(timing, text=title).pack(side="left", padx=(6, 4))
            ttk.Entry(timing, textvariable=var, width=14).pack(side="left")
        ttk.Label(window, text="Original lyrics", style="Song.TLabel").grid(row=1, column=0, sticky="w", padx=14)
        original = tk.Text(window, bg=FIELD, fg=FG, insertbackground=FG, wrap="word",
                           font=("Myanmar Text", 11), height=4, relief="flat", padx=8, pady=6)
        original.grid(row=2, column=0, sticky="nsew", padx=14, pady=(4, 10))
        original.insert("1.0", row["original"])
        ttk.Label(window, text="Myanmar translation", style="Song.TLabel").grid(row=3, column=0, sticky="w", padx=14)
        translation = tk.Text(window, bg=FIELD, fg=FG, insertbackground=FG, wrap="word",
                              font=("Myanmar Text", 11), height=4, relief="flat", padx=8, pady=6)
        translation.grid(row=4, column=0, sticky="nsew", padx=14, pady=(4, 10))
        translation.insert("1.0", row["translation"])
        roman_text = None
        if self.romanize or row.get("romanization"):
            roman_frame = ttk.Frame(window, padding=(14, 0, 14, 8))
            roman_frame.grid(row=5, column=0, sticky="ew")
            roman_frame.columnconfigure(0, weight=1)
            ttk.Label(roman_frame, text="Romanized pronunciation").grid(row=0, column=0, sticky="w")
            roman_text = ttk.Entry(roman_frame)
            roman_text.grid(row=1, column=0, sticky="ew")
            roman_text.insert(0, row.get("romanization", ""))
        actions = tk.Frame(window, bg=PANEL)
        actions.grid(row=6, column=0, sticky="ew", padx=14, pady=(0, 12))
        def save_edit():
            if self.busy or row not in self.rows:
                window.destroy()
                return
            a, b = original.get("1.0", "end-1c").strip(), translation.get("1.0", "end-1c").strip()
            if not a or not b:
                messagebox.showwarning("Review", "Both fields must contain text.", parent=window)
                return
            try:
                begin, finish = parse_time(start.get()), parse_time(end.get())
                if finish <= begin or self.duration and finish > self.duration:
                    raise ValueError("End must be after start and within the audio duration.")
            except ValueError as exc:
                messagebox.showerror("Timing", str(exc), parent=window)
                return
            previous = row.copy()
            if (begin, finish) != (row["start"], row["end"]):
                row["manual_timing"] = True
            row.update(original=a, translation=b, start=begin, end=finish, flags=[])
            if roman_text is not None:
                row["romanization"] = roman_text.get().strip()
            try:
                write_json(self.folder / "reviewed.json", {"context": self.context, "mood": self.mood.get(),
                                                         "theme": self.theme.get(), "rows": self.rows})
            except OSError as exc:
                row.update(previous)
                messagebox.showerror("Review", str(exc), parent=window)
                return
            window.destroy()
            self._refresh_table()
        def retranslate():
            source = original.get("1.0", "end-1c").strip()
            if not source:
                return
            if not messagebox.askyesno("Retranslate", f"Send this line to {self.engine.get()} for translation?", parent=window):
                return
            config = {"engine": self.engine.get(),
                      "model": self._selected_model().get(),
                      "env_path": self.env_path(), "custom_url": self.custom_url.get(), "temperature": self.temperature,
                      "custom_api_key": self.custom_api_key,
                      "ollama_prompt": self.ollama_prompt, "gemini_prompt": self.gemini_prompt, "keep_names": self.keep_names, "romanize": self.romanize}
            mode = self.mode.get()
            result = queue.Queue()
            retry_button.configure(state="disabled")
            def work():
                try:
                    from song_translator_worker import MODE_INSTRUCTIONS
                    prompt = ("Translate each user-supplied lyric segment to Myanmar (Burmese). "
                              + MODE_INSTRUCTIONS[mode] + ' Return JSON {"lines":[{"id":1,"translation":"..."}]}. '
                              + "Context: " + self.context[:850] + "\nSource: " + source)
                    reply = Translator(config).ask(prompt)
                    result.put((True, str(reply["lines"][0]["translation"])))
                except Exception as exc:
                    result.put((False, str(exc)))
            def receive():
                if not window.winfo_exists():
                    return
                try:
                    ok, value = result.get_nowait()
                except queue.Empty:
                    window.after(150, receive)
                    return
                retry_button.configure(state="normal")
                if not ok:
                    messagebox.showerror("Retranslate", value, parent=window)
                elif original.get("1.0", "end-1c").strip() == source:
                    translation.delete("1.0", "end")
                    translation.insert("1.0", value)
            threading.Thread(target=work, daemon=True).start()
            window.after(150, receive)
        retry_button = ttk.Button(actions, text="Retranslate line", style="Song.TButton", command=retranslate)
        retry_button.pack(side="left")
        ttk.Button(actions, text="Cancel", style="Song.TButton", command=window.destroy).pack(side="right")
        ttk.Button(actions, text="Apply line edit / mark reviewed", style="Song.Start.TButton",
                   command=save_edit).pack(side="right", padx=(0, 8))
        original.focus_set()
        window.grab_set()

    @staticmethod
    def _short_clock(seconds):
        seconds = max(0, int(seconds))
        minutes, sec = divmod(seconds, 60)
        hours, minutes = divmod(minutes, 60)
        return f"{hours}:{minutes:02d}:{sec:02d}" if hours else f"{minutes:02d}:{sec:02d}"

    def _draw_stages(self):
        if not hasattr(self, "stages"):
            return
        canvas = self.stages
        w, h = max(1, canvas.winfo_width()), max(1, canvas.winfo_height())
        canvas.delete("all")
        p = self.percent.get()
        active = 0 if p < 20 else 1 if p < 52 else 2 if p < 60 else 3 if p < 100 else 4
        labels = ("Separate vocals" if self.separate.get() else "Prepare audio", "Transcribe", "Analyze", "Translate", "Review")
        step = w / len(labels)
        for i, title in enumerate(labels):
            x = i * step + 13
            done = self.run_state != "idle" and i < active
            current = self.run_state in ("running", "ready") and i == active
            color = ACCENT if done or current else BORDER
            canvas.create_oval(x-10, 4, x+10, 24, outline=color, width=2, fill=ACCENT if done else PANEL)
            if done:
                canvas.create_text(x, 14, text="✓", fill=ON_ACCENT, font=("Segoe UI Semibold", 10))
            canvas.create_text(x+17, 14, text=title, anchor="w", fill=FG if done or current else MUTED,
                               font=("Segoe UI", 9 if w < 900 else 10))
            if i < len(labels)-1 and step > 125:
                canvas.create_text((i+1)*step-9, 14, text="→", fill=MUTED, anchor="e")
        canvas.create_line(2, h-4, w-2, h-4, fill=BORDER, width=3)
        if p > 0:
            canvas.create_line(2, h-4, max(2, (w-4)*min(p, 100)/100), h-4, fill=ACCENT, width=3)

    def _toggle_play(self):
        if self.play_started is not None:
            self._stop_audio()
            self._draw_wave()
        else:
            self._play()

    def _copy_log(self):
        self.clipboard_clear()
        self.clipboard_append("\n".join(self.log_lines))

    def _save_log(self):
        path = filedialog.asksaveasfilename(parent=self, defaultextension=".txt",
                                            filetypes=[("Text", "*.txt")], initialfile="song_run_log.txt")
        if path:
            try:
                Path(path).write_text("\n".join(self.log_lines) + "\n", encoding="utf-8")
            except OSError as exc:
                messagebox.showerror("Save log", str(exc), parent=self)

    def _import_srt(self):
        if self.busy:
            return
        if not self.duration:
            messagebox.showinfo("Import SRT", "Select the matching media and wait for preview first.", parent=self)
            return
        path = filedialog.askopenfilename(parent=self, filetypes=[("Subtitle", "*.srt")])
        if not path:
            return
        try:
            rows = import_myanmar_srt(Path(path).read_text(encoding="utf-8-sig"))
            readable_subtitles(rows, self.duration)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Import SRT", str(exc), parent=self)
            return
        if self.rows and not messagebox.askyesno("Import SRT", "Replace the current subtitle table?", parent=self):
            return
        self.folder = self.jobs_dir / "songs" / uuid4().hex
        self.folder.mkdir(parents=True, exist_ok=True)
        self.selected_id = None
        self.review_only.set(False)
        self.rows = rows
        self._refresh_table()
        self._set_running(False)
        self.status.set(f"Imported {len(rows)} Myanmar subtitles")

    def _export(self, fmt):
        if not self.rows or self.busy:
            return
        export_rows = self.rows
        if fmt in ("srt", "mp4"):
            try:
                checked = readable_subtitles(self.rows, self.duration)
            except ValueError as exc:
                messagebox.showerror("Subtitle timing", str(exc), parent=self)
                return
            changed = sum((old["start"], old["end"]) != (new["start"], new["end"])
                          for old, new in zip(self.rows, checked))
            export_rows = checked
            self._log(f"Subtitle readability: {len(self.rows)} → {len(checked)} cues; {changed} timing differences.")
        if any(not r["translation"].strip() or r["flags"] for r in self.rows):
            if not messagebox.askyesno("Review", "Some lines are untranslated or flagged. Export anyway?"):
                return
        output = Path(self.output_folder.get().strip() or self.jobs_dir.parent / "output").expanduser()
        try:
            output.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            messagebox.showerror("Export failed", str(exc))
            return
        path = filedialog.asksaveasfilename(initialdir=str(output), defaultextension="." + fmt,
                                            initialfile=Path(self.source.get()).stem + "_my." + fmt,
                                            filetypes=[(fmt.upper(), "*." + fmt)])
        if path and fmt == "mp4":
            self._export_mp4(Path(path), export_rows)
            return
        if path:
            try:
                writer = export_srt if fmt == "srt" else export_text
                target = Path(path)
                original = target.with_name(target.stem + "_original" + target.suffix)
                if original.exists() and not messagebox.askyesno("Export", f"Replace {original.name}?"):
                    return
                target.write_text(writer(export_rows), encoding="utf-8")
                original.write_text(writer(export_rows, "original"), encoding="utf-8")
                self.output_folder.set(str(target.parent))
                self.cfg.setdefault("song_translator", {})["output_folder"] = str(target.parent)
                self.save()
                self.status.set("Exported Myanmar and original text")
            except OSError as exc:
                messagebox.showerror("Export failed", str(exc))

    def _video_review(self):
        from song_video_review import open_review
        source = Path(self.source.get())
        if not source.is_file():
            messagebox.showinfo("Video review", "Choose a video first.", parent=self)
            return
        open_review(self, source)

    def _export_mp4(self, path, export_rows=None):
        rows = [dict(row) for row in (self.rows if export_rows is None else export_rows) if row["translation"].strip()]
        if not rows:
            messagebox.showerror("Export MP4", "There are no Myanmar subtitles to export.")
            return
        ffmpeg, source = self.tool("ffmpeg"), self.source.get()
        layout = getattr(self, "video_review_layout", {}).get(str(Path(source).resolve()))
        self.export_video.configure(state="disabled")
        self.status.set("Exporting subtitled MP4…")

        def run():
            try:
                if layout:
                    from song_video_review import export_reviewed_video
                    export_reviewed_video(ffmpeg, self.tool("ffprobe"), source, path, rows, layout)
                else:
                    export_subtitled_mp4(ffmpeg, source, path, rows)
                message = f"Exported {path.name}"
            except (OSError, ValueError, RuntimeError) as exc:
                message = f"MP4 export failed: {exc}"
            self.events.put({"kind": "video_export", "text": message})

        threading.Thread(target=run, daemon=True).start()

    def _position(self):
        return min(self.play_end, self.play_offset + time.monotonic() - self.play_started) if self.play_started is not None else self.play_offset

    def _draw_wave(self):
        w, h = max(1, self.canvas.winfo_width()), max(1, self.canvas.winfo_height())
        self.canvas.delete("all")
        pos = self._position()
        self._follow_lyrics(pos)
        ratio = min(1., max(0., pos/max(1e-6, self.duration)))
        if self.peaks:
            for i, peak in enumerate(self.peaks):
                x = (i+.5)*w/max(1, len(self.peaks))
                a = max(1, peak*h*.43)
                self.canvas.create_line(x, h/2-a, x, h/2+a, fill=ACCENT if x <= ratio*w else "#8fa4d5", width=2)
        else:
            self.canvas.create_text(w/2, h/2, text="Waveform appears after audio is prepared", fill=MUTED,
                                    font=("Segoe UI", 9))
        sw, sh = max(1, self.seekbar.winfo_width()), max(1, self.seekbar.winfo_height())
        self.seekbar.delete("all")
        self.seekbar.create_line(6, sh/2, sw-6, sh/2, fill=BORDER, width=5, capstyle="round")
        thumb = 6 + max(0, sw-12)*ratio
        if self.duration:
            self.seekbar.create_line(6, sh/2, thumb, sh/2, fill=ACCENT, width=5, capstyle="round")
            self.seekbar.create_oval(thumb-5, sh/2-5, thumb+5, sh/2+5, fill=ACCENT, outline="")
        self.clock.configure(text=f"{self._short_clock(pos)} / {self._short_clock(self.duration)}")
        self.play_button.configure(image=self.pause_icon if self.play_started is not None else self.play_icon)

    def _seek(self, event):
        if self.duration:
            resume = self.play_started is not None
            self._stop_audio()
            width = max(1, event.widget.winfo_width())
            ratio = (event.x-6)/max(1, width-12) if event.widget is self.seekbar else event.x/width
            self.play_offset = max(0, min(self.duration, self.duration*ratio))
            if resume and self.play_offset < self.duration:
                self._play()
            self._draw_wave()

    def _play(self):
        if self.audio:
            self._play_range(self.play_offset if self.play_offset < self.duration else 0, self.duration)

    def _play_line(self):
        if self.audio and self.selected_id:
            row = next(r for r in self.rows if r["id"] == self.selected_id)
            self._play_range(row["start"], row["end"])

    def _play_range(self, start, end):
        try:
            import winsound
            self._stop_audio()
            clip = (self.audio.with_suffix(".playback.wav") if self.audio == self.preview_audio
                    else self.folder / "playback.wav")
            with wave.open(str(self.audio), "rb") as src:
                rate = src.getframerate()
                src.setpos(min(src.getnframes(), int(start*rate)))
                with wave.open(str(clip), "wb") as dst:
                    dst.setparams(src.getparams())
                    remaining = max(0, int((end-start)*rate))
                    while remaining:
                        data = src.readframes(min(remaining, 65536))
                        if not data:
                            break
                        dst.writeframesraw(data)
                        remaining -= len(data)//(src.getsampwidth()*src.getnchannels())
            winsound.PlaySound(str(clip), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
            self.play_offset, self.play_end, self.play_started = start, end, time.monotonic()
            self._draw_wave()
        except (ImportError, OSError, RuntimeError, wave.Error) as exc:
            messagebox.showerror("Playback", str(exc))

    def _stop_audio(self):
        if self.play_started is not None:
            self.play_offset = self._position()
            self.play_started = None
            try:
                import winsound
                winsound.PlaySound(None, 0)
            except (ImportError, RuntimeError):
                pass

    def destroy(self):
        self.shutdown()
        super().destroy()

    def shutdown(self):
        if self.closed:
            return
        self.closed = True
        for job in (getattr(self, "_pump_job", None), self._log_restore_job):
            if job is not None:
                self.after_cancel(job)
        self._pump_job = self._log_restore_job = None
        self._stop_audio()
        if self.preview_audio:
            self.preview_audio.unlink(missing_ok=True)
            self.preview_audio.with_suffix(".playback.wav").unlink(missing_ok=True)
        self._stop()

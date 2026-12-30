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
from tkinter import filedialog, messagebox, ttk
from uuid import uuid4

from song_translator_worker import EVENT, MODES, export_srt, export_text, srt_time, write_json

BG, PANEL, FIELD, FG, MUTED, ACCENT = "#0d0f14", "#151922", "#0a0c10", "#e7eaf0", "#9da7b6", "#5b8cff"
LANGUAGES = {"Auto-detect": "auto", "English": "en", "Chinese": "zh", "Japanese": "ja",
             "Korean": "ko", "Thai": "th", "Hindi": "hi", "Spanish": "es", "French": "fr",
             "Vietnamese": "vi", "Myanmar": "my", "Indonesian": "id", "Russian": "ru"}


class SongTranslatorTab(ttk.Frame):
    def __init__(self, master, *, cfg, save, tool, jobs_dir, env_path, can_start):
        super().__init__(master, padding=12)
        self.cfg, self.save, self.tool, self.jobs_dir = cfg, save, tool, jobs_dir
        self.env_path, self.can_start = env_path, can_start
        saved = cfg.get("song_translator") or {}
        self.source = tk.StringVar()
        self.language = tk.StringVar(value=saved.get("language", "Auto-detect"))
        self.whisper = tk.StringVar(value=saved.get("whisper", "medium"))
        self.device = tk.StringVar(value=saved.get("device", "Auto GPU / CPU"))
        self.engine = tk.StringVar(value=saved.get("engine", "Ollama"))
        self.ollama_model = tk.StringVar(value=saved.get("ollama_model", "qwen3-local:8b"))
        self.gemini_model = tk.StringVar(value=saved.get("gemini_model", cfg.get("gemini_text_model", "gemini-4-hydrogen")))
        self.mode = tk.StringVar(value=saved.get("mode", "Natural + Poetic"))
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
        self._build()
        self.after(100, self._pump)

    @property
    def busy(self):
        return self.proc is not None

    def _build(self):
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)
        left_wrap = ttk.Frame(self)
        left_wrap.grid(row=0, column=0, sticky="nsw", padx=(0, 8))
        settings_canvas = tk.Canvas(left_wrap, bg=BG, width=274, highlightthickness=0)
        settings_canvas.pack(side="left", fill="both", expand=True)
        settings_scroll = ttk.Scrollbar(left_wrap, orient="vertical", command=settings_canvas.yview)
        settings_scroll.pack(side="right", fill="y")
        settings_canvas.configure(yscrollcommand=settings_scroll.set)
        left = ttk.Frame(settings_canvas, padding=8)
        window = settings_canvas.create_window((0, 0), window=left, anchor="nw")
        left.bind("<Configure>", lambda _: settings_canvas.configure(scrollregion=settings_canvas.bbox("all")))
        settings_canvas.bind("<Configure>", lambda e: settings_canvas.itemconfigure(window, width=e.width))
        center = ttk.Frame(self)
        center.grid(row=0, column=1, sticky="nsew")
        center.columnconfigure(0, weight=1)
        center.rowconfigure(2, weight=1)
        right = ttk.Frame(self, padding=8)
        right.grid(row=0, column=2, sticky="nsew", padx=(8, 0))
        right.rowconfigure(1, weight=1)
        right.rowconfigure(3, weight=1)

        self.settings = []
        def label(text):
            ttk.Label(left, text=text).pack(anchor="w", pady=(10, 2))
        def combo(text, var, choices):
            label(text)
            widget = ttk.Combobox(left, textvariable=var, values=choices, state="readonly", width=25)
            widget.pack(fill="x")
            self.settings.append((widget, "readonly"))
            return widget
        ttk.Label(left, text="Song Translator", font=("Segoe UI Semibold", 15)).pack(anchor="w")
        label("Input audio / video")
        entry = ttk.Entry(left, textvariable=self.source, width=29)
        entry.pack(fill="x")
        self.settings.append((entry, "normal"))
        browse = ttk.Button(left, text="Browse…", command=self._browse)
        browse.pack(fill="x", pady=4)
        self.settings.append((browse, "normal"))
        combo("Source language", self.language, list(LANGUAGES))
        label("Target language: Myanmar")
        check = ttk.Checkbutton(left, text="Separate vocals (optional CPU)", variable=self.separate)
        check.pack(anchor="w", pady=6)
        self.settings.append((check, "normal"))
        combo("Faster Whisper model", self.whisper, ("small", "medium", "large-v3", "turbo"))
        combo("Processing device", self.device, ("Auto GPU / CPU", "CPU"))
        engine = combo("Translation engine", self.engine, ("Ollama", "Gemini"))
        engine.bind("<<ComboboxSelected>>", lambda _: self._engine_changed())
        label("Model name (Ollama: exact ollama list name)")
        self.model_entry = ttk.Combobox(left, textvariable=self.ollama_model, width=29)
        self.model_entry.pack(fill="x")
        self.settings.append((self.model_entry, "normal"))
        self.refresh_models = ttk.Button(left, text="Refresh installed Ollama models", command=self._refresh_models)
        self.refresh_models.pack(fill="x", pady=3)
        self.settings.append((self.refresh_models, "normal"))
        self._engine_changed()
        combo("Translation mode", self.mode, MODES)
        buttons = ttk.Frame(left)
        buttons.pack(fill="x", pady=14)
        self.start_btn = ttk.Button(buttons, text="Start translation", style="Accent.TButton", command=self._start)
        self.start_btn.pack(side="left", fill="x", expand=True)
        self.stop_btn = ttk.Button(buttons, text="Stop", command=self._stop, state="disabled")
        self.stop_btn.pack(side="left", padx=(5, 0))
        ttk.Label(left, text="Local files only. Whisper estimates lyrics;\nreview before exporting.", wraplength=250).pack(anchor="w")

        self.canvas = tk.Canvas(center, height=112, bg=FIELD, highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky="ew")
        self.canvas.bind("<Configure>", lambda _: self._draw_wave())
        self.canvas.bind("<Button-1>", self._seek)
        player = ttk.Frame(center)
        player.grid(row=1, column=0, sticky="ew", pady=5)
        ttk.Button(player, text="Play / resume", command=self._play).pack(side="left")
        ttk.Button(player, text="Stop audio", command=self._stop_audio).pack(side="left", padx=5)
        ttk.Button(player, text="Play selected line", command=self._play_line).pack(side="left")
        self.clock = ttk.Label(player, text="00:00 / 00:00")
        self.clock.pack(side="right")
        table_box = ttk.Frame(center)
        table_box.grid(row=2, column=0, sticky="nsew")
        table_box.rowconfigure(0, weight=1)
        table_box.columnconfigure(0, weight=1)
        style = ttk.Style(self)
        style.configure("Song.Treeview", background=PANEL, fieldbackground=PANEL, foreground=FG,
                        rowheight=36, font=("Myanmar Text", 10))
        style.configure("Song.Treeview.Heading", background=FIELD, foreground=FG)
        self.table = ttk.Treeview(table_box, columns=("time", "original", "translation", "flags"),
                                  show="headings", selectmode="browse", style="Song.Treeview")
        self.table.tag_configure("flag", foreground="#ffb86b")
        for key, text, width in (("time", "Time", 150), ("original", "Original lyrics", 250),
                                 ("translation", "Myanmar translation", 300), ("flags", "Review", 140)):
            self.table.heading(key, text=text)
            self.table.column(key, width=width, minwidth=70, stretch=key in ("original", "translation"))
        self.table.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(table_box, orient="vertical", command=self.table.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.table.configure(yscrollcommand=scroll.set)
        self.table.bind("<<TreeviewSelect>>", self._select)
        ttk.Label(center, text="Edit selected line (timestamps preserved)").grid(row=3, column=0, sticky="w", pady=(7, 2))
        editors = ttk.Frame(center)
        editors.grid(row=4, column=0, sticky="ew")
        editors.columnconfigure(0, weight=1)
        editors.columnconfigure(1, weight=1)
        self.original_edit = tk.Text(editors, height=4, width=25, wrap="word", bg=FIELD, fg=FG,
                                     insertbackground=FG, font=("Myanmar Text", 11))
        self.translation_edit = tk.Text(editors, height=4, width=25, wrap="word", bg=FIELD, fg=FG,
                                        insertbackground=FG, font=("Myanmar Text", 11))
        self.original_edit.grid(row=0, column=0, sticky="ew", padx=(0, 4))
        self.translation_edit.grid(row=0, column=1, sticky="ew")
        self.edit_btn = ttk.Button(center, text="Apply line edit / mark reviewed", command=self._apply, state="disabled")
        self.edit_btn.grid(row=5, column=0, sticky="e", pady=4)

        ttk.Label(right, text="Song context", font=("Segoe UI Semibold", 12)).grid(row=0, column=0, sticky="w")
        self.context_view = tk.Text(right, width=28, height=8, bg=FIELD, fg=FG, wrap="word", font=("Myanmar Text", 10))
        self.context_view.grid(row=1, column=0, sticky="nsew", pady=(5, 12))
        self.context_view.configure(state="disabled")
        ttk.Label(right, text="Review / run log").grid(row=2, column=0, sticky="w")
        self.log_view = tk.Text(right, width=28, height=10, bg=FIELD, fg=MUTED, wrap="word")
        self.log_view.grid(row=3, column=0, sticky="nsew", pady=5)
        self.log_view.configure(state="disabled")
        self.review = ttk.Label(right, text="No transcript")
        self.review.grid(row=4, column=0, sticky="w")

        bottom = ttk.Frame(self)
        bottom.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(10, 0))
        bottom.columnconfigure(0, weight=1)
        ttk.Label(bottom, text="Prepare → Transcribe → Analyze → Translate → Review").grid(row=0, column=0, sticky="w")
        ttk.Label(bottom, textvariable=self.status).grid(row=1, column=0, sticky="w")
        ttk.Progressbar(bottom, variable=self.percent, maximum=100).grid(row=2, column=0, sticky="ew", padx=(0, 8))
        self.export_txt = ttk.Button(bottom, text="Export TXT", command=lambda: self._export("txt"), state="disabled")
        self.export_srt = ttk.Button(bottom, text="Export SRT", command=lambda: self._export("srt"), state="disabled")
        self.export_txt.grid(row=1, column=1, rowspan=2, padx=4)
        self.export_srt.grid(row=1, column=2, rowspan=2, padx=4)

    def _engine_changed(self):
        gemini = self.engine.get() == "Gemini"
        self.model_entry.configure(textvariable=self.gemini_model if gemini else self.ollama_model, values=())
        self.refresh_models.configure(state="disabled" if gemini else "normal")

    def _refresh_models(self):
        def fetch():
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
        if path:
            self.source.set(path)

    def _log(self, text):
        self.log_view.configure(state="normal")
        self.log_view.insert("end", str(text) + "\n")
        self.log_view.see("end")
        self.log_view.configure(state="disabled")

    def _set_running(self, running):
        for widget, state in self.settings:
            widget.configure(state="disabled" if running else state)
        self.start_btn.configure(state="disabled" if running else "normal")
        self.stop_btn.configure(state="normal" if running else "disabled")
        for w in (self.export_txt, self.export_srt):
            w.configure(state="disabled" if running or not self.rows else "normal")
        self.edit_btn.configure(state="disabled" if running or self.selected_id is None else "normal")
        self.refresh_models.configure(state="disabled" if running or self.engine.get() == "Gemini" else "normal")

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
        model = (self.gemini_model if self.engine.get() == "Gemini" else self.ollama_model).get().strip()
        if not model:
            messagebox.showerror("Song Translator", "Enter the model name first.")
            return
        self._stop_audio()
        self.folder = self.jobs_dir / "songs" / uuid4().hex
        self.folder.mkdir(parents=True)
        config = {"source": str(source.resolve()), "folder": str(self.folder), "ffmpeg": self.tool("ffmpeg"),
                  "language": LANGUAGES.get(self.language.get(), "auto"), "whisper": self.whisper.get(),
                  "device": self.device.get(), "engine": self.engine.get(), "model": model,
                  "env_path": self.env_path(), "mode": self.mode.get(), "separate": self.separate.get()}
        self.cfg["song_translator"] = {**{k: getattr(self, k).get() for k in
            ("language", "whisper", "device", "engine", "ollama_model", "gemini_model", "mode", "separate")}}
        self.save()
        config_file = self.folder / "settings.json"
        write_json(config_file, config)
        self.rows, self.context, self.peaks = [], "", []
        self.audio, self.duration, self.selected_id = None, 0., None
        self.play_offset = 0.
        self._refresh()
        self._draw_wave()
        self.percent.set(0)
        self.stopping = False
        self._set_running(True)
        self.status.set("Starting worker…")
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        options = {"creationflags": subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
        try:
            self.proc = subprocess.Popen([sys.executable, "-u", str(Path(__file__).with_name("song_translator_worker.py")),
                                         str(config_file)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                         text=True, encoding="utf-8", errors="replace", env=env, **options)
        except OSError as exc:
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
            elif kind in ("status", "log", "error"):
                self._log(event["text"])
                if kind != "log":
                    self.status.set(event["text"])
            elif kind == "models":
                if self.engine.get() == "Ollama" and not self.busy:
                    self.model_entry.configure(values=event["names"])
                    self.status.set(f"{len(event['names'])} installed local Ollama models")
            elif kind == "audio":
                self.audio, self.duration, self.peaks = Path(event["path"]), event["duration"], event["peaks"]
                self._draw_wave()
            elif kind == "result":
                try:
                    data = json.loads(Path(event["path"]).read_text(encoding="utf-8"))
                    self.rows, self.context = data["rows"], data["context"]
                    self._refresh()
                except (OSError, ValueError, KeyError) as exc:
                    self._log(exc)
            elif kind == "done":
                self.proc = None
                self.thread = None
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
        self.after(100, self._pump)

    def _refresh(self):
        self.table.delete(*self.table.get_children())
        for r in self.rows:
            self.table.insert("", "end", iid=str(r["id"]), values=(
                srt_time(r["start"])[:-4] + " – " + srt_time(r["end"])[:-4], r["original"], r["translation"],
                ", ".join(r["flags"])), tags=("flag",) if r["flags"] else ())
        self.context_view.configure(state="normal")
        self.context_view.delete("1.0", "end")
        self.context_view.insert("1.0", self.context)
        self.context_view.configure(state="disabled")
        self.review.configure(text=f"{len(self.rows)} lines • {sum(bool(r['flags']) for r in self.rows)} flagged")
        self.selected_id = None
        self.edit_btn.configure(state="disabled")
        for editor in (self.original_edit, self.translation_edit):
            editor.delete("1.0", "end")

    def _select(self, _=None):
        selection = self.table.selection()
        if not selection:
            return
        self.selected_id = int(selection[0])
        row = next(r for r in self.rows if r["id"] == self.selected_id)
        for widget, key in ((self.original_edit, "original"), (self.translation_edit, "translation")):
            widget.delete("1.0", "end")
            widget.insert("1.0", row[key])
        self.edit_btn.configure(state="disabled" if self.busy else "normal")

    def _apply(self):
        if self.busy or self.selected_id is None:
            return
        row = next(r for r in self.rows if r["id"] == self.selected_id)
        original = self.original_edit.get("1.0", "end-1c").strip()
        translation = self.translation_edit.get("1.0", "end-1c").strip()
        if not original or not translation:
            messagebox.showwarning("Review", "Both fields must contain text.")
            return
        row.update(original=original, translation=translation, flags=[])
        write_json(self.folder / "reviewed.json", {"context": self.context, "rows": self.rows})
        self._refresh()

    def _export(self, fmt):
        if not self.rows or self.busy:
            return
        if any(not r["translation"].strip() or r["flags"] for r in self.rows):
            if not messagebox.askyesno("Review", "Some lines are untranslated or flagged. Export anyway?"):
                return
        path = filedialog.asksaveasfilename(defaultextension="." + fmt, initialfile=Path(self.source.get()).stem + "_my." + fmt,
                                            filetypes=[(fmt.upper(), "*." + fmt)])
        if path:
            try:
                writer = export_srt if fmt == "srt" else export_text
                target = Path(path)
                original = target.with_name(target.stem + "_original" + target.suffix)
                if original.exists() and not messagebox.askyesno("Export", f"Replace {original.name}?"):
                    return
                target.write_text(writer(self.rows), encoding="utf-8")
                original.write_text(writer(self.rows, "original"), encoding="utf-8")
                self.status.set("Exported Myanmar and original text")
            except OSError as exc:
                messagebox.showerror("Export failed", str(exc))

    def _position(self):
        return min(self.play_end, self.play_offset + time.monotonic() - self.play_started) if self.play_started is not None else self.play_offset

    def _draw_wave(self):
        w, h = max(1, self.canvas.winfo_width()), max(1, self.canvas.winfo_height())
        self.canvas.delete("all")
        for i, peak in enumerate(self.peaks):
            x = (i+.5)*w/max(1, len(self.peaks))
            a = max(1, peak*h*.46)
            self.canvas.create_line(x, h/2-a, x, h/2+a, fill=ACCENT, width=2)
        pos = self._position()
        x = w*pos/max(1e-6, self.duration)
        self.canvas.create_line(x, 0, x, h, fill="#98d9ff", width=2)
        self.clock.configure(text=f"{srt_time(pos)[:-4]} / {srt_time(self.duration)[:-4]}")

    def _seek(self, event):
        if self.duration:
            self._stop_audio()
            self.play_offset = max(0, min(self.duration, self.duration*event.x/max(1, self.canvas.winfo_width())))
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
            clip = self.folder / "playback.wav"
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

    def shutdown(self):
        self.closed = True
        self._stop_audio()
        self._stop()

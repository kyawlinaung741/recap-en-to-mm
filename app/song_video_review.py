"""Song video review and burned subtitle export."""
import io
import subprocess
import tempfile
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from PIL import Image, ImageFilter, ImageTk

from core import apply_production_overlays, ffmpeg_encoders, probe_video_size
from preview_tools import probe_duration
from song_translator_worker import run_media
from subtitle_png import prepare


def open_review(tab, source):
    try:
        ffmpeg, ffprobe = tab.tool("ffmpeg"), tab.tool("ffprobe")
        width, height = probe_video_size(ffprobe, source)
        duration = probe_duration(ffprobe, str(source))
    except (RuntimeError, OSError, ValueError) as exc:
        messagebox.showerror("Video review", str(exc), parent=tab)
        return
    if not width or not height or duration <= 0:
        messagebox.showinfo("Video review", "This file has no video.", parent=tab)
        return

    layouts = getattr(tab, "video_review_layout", {})
    tab.video_review_layout = layouts
    key = str(source.resolve())
    layout = layouts.get(key, {"position": [.5, .90], "blur_boxes": []})
    position = list(layout["position"])
    boxes = [dict(box) for box in layout["blur_boxes"]]
    dialog = tk.Toplevel(tab)
    dialog.title("Song Translator · Video review")
    scale = min(1, 740 / width, 410 / height)
    pw, ph = max(1, round(width * scale)), max(1, round(height * scale))
    canvas = tk.Canvas(dialog, width=pw, height=ph, background="#171a21", highlightthickness=0)
    canvas.pack(padx=10, pady=10)
    time = tk.DoubleVar(value=min(duration, tab._position()))
    mode = tk.StringVar(value="Subtitle")
    controls = ttk.Frame(dialog, padding=8)
    controls.pack(fill="x")
    frame = None
    photo = None
    anchor = None

    def redraw(box=None):
        nonlocal photo
        if frame is None:
            return
        image = frame.copy()
        for region in boxes:
            x, y, w, h = (region[k] for k in ("x", "y", "w", "h"))
            bounds = (round(x*pw), round(y*ph), round((x+w)*pw), round((y+h)*ph))
            image.paste(image.crop(bounds).filter(ImageFilter.GaussianBlur(9)), bounds)
        photo = ImageTk.PhotoImage(image, master=dialog)
        canvas.delete("all")
        canvas.create_image(0, 0, image=photo, anchor="nw")
        cue = next((row["translation"] for row in tab.rows
                    if row["start"] <= time.get() < row["end"] and row["translation"]), "မြန်မာစာတန်း")
        canvas.create_text(position[0]*pw, position[1]*ph, text=cue, fill="white",
                           font=("Myanmar Text", 16), width=round(pw*.85), anchor="s", justify="center")
        if box:
            canvas.create_rectangle(*box, outline="#ffd35c", dash=(4, 3), width=2)

    def show_frame(_=None):
        nonlocal frame
        try:
            data = subprocess.check_output([ffmpeg, "-nostdin", "-v", "error", "-ss",
                str(min(time.get(), max(0, duration-.1))), "-i", str(source), "-frames:v", "1",
                "-vf", f"scale={pw}:{ph}", "-f", "image2pipe", "-vcodec", "png", "-"],
                stderr=subprocess.DEVNULL, timeout=10)
            with Image.open(io.BytesIO(data)) as image:
                frame = image.convert("RGB")
            redraw()
        except (OSError, subprocess.SubprocessError):
            messagebox.showerror("Video review", "Could not read this video frame.", parent=dialog)

    def coordinates(event):
        return max(0, min(pw, event.x)), max(0, min(ph, event.y))

    def start(event):
        nonlocal anchor
        anchor = coordinates(event)

    def drag(event):
        if anchor is not None and mode.get() == "Blur":
            redraw((*anchor, *coordinates(event)))

    def finish(event):
        nonlocal anchor
        if anchor is None:
            return
        x, y = coordinates(event)
        if mode.get() == "Blur":
            left, right = sorted((anchor[0], x))
            top, bottom = sorted((anchor[1], y))
            if right-left >= 5 and bottom-top >= 5:
                boxes.append(dict(x=left/pw, y=top/ph, w=(right-left)/pw, h=(bottom-top)/ph))
        else:
            position[:] = [x/pw, y/ph]
        anchor = None
        redraw()

    def undo():
        if boxes:
            boxes.pop()
            redraw()

    def save():
        layouts[key] = {"position": position, "blur_boxes": boxes}
        dialog.destroy()

    canvas.bind("<ButtonPress-1>", start)
    canvas.bind("<B1-Motion>", drag)
    canvas.bind("<ButtonRelease-1>", finish)
    seek = ttk.Scale(dialog, from_=0, to=duration, variable=time)
    seek.pack(fill="x", padx=10)
    seek.bind("<ButtonRelease-1>", show_frame)
    ttk.Button(controls, text="Show frame", command=show_frame).pack(side="left")
    for name in ("Subtitle", "Blur"):
        ttk.Radiobutton(controls, text=name, variable=mode, value=name).pack(side="left", padx=4)
    ttk.Button(controls, text="Undo blur", command=undo).pack(side="left")
    ttk.Button(controls, text="Apply layout", command=save).pack(side="right")
    dialog.after_idle(show_frame)


def export_reviewed_video(ffmpeg, ffprobe, source, target, rows, layout):
    source, target = Path(source).resolve(), Path(target).resolve()
    if source == target:
        raise ValueError("Choose a different output name from the source file.")
    frame = probe_video_size(ffprobe, source)
    duration = probe_duration(ffprobe, str(source))
    cues = [{"text": r["translation"], "start": r["start"], "end": r["end"]}
            for r in rows if r["start"] < min(r["end"], duration)]
    if not cues:
        raise ValueError("There are no Myanmar subtitle cues inside this video.")
    with tempfile.TemporaryDirectory(prefix="song-video-", dir=target.parent) as folder:
        work = Path(folder)
        track = prepare(cues, {"position": layout["position"]}, frame, work, duration)
        encoders = ffmpeg_encoders(ffmpeg)
        encoder = next((name for name in ("h264_qsv", "h264_nvenc") if name in encoders), "libx264")
        video = apply_production_overlays(ffmpeg, source, work / "picture.mp4",
            {"blur_boxes": layout["blur_boxes"], "_subtitle_png_track": track}, encoder, work, frame_size=frame)
        output = work / "output.mp4"
        run_media([ffmpeg, "-nostdin", "-v", "error", "-i", str(video), "-i", str(source),
                   "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac",
                   "-movflags", "+faststart", str(output)])
        output.replace(target)

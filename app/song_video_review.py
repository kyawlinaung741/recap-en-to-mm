"""Song video review and burned subtitle export."""
import io
import subprocess
import tempfile
import tkinter as tk
from pathlib import Path
from tkinter import colorchooser, messagebox, ttk

from PIL import Image, ImageFilter, ImageTk

from core import apply_production_overlays, ffmpeg_encoders, probe_video_size
from preview_tools import probe_duration
from song_translator_worker import run_media
from subtitle_png import prepare, style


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
    layout = layouts.get(key, tab.cfg["song_translator"].get("video_review_defaults",
                         {"position": [.5, .90], "blur_boxes": []}))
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
    selected = None
    original = None
    resizing = False
    strength = tk.IntVar(value=layout.get("blur_strength", 18))
    subtitle = style(layout.get("subtitle"))
    font_size = tk.IntVar(value=subtitle["size"])

    def bounds(region):
        x, y, w, h = (region[k] for k in ("x", "y", "w", "h"))
        return round(x*pw), round(y*ph), round((x+w)*pw), round((y+h)*ph)

    def redraw(box=None):
        nonlocal photo
        if frame is None:
            return
        image = frame.copy()
        for region in boxes:
            area = bounds(region)
            image.paste(image.crop(area).filter(ImageFilter.GaussianBlur(strength.get()*scale)), area)
        photo = ImageTk.PhotoImage(image, master=dialog)
        canvas.delete("all")
        canvas.create_image(0, 0, image=photo, anchor="nw")
        cue = next((row["translation"] for row in tab.rows
                    if row["start"] <= time.get() < row["end"] and row["translation"]), "မြန်မာစာတန်း")
        canvas.create_text(position[0]*pw, position[1]*ph, text=cue, fill=subtitle["color"],
                           font=("Myanmar Text", -max(1, round(font_size.get()*scale))), width=round(pw*subtitle["width"]), anchor="s", justify="center")
        if mode.get() == "Blur":
            for index, region in enumerate(boxes):
                x1, y1, x2, y2 = bounds(region)
                color = "#ffd35c" if index == selected else "#eeeeee"
                canvas.create_rectangle(x1, y1, x2, y2, outline=color, width=2)
                if index == selected:
                    canvas.create_rectangle(x2-7, y2-7, x2, y2, fill=color, outline=color)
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
        nonlocal anchor, selected, original, resizing
        anchor = coordinates(event)
        original = None
        if mode.get() == "Blur":
            x, y = anchor
            selected = None
            for index in reversed(range(len(boxes))):
                left, top, right, bottom = bounds(boxes[index])
                if left <= x <= right and top <= y <= bottom:
                    selected = index
                    break
            if selected is not None:
                original = bounds(boxes[selected])
                resizing = x >= original[2]-8 and y >= original[3]-8
        redraw()

    def drag(event):
        if anchor is None:
            return
        x, y = coordinates(event)
        if mode.get() == "Subtitle":
            position[:] = [x/pw, y/ph]
        elif original is None:
            redraw((*anchor, x, y))
            return
        else:
            left, top, right, bottom = original
            dx, dy = x-anchor[0], y-anchor[1]
            if resizing:
                right = min(pw, max(left+5, right+dx))
                bottom = min(ph, max(top+5, bottom+dy))
            else:
                dx = max(-left, min(pw-right, dx))
                dy = max(-top, min(ph-bottom, dy))
                left, top, right, bottom = left+dx, top+dy, right+dx, bottom+dy
            boxes[selected] = region(left, top, right, bottom)
        redraw()

    def region(left, top, right, bottom):
        return dict(x=left/pw, y=top/ph, w=(right-left)/pw, h=(bottom-top)/ph)

    def finish(event):
        nonlocal anchor, selected
        if anchor is None:
            return
        drag(event)
        if mode.get() == "Blur" and original is None:
            x, y = coordinates(event)
            left, right = sorted((anchor[0], x))
            top, bottom = sorted((anchor[1], y))
            if right-left >= 5 and bottom-top >= 5:
                boxes.append(region(left, top, right, bottom))
                selected = len(boxes)-1
        anchor = None
        redraw()

    def undo():
        nonlocal selected
        if boxes:
            boxes.pop()
            selected = None
            redraw()

    def save():
        layouts[key] = {"position": position, "blur_boxes": boxes, "blur_strength": strength.get(),
                        "subtitle": {"color": subtitle["color"], "size": font_size.get()}}
        tab.cfg["song_translator"]["video_review_defaults"] = {**layouts[key], "blur_boxes": []}
        tab._save_song_preferences()
        dialog.destroy()

    canvas.bind("<ButtonPress-1>", start)
    canvas.bind("<B1-Motion>", drag)
    canvas.bind("<ButtonRelease-1>", finish)
    seek = ttk.Scale(dialog, from_=0, to=duration, variable=time)
    seek.pack(fill="x", padx=10)
    seek.bind("<ButtonRelease-1>", show_frame)
    ttk.Button(controls, text="Show frame", command=show_frame).pack(side="left")
    for name in ("Subtitle", "Blur"):
        ttk.Radiobutton(controls, text=name, variable=mode, value=name, command=redraw).pack(side="left", padx=4)
    ttk.Button(controls, text="Undo blur", command=undo).pack(side="left")
    ttk.Button(controls, text="Apply layout", command=save).pack(side="right")
    strength_row = ttk.Frame(dialog, padding=(8, 0, 8, 8))
    strength_row.pack(fill="x")
    ttk.Label(strength_row, text="Blur strength (all boxes)").pack(side="left")
    ttk.Scale(strength_row, from_=4, to=40, variable=strength,
              command=lambda _: redraw()).pack(side="left", fill="x", expand=True, padx=8)
    ttk.Label(strength_row, textvariable=strength, width=3).pack(side="left")
    subtitle_row = ttk.Frame(dialog, padding=(8, 0, 8, 8))
    subtitle_row.pack(fill="x")
    swatch = tk.Label(subtitle_row, background=subtitle["color"], width=3)

    def choose_color():
        _, color = colorchooser.askcolor(color=subtitle["color"], parent=dialog)
        if color:
            subtitle["color"] = color
            swatch.configure(background=color)
            redraw()

    ttk.Button(subtitle_row, text="Subtitle color…", command=choose_color).pack(side="left")
    swatch.pack(side="left", padx=6)
    ttk.Label(subtitle_row, text="Font size").pack(side="left", padx=(8, 0))
    ttk.Scale(subtitle_row, from_=12, to=144, variable=font_size,
              command=lambda _: redraw()).pack(side="left", fill="x", expand=True, padx=8)
    ttk.Label(subtitle_row, textvariable=font_size, width=4).pack(side="left")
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
        subtitle_style = {**layout.get("subtitle", {}), "position": layout["position"]}
        track = prepare(cues, subtitle_style, frame, work, duration)
        encoders = ffmpeg_encoders(ffmpeg)
        encoder = next((name for name in ("h264_qsv", "h264_nvenc") if name in encoders), "libx264")
        video = apply_production_overlays(ffmpeg, source, work / "picture.mp4",
            {"blur_boxes": layout["blur_boxes"], "blur_strength": layout.get("blur_strength", 18),
             "_subtitle_png_track": track}, encoder, work, frame_size=frame)
        output = work / "output.mp4"
        run_media([ffmpeg, "-nostdin", "-v", "error", "-i", str(video), "-i", str(source),
                   "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac",
                   "-movflags", "+faststart", str(output)])
        output.replace(target)

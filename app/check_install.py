"""Offline post-install smoke checks. No API keys or Whisper models are loaded."""
from __future__ import annotations

import importlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
VERSION = "8.0.1"
PACKAGES = (
    "google.genai", "dotenv", "edge_tts", "faster_whisper", "ctranslate2",
    "av", "numpy", "PIL.Image", "requests", "playwright.sync_api", "fontTools",
)


def run(args: list[str], timeout: int = 30) -> str:
    result = subprocess.run(args, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=timeout)
    if result.returncode:
        detail = (result.stderr or result.stdout).strip()[-1200:]
        raise RuntimeError(f"{Path(args[0]).name} exited {result.returncode}: {detail}")
    return result.stdout


def check_packages() -> None:
    if sys.version_info[:2] != (3, 12) or sys.maxsize <= 2**32:
        raise RuntimeError("Expected 64-bit Python 3.12")
    for name in PACKAGES:
        importlib.import_module(name)
    import tkinter
    tkinter.Tcl()
    # Import the application entry point without opening its window or starting a job.
    importlib.import_module("controller")
    print("Python packages and application imports: OK", flush=True)


def check_browser() -> None:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, timeout=30000)
        try:
            page = browser.new_page()
            page.set_content("<html><body><p>Myanmar text renderer</p></body></html>")
            if not page.screenshot():
                raise RuntimeError("Chromium screenshot was empty")
        finally:
            browser.close()
    print("Chromium headless renderer: OK", flush=True)


def check_version(exe: str, name: str) -> None:
    version = run([exe, "-hide_banner", "-version"]).splitlines()[0]
    if not re.match(rf"^{name} version {re.escape(VERSION)}(?:[\s-]|$)", version):
        raise RuntimeError(f"Expected {name} {VERSION}, got: {version}")
    print(f"{name}: {exe} | {version}", flush=True)


def check_cpu_video(ffmpeg: str, ffprobe: str) -> None:
    """Write a tiny real MP4 and probe it (the same tools Splitter needs)."""
    with tempfile.TemporaryDirectory(prefix="recap-setup-") as folder:
        video = str(Path(folder) / "test.mp4")
        run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
             "-f", "lavfi", "-i", "testsrc2=size=128x128:rate=10:duration=1",
             "-c:v", "libx264", "-pix_fmt", "yuv420p", video])
        metadata = json.loads(run([ffprobe, "-v", "error", "-select_streams", "v:0",
                                   "-show_entries", "stream=codec_name,width,height",
                                   "-of", "json", video]))
        stream = metadata["streams"][0]
        if (stream.get("codec_name"), stream.get("width"), stream.get("height")) != ("h264", 128, 128):
            raise RuntimeError(f"Unexpected FFprobe result: {stream}")
    print("CPU H.264 encode and FFprobe: OK", flush=True)


def check_gpu_video(ffmpeg: str) -> None:
    """Advisory runtime test, not just an encoder-name listing."""
    from splitter import GPU_ENCODERS, encoder_args
    listed = run([ffmpeg, "-hide_banner", "-encoders"])
    for encoder in GPU_ENCODERS:
        if not re.search(rf"\b{re.escape(encoder)}\b", listed):
            print(f"{encoder}: not in this FFmpeg build", flush=True)
            continue
        try:
            run([ffmpeg, "-hide_banner", "-loglevel", "error",
                 "-f", "lavfi", "-i", "testsrc2=size=128x128:rate=10:duration=1",
                 *encoder_args(encoder, "720"), "-pix_fmt", "yuv420p",
                 "-f", "null", "-"], timeout=20)
        except (RuntimeError, subprocess.TimeoutExpired) as exc:
            print(f"{encoder}: unavailable on this PC ({exc})", flush=True)
        else:
            print(f"{encoder}: GPU encoding test OK", flush=True)
    print("GPU tests are advisory; Splitter can fall back to CPU libx264.", flush=True)


def main() -> int:
    try:
        check_packages()
        check_browser()
        # Check the installed project-local pair; explicit config overrides are
        # intentionally preserved and may choose a different binary at runtime.
        ffmpeg = str(ROOT / "ffmpeg" / "ffmpeg.exe")
        ffprobe = str(ROOT / "ffmpeg" / "ffprobe.exe")
        check_version(ffmpeg, "ffmpeg")
        check_version(ffprobe, "ffprobe")
        check_cpu_video(ffmpeg, ffprobe)
        check_gpu_video(ffmpeg)
    except Exception as exc:
        print(f"INSTALL CHECK FAILED: {exc}", file=sys.stderr, flush=True)
        return 1
    print("INSTALL CHECK OK", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

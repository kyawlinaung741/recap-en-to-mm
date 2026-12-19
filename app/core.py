from __future__ import annotations

import asyncio
import hashlib
import json
import os
import shutil
import socket
import subprocess
import re
import unicodedata
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable


LogFn = Callable[[str], None]
def _noop(_: str) -> None:
    pass


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)


def resolve_binary(explicit: str | None, executable: str, common: Iterable[str] = ()) -> str:
    candidates: list[str] = []
    if explicit:
        candidates.append(explicit)
    candidates.extend(common)
    for candidate in candidates:
        if candidate and os.path.isfile(candidate):
            return os.path.abspath(candidate)
    found = shutil.which(executable)
    if found:
        return found
    raise FileNotFoundError(f"{executable} မတွေ့ပါ။ config.json / PATH ကိုစစ်ပါ။")


# A user's PC got "WSServerHandshakeError: 403, message='Invalid response status'" on every try (2026-10-12):
# Microsoft's voice service refused the connection. It refuses many VPN / proxy servers: here the direct
# route worked while the same request through a v2rayN server got 403. edge-tts already corrects a wrong clock
# once. The "proxy" tries go through the PC's proxy (aiohttp does not read the Windows proxy by itself) for
# networks where only a proxy works, and the error says what to try.
EDGE_403_HELP = (
    "Microsoft's Edge voice service refused the connection (403). It refuses many VPN / proxy servers.\n"
    "1) If a VPN is on (v2rayN, Psiphon, 1.1.1.1 …), turn it off — or switch to another server — then press START / RESUME.\n"
    "2) Windows clock: Settings → Time & language → Set time automatically + the right time zone.\n"
    "3) Run INSTALL_REQUIREMENTS.bat again (it updates edge-tts).\n"
    "VPN ဖွင့်ထားရင် ပိတ်ပြီး (သို့) server ပြောင်းပြီး START / RESUME ပြန်နှိပ်ပါ။ ကွန်ပျူတာ နာရီ/Time zone မှန်မမှန်လည်း စစ်ပါ။"
)


def edge_proxy() -> str | None:
    """Proxy for the Edge TTS "proxy" tries: EDGE_TTS_PROXY / GEMINI_PROXY, else the Windows proxy, else a local
    v2rayN on 127.0.0.1:10808 when it is running, else none."""
    value = str(os.getenv("EDGE_TTS_PROXY") or os.getenv("GEMINI_PROXY") or "").strip()
    if value:
        return None if value.lower() in {"none", "direct", "off"} else value
    try:
        import urllib.request
        found = urllib.request.getproxies()
        value = str(found.get("https") or found.get("http") or "").strip()
        if value:
            return value if "://" in value else "http://" + value
    except Exception:
        pass
    try:
        with socket.create_connection(("127.0.0.1", 10808), timeout=0.2):
            return "http://127.0.0.1:10808"
    except OSError:
        return None


def is_edge_refused(error: BaseException | str) -> bool:
    text = str(error)
    return "403" in text or "WSServerHandshakeError" in text


class EdgeTTSEngine:
    """Local Edge-TTS adapter with resilient direct/system-route retries.

    Edge TTS uses a WebSocket service. ``NoAudioReceived`` is often a
    transport/route failure rather than a Smart Sync failure. Generate the
    MP3 in-process so the adapter can classify errors, back off, and try both
    a proxy-bypassed route and the inherited system/proxy route.
    """

    _PROXY_KEYS = (
        "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY",
        "http_proxy", "https_proxy", "all_proxy",
        "NO_PROXY", "no_proxy",
    )
    _env_lock = threading.Lock()
    DEFAULT_REQUEST_TIMEOUT_SECONDS = 45.0

    def __init__(self, *, ffmpeg: str, work_dir: Path, rate: str = "+0%", pitch: str = "+0Hz", log: LogFn = _noop) -> None:
        import importlib.util
        if importlib.util.find_spec("edge_tts") is None:
            raise RuntimeError("edge-tts မတွေ့ပါ။ pip install -U edge-tts လုပ်ပြီး ပြန်စမ်းပါ။")
        self.ffmpeg = ffmpeg
        self.work_dir = Path(work_dir)
        self.work_dir.mkdir(parents=True, exist_ok=True)
        self.rate = str(rate or "+0%").strip()
        self.pitch = str(pitch or "+0Hz").strip()
        self.log = log
        try:
            requested_timeout = float(os.getenv("EDGE_TTS_TIMEOUT_SECONDS", self.DEFAULT_REQUEST_TIMEOUT_SECONDS))
        except (TypeError, ValueError):
            requested_timeout = self.DEFAULT_REQUEST_TIMEOUT_SECONDS
        self.request_timeout_seconds = max(10.0, min(180.0, requested_timeout))
        self.VOICE_DATABASE: dict[str, dict[str, Any]] = {}
        self._counter = 0
        try:
            from importlib.metadata import version as _pkg_version
            edge_ver = _pkg_version("edge-tts")
        except Exception:
            edge_ver = "unknown"
        self.proxy = edge_proxy()
        self.log(f"✅ Edge TTS READY — version={edge_ver}, rate={self.rate}, pitch={self.pitch}, "
                 f"request timeout={self.request_timeout_seconds:.0f}s"
                 + (f" | proxy tries via {self.proxy}" if self.proxy else ""))

    @staticmethod
    def _clean_text(text: str) -> str:
        value = unicodedata.normalize("NFC", str(text or ""))
        value = "".join(ch if ch in "\n\t" or ord(ch) >= 32 else " " for ch in value)
        value = re.sub(r"\s+", " ", value).strip()
        if not value:
            raise RuntimeError("Edge TTS text is empty after cleanup.")
        if not any(ch.isalnum() for ch in value):
            raise RuntimeError(
                f"Edge TTS text contains no speakable letters/numbers: {value!r}. "
                "This is a translation placeholder, not a network failure."
            )
        return value

    async def _save_mp3_async(self, text: str, voice: str, mp3: Path, proxy: str | None = None) -> None:
        import edge_tts
        communicate = edge_tts.Communicate(
            text,
            voice=str(voice),
            rate=self.rate,
            pitch=self.pitch,
            proxy=proxy,
        )
        try:
            await asyncio.wait_for(
                communicate.save(str(mp3)),
                timeout=self.request_timeout_seconds,
            )
        except asyncio.TimeoutError as exc:
            raise TimeoutError(
                f"Edge TTS WebSocket request timed out after {self.request_timeout_seconds:.0f}s."
            ) from exc

    def _synthesize_once(self, text: str, voice: str, mp3: Path, *, direct: bool) -> None:
        # edge_tts/aiohttp respects environment/system proxy settings. Some
        # setups need a proxy for Gemini while Edge TTS succeeds only direct.
        with self._env_lock:
            backup = {key: os.environ.get(key) for key in self._PROXY_KEYS}
            try:
                if direct:
                    for key in self._PROXY_KEYS:
                        os.environ.pop(key, None)
                    os.environ["NO_PROXY"] = "*"
                    os.environ["no_proxy"] = "*"
                asyncio.run(self._save_mp3_async(text, voice, mp3, None if direct else self.proxy))
            finally:
                for key, old_value in backup.items():
                    if old_value is None:
                        os.environ.pop(key, None)
                    else:
                        os.environ[key] = old_value

    def generate_channel99_voice(self, text: str, voice: str):
        clean_text = self._clean_text(text)
        self._counter += 1
        stem = f"edge_{self._counter:05d}_{hashlib.sha1(clean_text.encode('utf-8')).hexdigest()[:10]}"
        mp3 = self.work_dir / f"{stem}.mp3"
        wav = self.work_dir / f"{stem}.wav"
        mp3.unlink(missing_ok=True)
        wav.unlink(missing_ok=True)

        # The previous 0.5-second retry was too short for transient WebSocket
        # failures. Try direct twice, then inherited system/proxy twice.
        routes = [
            (True, "direct", 0.0),
            (True, "direct", 1.5),
            (False, "system/proxy", 2.5),
            (False, "system/proxy", 5.0),
        ]
        errors: list[str] = []
        for attempt, (direct, route_name, delay) in enumerate(routes, start=1):
            if delay:
                time.sleep(delay)
            mp3.unlink(missing_ok=True)
            try:
                self.log(
                    f"🌐 Edge TTS request {attempt}/{len(routes)} — {route_name} route | "
                    f"voice={voice} | chars={len(clean_text)} | timeout={self.request_timeout_seconds:.0f}s"
                )
                self._synthesize_once(clean_text, voice, mp3, direct=direct)
                if not mp3.is_file() or mp3.stat().st_size < 256:
                    raise RuntimeError("Edge TTS returned no usable MP3 data.")
                if attempt > 1:
                    self.log(f"✅ Edge TTS recovered on {route_name} route (attempt {attempt}/{len(routes)})")
                break
            except Exception as exc:
                name = type(exc).__name__
                msg = str(exc).strip()
                if not msg:
                    msg = "request timed out or was cancelled"
                errors.append(f"{route_name}#{attempt}: {name}: {msg}")
                mp3.unlink(missing_ok=True)
                self.log(f"⚠️ Edge TTS {route_name} attempt {attempt}/{len(routes)} failed: {name}: {msg}")
        else:
            preview = clean_text[:160].replace("\n", " ")
            if all(is_edge_refused(e) for e in errors):
                raise RuntimeError(EDGE_403_HELP + "\n\nLast error: " + errors[-1][:300])
            raise RuntimeError(
                "Edge TTS service returned no audio after direct + system/proxy retries. "
                f"voice={voice}, rate={self.rate}, pitch={self.pitch}, chars={len(clean_text)}, "
                f"text_preview={preview!r}. Last errors: " + " | ".join(errors[-4:])
            )

        conv = subprocess.run(
            [self.ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(mp3),
             "-ac", "1", "-ar", "24000", "-c:a", "pcm_s16le", str(wav)],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        try:
            mp3.unlink(missing_ok=True)
        except Exception:
            pass
        if conv.returncode != 0 or not wav.is_file():
            raise RuntimeError("Edge TTS WAV conversion failed: " + (conv.stderr or "")[-2000:])
        return str(wav)


def _seconds(value: Any) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value or "").strip()
    if not text:
        return 0.0
    try:
        return float(text)
    except ValueError:
        pass
    total = 0.0
    for part in text.split(":"):
        total = total * 60.0 + float(part)
    return total


def normalize_segments(plan: dict[str, Any]) -> list[dict[str, Any]]:
    raw = plan.get("segments")
    if not isinstance(raw, list) or not raw:
        raise ValueError("smart_sync_plan.json ထဲမှာ timestamp-resolved 'segments' မရှိပါ။")
    out: list[dict[str, Any]] = []
    for source_index, item in enumerate(raw):
        if not isinstance(item, dict):
            continue
        text = str(item.get("narration", item.get("text", ""))).strip()
        start = _seconds(item.get("video_start", item.get("start", 0.0)))
        end = _seconds(item.get("video_end", item.get("end", 0.0)))
        if not text or end <= start + 0.01:
            continue
        out.append({
            "segment_id": len(out) + 1,
            "source_index": source_index,
            "video_start": round(max(0.0, start), 3),
            "video_end": round(max(0.0, end), 3),
            # Full Movie Dub uses speech timestamps, not the midpoint visual
            # coverage boundaries used by legacy Smart Sync.
            "speech_start": round(max(0.0, _seconds(item.get("gemini_start", item.get("speech_start", start)))), 3),
            "speech_end": round(max(0.0, _seconds(item.get("gemini_end", item.get("speech_end", end)))), 3),
            "narration": text,
        })
    if not out:
        raise ValueError("အသုံးပြုလို့ရတဲ့ narration + timestamp segments မရှိပါ။")
    out.sort(key=lambda x: (x["video_start"], x["video_end"]))
    for i, seg in enumerate(out, 1):
        seg["segment_id"] = i
    return out


def _stamp(seconds: float) -> str:
    ms = max(0, int(round(seconds * 1000.0)))
    h, rem = divmod(ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}h{m:02d}m{s:02d}s{ms:03d}"


def segment_basename(seg: dict[str, Any]) -> str:
    return f"S{int(seg['segment_id']):04d}_{_stamp(float(seg['video_start']))}__{_stamp(float(seg['video_end']))}"


# English glosses in brackets ("ဂူ (Gu)") are not read by the Burmese voice (2026-10-12).
_GLOSS_RE = re.compile(r"\s*\((?=[^)]*[A-Za-z])[^)]*\)")
_LATIN_RUN_RE = re.compile(r"[A-Za-z][A-Za-z'\u2019\-]*")


def spoken_text(text: str) -> str:
    """The narration as the voice should say it: Latin-letter glosses in ( ) dropped."""
    value = str(text or "")
    bare = _GLOSS_RE.sub("", value)
    if bare != value and any(ch.isalpha() for ch in bare):
        return re.sub(r"\s+", " ", bare).strip()
    return value


_GRADE_PRONUNCIATIONS = {
    "SS": "အက်စ်အက်စ်",
    "S": "အက်စ်",
    "A": "အေ",
    "B": "ဘီ",
    "C": "စီ",
}


def normalize_grade_pronunciation(text: str) -> str:
    """Expand standalone uppercase grade/letter labels before TTS only."""
    value = str(text or "")
    # Keep normal English words intact; subtitles/source text use the original.
    grade_pattern = re.compile(r"(?<![A-Za-z])(?:SS|S|A|B|C)(?![A-Za-z])")
    return grade_pattern.sub(lambda match: _GRADE_PRONUNCIATIONS[match.group(0)], value)


def without_english(text: str) -> str:
    """Last try for a line Edge TTS gave no audio for: the English words left out."""
    return re.sub(r"\s+", " ", _LATIN_RUN_RE.sub(" ", str(text or ""))).strip()


def segment_fingerprint(seg: dict[str, Any], voice: str) -> str:
    payload = {
        "voice": voice,
        "video_start": seg["video_start"],
        "video_end": seg["video_end"],
        "narration": seg["narration"],
    }
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def probe_duration(ffprobe: str, path: Path) -> float:
    result = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {result.stderr[-2000:]}")
    return float(result.stdout.strip())


def probe_wav_duration(ffprobe: str, path: Path) -> float:
    """Read WAV duration from its integer sample-frame count, not rounded container timestamps."""
    import wave

    try:
        with wave.open(str(path), "rb") as reader:
            rate = int(reader.getframerate())
            frames = int(reader.getnframes())
        if rate > 0 and frames > 0:
            return frames / float(rate)
    except (wave.Error, EOFError, OSError):
        pass
    return probe_duration(ffprobe, path)


def probe_stream_durations(ffprobe: str, path: Path) -> dict[str, float]:
    """Return decoded stream durations independently; container duration can hide A/V drift."""
    result = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries",
         "stream=codec_type,duration,duration_ts,time_base,sample_rate",
         "-of", "json", str(path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if result.returncode != 0:
        raise RuntimeError(f"ffprobe stream timing failed: {result.stderr[-2000:]}")
    streams = json.loads(result.stdout or "{}").get("streams") or []
    found: dict[str, float] = {}
    for stream in streams:
        kind = str(stream.get("codec_type") or "")
        if kind not in {"video", "audio"} or kind in found:
            continue
        duration = stream.get("duration")
        if duration not in (None, "N/A", ""):
            found[kind] = float(duration)
            continue
        ticks, time_base = stream.get("duration_ts"), stream.get("time_base")
        if ticks not in (None, "N/A", "") and time_base:
            numerator, denominator = str(time_base).split("/", 1)
            found[kind] = int(ticks) * int(numerator) / int(denominator)
    missing = {"video", "audio"} - set(found)
    if missing:
        raise RuntimeError(f"Final file is missing timed streams: {', '.join(sorted(missing))}")
    return found


def assert_duration_sync(video_seconds: float, audio_seconds: float, *, tolerance: float, stage: str) -> float:
    """Fail closed when independently measured A/V durations exceed the allowed clock error."""
    video_seconds, audio_seconds = float(video_seconds), float(audio_seconds)
    if video_seconds <= 0 or audio_seconds <= 0:
        raise RuntimeError(f"{stage}: invalid A/V duration (video={video_seconds}, audio={audio_seconds}).")
    diff = video_seconds - audio_seconds
    if abs(diff) > float(tolerance):
        raise RuntimeError(
            f"{stage}: A/V sync audit FAILED — picture={video_seconds:.6f}s, "
            f"narration={audio_seconds:.6f}s, diff={diff:+.6f}s, "
            f"allowed={float(tolerance):.6f}s. Final output was not accepted."
        )
    return diff


def next_cumulative_frame_count(audio_end_seconds: float, frames_done: int, fps: int = 30,
                                allow_zero: bool = False) -> tuple[int, int]:
    """Allocate frames from the absolute audio timeline; rounding stays below half a frame."""
    target_total = int(round(max(0.0, float(audio_end_seconds)) * int(fps)))
    count = target_total - int(frames_done)
    if count < 1 and not (allow_zero and count == 0):
        raise ValueError(
            f"Audio segment is too short to receive a video frame at {fps} fps "
            f"(audio_end={audio_end_seconds:.9f}s, frames_done={frames_done})."
        )
    return count, target_total


def _concat_list_line(path: Path) -> str:
    p = str(path.resolve()).replace("\\", "/")
    p = p.replace("'", "'\\''")
    return f"file '{p}'"


def trim_edge_silence(
    source: Path,
    target: Path,
    *,
    keep_lead: float = 0.05,
    keep_tail: float = 0.20,
    min_duration: float = 0.0,
    threshold_db: float = -50.0,
) -> tuple[Path, float]:
    """Short pauses: cut the silence Edge TTS puts before (~0.2 s) and after (~0.8 s) each clip.

    Joined clips then pause keep_lead + keep_tail (~0.25 s, like a sentence break) instead of ~1 s.
    A clip is never made shorter than min_duration: below source window / max_video_speed Smart
    Sync would have to cut the picture, so there a longer pause is kept. Pauses inside the clip
    are untouched and the source WAV (the TTS cache) is never changed.
    Returns (file to use, its duration).
    """
    import wave

    import numpy as np

    with wave.open(str(source), "rb") as reader:
        params = reader.getparams()
        raw = reader.readframes(params.nframes)
    rate = int(params.framerate or 1)
    if params.sampwidth != 2 or not params.nframes:
        return source, params.nframes / float(rate)
    samples = np.frombuffer(raw, dtype="<i2").reshape(-1, params.nchannels)
    duration = len(samples) / rate
    window = max(1, rate // 100)  # 10 ms
    count = len(samples) // window
    if not count:
        return source, duration
    blocks = samples[: count * window].astype(np.float32).reshape(count, window, params.nchannels)
    level = np.sqrt(np.mean(blocks ** 2, axis=(1, 2))) / 32768.0
    loud = np.nonzero(level > 10 ** (threshold_db / 20.0))[0]
    if not loud.size:
        return source, duration
    start = max(0.0, loud[0] * window / rate - keep_lead)
    end = min(duration, (loud[-1] + 1) * window / rate + keep_tail)
    if end - start < min_duration:
        end = min(duration, start + min_duration)
        start = max(0.0, end - min_duration)
    first, last = int(round(start * rate)), int(round(end * rate))
    if first <= 0 and last >= len(samples):
        return source, duration
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_file() and target.stat().st_mtime >= source.stat().st_mtime:
        try:
            with wave.open(str(target), "rb") as existing:
                if existing.getnframes() == last - first:
                    return target, (last - first) / rate
        except (wave.Error, EOFError):
            pass
    partial = target.with_name(target.stem + ".partial.wav")
    with wave.open(str(partial), "wb") as writer:
        writer.setnchannels(params.nchannels)
        writer.setsampwidth(2)
        writer.setframerate(rate)
        writer.writeframes(samples[first:last].tobytes())
    partial.replace(target)
    return target, (last - first) / rate


def concat_audio(ffmpeg: str, parts: list[Path], output: Path, work_dir: Path) -> None:
    if not parts:
        raise ValueError("Audio parts မရှိပါ။")
    list_file = work_dir / "audio_parts.txt"
    list_file.write_text("\n".join(_concat_list_line(p) for p in parts) + "\n", encoding="utf-8")
    cmd = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", str(list_file),
        "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(output),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        raise RuntimeError(f"Audio concat failed:\n{result.stderr[-4000:]}")


def audio_clock_seconds(seconds: float, sample_rate: int = 48000) -> float:
    """Round a duration once to the exact PCM sample clock used by the mix."""
    rate = max(1, int(sample_rate))
    return max(1, int(round(max(0.0, float(seconds)) * rate))) / float(rate)


def extract_audio_window(ffmpeg: str, ffprobe: str, source_video: Path, start: float,
                         duration: float, output: Path) -> float:
    """Extract source audio with an exact 48 kHz sample count."""
    target = audio_clock_seconds(duration)
    samples = int(round(target * 48000))
    cmd = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{start:.6f}",
        "-t", f"{max(0.0, float(duration)):.6f}", "-i", str(source_video), "-vn",
        "-af", f"aresample=48000,apad,atrim=end_sample={samples},asetpts=PTS-STARTPTS",
        "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(output),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0 or not output.is_file():
        output.unlink(missing_ok=True)
        raise RuntimeError(f"Full movie source audio failed:\n{result.stderr[-3000:]}")
    actual = probe_wav_duration(ffprobe, output)
    if abs(actual - target) > 1.0 / 48000.0:
        raise RuntimeError(f"Source audio window clock mismatch: expected={target:.9f}s, actual={actual:.9f}s")
    return actual


def align_audio_to_video_clock(
    ffmpeg: str,
    ffprobe: str,
    source: Path,
    output: Path,
    target_duration: float,
    *,
    max_adjustment: float,
) -> tuple[Path, float, float]:
    """Align a near-equal WAV duration to the final CFR video clock.

    Overlay re-encoding (especially QSV) can round a frame-locked video up by
    an extra frame. Only a bounded, frame-clock-sized difference is corrected:
    audio is padded with silence when the video is longer, or trimmed when it
    is shorter. A real accumulated drift is rejected instead of hidden.
    Returns (output_path, old_duration, new_duration).
    """
    target = max(0.08, float(target_duration))
    current = probe_wav_duration(ffprobe, source)
    difference = target - current
    if abs(difference) > float(max_adjustment):
        raise RuntimeError(
            f"Audio/video clock difference is too large to normalize: "
            f"video={target:.6f}s, audio={current:.6f}s, diff={difference:+.6f}s, "
            f"allowed adjustment={float(max_adjustment):.6f}s."
        )
    if abs(difference) <= 1.0 / 48000.0:
        return source, current, current

    output.parent.mkdir(parents=True, exist_ok=True)
    output.unlink(missing_ok=True)
    cmd = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(source),
        "-af", f"apad,atrim=duration={target:.6f},asetpts=PTS-STARTPTS",
        "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(output),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0 or not output.is_file():
        output.unlink(missing_ok=True)
        raise RuntimeError(f"Audio/video clock alignment failed:\n{result.stderr[-3000:]}")
    aligned = probe_wav_duration(ffprobe, output)
    return output, current, aligned


def _sync_filter(
    source_duration: float,
    target_duration: float,
    *,
    max_video_speed: float = 1.25,
    max_video_slow: float = 1.35,
    smooth_freeze_fallback: bool = False,
    max_freeze_hold: float = 0.75,
) -> tuple[str, dict[str, float]]:
    """Recap-style hybrid timing plan for one timestamp segment.

    - Normal case: exact setpts to the actual TTS duration.
    - Audio much shorter: cap speed-up at max_video_speed, then trim.
    - Audio much longer: cap slow-down at max_video_slow.  When the requested
      stretch exceeds that visual limit, the caller may distribute short
      freeze holds across the segment instead of making motion unnaturally slow.
    """
    if source_duration <= 0.01 or target_duration <= 0.01:
        raise ValueError("Smart Sync duration invalid")
    max_speed = max(1.0, float(max_video_speed))
    max_slow = max(1.0, float(max_video_slow))
    desired = target_duration / source_duration
    min_factor = 1.0 / max_speed

    if desired < min_factor:
        applied = min_factor
        adjusted = source_duration * applied
        return (
            f"trim=duration={source_duration:.6f},setpts={applied:.9f}*(PTS-STARTPTS),trim=duration={target_duration:.6f},setpts=PTS-STARTPTS,fps=30",
            {
                "desired_factor": desired,
                "applied_factor": applied,
                "source_duration": source_duration,
                "target_duration": target_duration,
                "freeze_duration": 0.0,
                "freeze_count": 0.0,
                "hybrid_used": 0.0,
            },
        )

    if desired <= max_slow or not smooth_freeze_fallback:
        # With fallback disabled this deliberately behaves like V0.2.4 exact sync.
        applied = desired
        return (
            f"trim=duration={source_duration:.6f},setpts={applied:.9f}*(PTS-STARTPTS),fps=30",
            {
                "desired_factor": desired,
                "applied_factor": applied,
                "source_duration": source_duration,
                "target_duration": target_duration,
                "freeze_duration": 0.0,
                "freeze_count": 0.0,
                "hybrid_used": 0.0,
            },
        )

    applied = max_slow
    adjusted = source_duration * applied
    freeze_duration = max(0.0, target_duration - adjusted)
    # The filter string is not used for the hybrid case; render_video_part builds
    # a split/concat graph so the hold time is distributed across the segment.
    return (
        "",
        {
            "desired_factor": desired,
            "applied_factor": applied,
            "source_duration": source_duration,
            "target_duration": target_duration,
            "freeze_duration": freeze_duration,
            "freeze_count": 0.0,
            "hybrid_used": 1.0,
            "max_freeze_hold": max(0.15, float(max_freeze_hold)),
        },
    )


OUTPUT_RATIOS = ("16:9", "9:16", "1:1", "Original")
FRAME_FILLS = ("blur", "black", "crop")  # fit on a blurred copy / fit with black bars / crop to fill
OUTPUT_LONG_SIDE = 1920


def _even(value: float) -> int:
    return max(2, int(round(float(value) / 2.0)) * 2)


def probe_video_size(ffprobe: str, path: Path | str) -> tuple[int, int]:
    """Width/height of the first video stream as ffmpeg decodes it (phone rotation applied)."""
    result = subprocess.run(
        [ffprobe, "-v", "error", "-select_streams", "v:0", "-show_streams", "-of", "json", str(path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if result.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {result.stderr[-1200:]}")
    streams = (json.loads(result.stdout or "{}").get("streams") or [{}])
    video = streams[0] if streams else {}
    width, height = int(video.get("width") or 0), int(video.get("height") or 0)
    rotation = 0
    for side in video.get("side_data_list") or []:
        if "rotation" in side:
            try:
                rotation = int(round(float(side["rotation"])))
            except (TypeError, ValueError):
                pass
    if not rotation:
        try:
            rotation = int(round(float((video.get("tags") or {}).get("rotate", 0) or 0)))
        except (TypeError, ValueError):
            rotation = 0
    if abs(rotation) % 180 == 90:
        width, height = height, width
    return width, height


# Video quality (2026-10-24, user: "low-end PCs take very long"). Measured on 4 CPU threads, 20 s of a real
# video, 9:16 blur: 1080p medium crf18 52.5 s, 720p veryfast crf20 9.3 s, 480p superfast crf23 3.6 s.
# The layout (title / logo / text / subtitle sizes, preview) stays designed on the 1080 frame; only the
# rendered frame and the encoder settings change, and pixel sizes are scaled by the same factor.
VIDEO_QUALITIES = {"1080": 1.0, "720": 720 / 1080, "480": 480 / 1080}
QUALITY_LABELS = {"1080": "1080p — best (slow on PCs without NVIDIA)", "720": "720p — faster",
                  "480": "480p — fastest (low-end PCs)"}
_X264_ARGS = {"1080": ["-preset", "medium", "-crf", "18"], "720": ["-preset", "veryfast", "-crf", "20"],
              "480": ["-preset", "superfast", "-crf", "23"]}
_NVENC_ARGS = {"1080": ["-preset", "p5", "-rc", "vbr", "-cq", "19", "-b:v", "0"],
               "720": ["-preset", "p4", "-rc", "vbr", "-cq", "21", "-b:v", "0"],
               "480": ["-preset", "p3", "-rc", "vbr", "-cq", "24", "-b:v", "0"]}
_QSV_ARGS = {"1080": ["-preset", "medium", "-global_quality", "23"],
             "720": ["-preset", "faster", "-global_quality", "25"],
             "480": ["-preset", "veryfast", "-global_quality", "28"]}
_HARDWARE_ENCODERS = {"h264_qsv", "h264_nvenc"}


def video_quality(value: Any) -> str:
    text = str(value or "").strip().lower().removesuffix("p")
    return text if text in VIDEO_QUALITIES else "1080"


def quality_scale(value: Any) -> float:
    return VIDEO_QUALITIES[video_quality(value)]


def output_canvas(ratio: str, source_w: int = 0, source_h: int = 0, quality: str = "1080") -> tuple[int, int]:
    """Final frame size at 1080 quality: 16:9 = 1920x1080, 9:16 = 1080x1920, 1:1 = 1080x1080, Original = the
    source shape (long side at most 1920); 720 / 480 quality = the same shape smaller."""
    if ratio == "9:16":
        cw, ch = 1080, 1920
    elif ratio == "1:1":
        cw, ch = 1080, 1080
    elif ratio == "Original" and source_w > 0 and source_h > 0:
        scale = min(1.0, OUTPUT_LONG_SIDE / max(source_w, source_h))
        cw, ch = _even(source_w * scale), _even(source_h * scale)
    else:
        cw, ch = 1920, 1080
    k = quality_scale(quality)
    return (cw, ch) if k == 1.0 else (_even(cw * k), _even(ch * k))


def frame_layout(ratio: str, fill: str, source_w: int, source_h: int,
                 canvas: tuple[int, int] | None = None) -> dict[str, Any]:
    """Everything _visual_filters needs; `canvas` overrides the size (the preview draws smaller)."""
    ratio = ratio if ratio in OUTPUT_RATIOS else "16:9"
    cw, ch = canvas or output_canvas(ratio, source_w, source_h)
    return {"ratio": ratio, "fill": fill if fill in FRAME_FILLS else "blur",
            "cw": _even(cw), "ch": _even(ch), "sw": int(source_w or 0), "sh": int(source_h or 0)}


def _visual_filters(mirror_video: bool, zoom_factor: float,
                    layout: dict[str, Any] | None = None) -> tuple[str, float]:
    """Flip + zoom + placement on the output frame, as one filtergraph string.

    Crop (and any source already of the frame's shape) fills the frame and cuts the overflow —
    exactly the old 16:9 behaviour. Blur / black keep the whole picture visible, centred, with a
    blurred copy of it or black bars in the free room. Zoom always zooms the picture itself.
    """
    zoom = max(1.0, min(float(zoom_factor), 1.25))
    lay = layout or {"fill": "crop", "cw": 1920, "ch": 1080, "sw": 0, "sh": 0}
    cw, ch = int(lay["cw"]), int(lay["ch"])
    sw, sh = int(lay.get("sw") or 0) or cw, int(lay.get("sh") or 0) or ch
    head = "hflip," if mirror_video else ""
    if lay.get("fill") == "crop" or abs(sw / sh - cw / ch) < 0.01:
        fill_w, fill_h = max(cw, _even(cw * zoom)), max(ch, _even(ch * zoom))
        return (f"{head}scale={fill_w}:{fill_h}:force_original_aspect_ratio=increase,"
                f"crop={cw}:{ch},setsar=1,format=yuv420p"), zoom
    scale = min(cw / sw, ch / sh)
    pw, ph = min(cw, _even(sw * scale)), min(ch, _even(sh * scale))
    zw, zh = max(pw, _even(pw * zoom)), max(ph, _even(ph * zoom))
    ox, oy = _even((cw - pw) / 2.0) if cw > pw else 0, _even((ch - ph) / 2.0) if ch > ph else 0
    picture = f"scale={zw}:{zh},crop={pw}:{ph},setsar=1"
    if lay.get("fill") == "black":
        return f"{head}{picture},pad={cw}:{ch}:{ox}:{oy}:color=black,setsar=1,format=yuv420p", zoom
    bw, bh = _even(cw / 4.0), _even(ch / 4.0)  # the blurred copy is made small (fast), then scaled up
    luma = max(1, min(14, min(bw, bh) // 2 - 1))
    chroma = max(1, min(7, min(bw, bh) // 4 - 1))
    return (f"{head}split=2[vffg0][vfbg0];"
            f"[vfbg0]scale={bw}:{bh}:force_original_aspect_ratio=increase,crop={bw}:{bh},"
            f"boxblur=luma_radius={luma}:luma_power=2:chroma_radius={chroma}:chroma_power=1,"
            f"scale={cw}:{ch},eq=brightness=-0.06:saturation=0.85,setsar=1[vfbg];"
            f"[vffg0]{picture}[vffg];"
            f"[vfbg][vffg]overlay={ox}:{oy},format=yuv420p"), zoom


def _distributed_freeze_graph(
    source_duration: float,
    target_duration: float,
    slow_factor: float,
    freeze_duration: float,
    mirror_video: bool,
    zoom_factor: float,
    max_freeze_hold: float,
    layout: dict[str, Any] | None = None,
) -> tuple[str, str, dict[str, float]]:
    """Build a smooth-ish hybrid graph: moderate slow motion + distributed holds.

    Rather than one long frozen tail, the remaining hold time is spread over
    several positions inside the source segment.  Each hold clones the nearby
    frame for a short period, then motion continues.
    """
    import math

    max_hold = max(0.15, min(float(max_freeze_hold), 1.50))
    # Aim for <= max_hold per pause, but avoid pathological graph sizes.
    hold_count = max(1, int(math.ceil(freeze_duration / max_hold)))
    hold_count = min(24, hold_count)
    hold_each = freeze_duration / hold_count if hold_count else 0.0

    # Split source into equal pieces; hold after each piece (including the last).
    # This makes long extra duration less noticeable than one multi-second tail freeze.
    chunk_count = hold_count
    chunk_source = source_duration / chunk_count
    filters: list[str] = []
    split_labels = "".join(f"[src{i}]" for i in range(chunk_count))
    filters.append(f"[0:v]split={chunk_count}{split_labels}")
    out_labels: list[str] = []
    for i in range(chunk_count):
        a = i * chunk_source
        b = source_duration if i == chunk_count - 1 else (i + 1) * chunk_source
        src_len = b - a
        slowed_len = src_len * slow_factor
        target_len = slowed_len + hold_each
        label = f"[h{i}]"
        filters.append(
            f"[src{i}]trim=start={a:.6f}:end={b:.6f},"
            f"setpts={slow_factor:.9f}*(PTS-STARTPTS),fps=30,"
            f"tpad=stop_mode=clone:stop_duration={hold_each:.6f},"
            f"trim=duration={target_len:.6f},setpts=PTS-STARTPTS{label}"
        )
        out_labels.append(label)
    filters.append(f"{''.join(out_labels)}concat=n={chunk_count}:v=1:a=0[vhyb]")
    visual, zoom = _visual_filters(mirror_video, zoom_factor, layout)
    filters.append(f"[vhyb]{visual}[vout]")
    metrics = {
        "desired_factor": target_duration / source_duration,
        "applied_factor": slow_factor,
        "source_duration": source_duration,
        "target_duration": target_duration,
        "freeze_duration": freeze_duration,
        "freeze_count": float(hold_count),
        "freeze_each": hold_each,
        "hybrid_used": 1.0,
        "zoom_factor": zoom,
        "mirror_video": 1.0 if mirror_video else 0.0,
    }
    return ";".join(filters), "[vout]", metrics

def ffmpeg_encoders(ffmpeg: str) -> set[str]:
    result = subprocess.run([ffmpeg, "-hide_banner", "-encoders"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    text = (result.stdout or "") + "\n" + (result.stderr or "")
    encoders: set[str] = set()
    for line in text.splitlines():
        fields = line.split()
        if len(fields) >= 2 and fields[0].startswith("V"):
            encoders.add(fields[1])
    return encoders


def _render_timeout_seconds(target_duration: float, encoder: str) -> float:
    """Bound a segment render while allowing slower CPU fallback enough time."""
    duration = max(0.1, float(target_duration))
    if encoder in _HARDWARE_ENCODERS:
        return max(90.0, min(300.0, 60.0 + duration * 12.0))
    return max(180.0, min(900.0, 120.0 + duration * 30.0))


def render_video_part(
    ffmpeg: str,
    source: Path,
    output: Path,
    seg: dict[str, Any],
    target_duration: float,
    encoder: str,
    mirror_video: bool = True,
    zoom_factor: float = 1.05,
    max_video_speed: float = 1.25,
    max_video_slow: float = 1.35,
    smooth_freeze_fallback: bool = False,
    max_freeze_hold: float = 0.75,
    frame_count: int | None = None,
    layout: dict[str, Any] | None = None,
    quality: str = "1080",
    timeout_seconds: float | None = None,
) -> dict[str, float]:
    """frame_count (when given) locks the part to exactly that many 30 fps frames.
    layout (frame_layout) is the output ratio / fill; None = the original 16:9 fill.

    Without it each part rounds up to the next whole frame; over ~270 parts that
    added ~6 s, so the picture drifted behind the narration and -shortest cut the end.
    """
    source_duration = float(seg["video_end"]) - float(seg["video_start"])
    frame_lock = ["-frames:v", str(int(frame_count))] if frame_count and frame_count > 0 else []
    sync_vf, metrics = _sync_filter(
        source_duration,
        target_duration,
        max_video_speed=max_video_speed,
        max_video_slow=max_video_slow,
        smooth_freeze_fallback=smooth_freeze_fallback,
        max_freeze_hold=max_freeze_hold,
    )

    common_input = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-ss", f"{float(seg['video_start']):.6f}",
        "-t", f"{source_duration:.6f}",
        "-i", str(source), "-an",
    ]

    if metrics.get("hybrid_used", 0.0) >= 0.5:
        graph, out_label, metrics = _distributed_freeze_graph(
            source_duration=source_duration,
            target_duration=target_duration,
            slow_factor=float(metrics["applied_factor"]),
            freeze_duration=float(metrics["freeze_duration"]),
            mirror_video=mirror_video,
            zoom_factor=zoom_factor,
            max_freeze_hold=max_freeze_hold,
            layout=layout,
        )
        cmd = [
            *common_input,
            "-filter_complex", graph,
            "-map", out_label,
            *frame_lock,
            *_encoder_args(encoder, quality),
            "-fps_mode", "cfr", "-r", "30", "-video_track_timescale", "30000",
            "-movflags", "+faststart", str(output),
        ]
    else:
        visual, zoom = _visual_filters(mirror_video, zoom_factor, layout)
        vf = sync_vf + "," + visual
        if frame_lock:
            # Clone the last frame briefly so -frames:v can always be satisfied.
            vf += ",tpad=stop_mode=clone:stop_duration=0.5"
            metrics["frame_count"] = float(frame_count)
        metrics["zoom_factor"] = zoom
        metrics["mirror_video"] = 1.0 if mirror_video else 0.0
        cmd = [
            *common_input,
            "-vf", vf,
            *frame_lock,
            *_encoder_args(encoder, quality),
            "-fps_mode", "cfr", "-r", "30", "-video_track_timescale", "30000",
            "-movflags", "+faststart", str(output),
        ]

    timeout = float(timeout_seconds or _render_timeout_seconds(target_duration, encoder))
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        output.unlink(missing_ok=True)
        raise TimeoutError(
            f"Video segment render timed out ({encoder}) after {timeout:.0f}s; "
            "incomplete output removed."
        ) from exc
    if result.returncode != 0:
        output.unlink(missing_ok=True)
        raise RuntimeError(f"Video segment render failed ({encoder}):\n{result.stderr[-4000:]}")
    if not output.is_file() or output.stat().st_size == 0:
        output.unlink(missing_ok=True)
        raise RuntimeError(f"Video segment render ({encoder}) returned success but produced no output file.")
    return metrics

def concat_video_parts(ffmpeg: str, parts: list[Path], output: Path, work_dir: Path) -> None:
    list_file = work_dir / "video_parts.txt"
    list_file.write_text("\n".join(_concat_list_line(p) for p in parts) + "\n", encoding="utf-8")
    # Every segment is encoded at CFR 30 fps with a 1/30000 MP4 time base.
    # Keep that exact frame clock when remuxing thousands of parts; do not let
    # per-file MP4 timescale rounding accumulate across a multi-hour timeline.
    cmd = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", str(list_file),
        "-map", "0:v:0", "-c:v", "copy", "-video_track_timescale", "30000",
        "-movflags", "+faststart", str(output),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        raise RuntimeError(f"Video concat failed:\n{result.stderr[-4000:]}")


def mux_audio(ffmpeg: str, video: Path, audio: Path, output: Path, volume_percent: int = 100) -> None:
    # Narration gain (100 = unchanged); the limiter keeps a raised voice from clipping.
    volume = [] if int(volume_percent) == 100 else [
        "-af", f"volume={int(volume_percent) / 100.0:.3f},alimiter=limit=0.95:level=disabled"]
    cmd = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(video), "-i", str(audio),
        "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", *volume, "-c:a", "aac", "-b:a", "192k",
        "-shortest", "-video_track_timescale", "30000", "-movflags", "+faststart", str(output),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        raise RuntimeError(f"Final mux failed:\n{result.stderr[-4000:]}")


def normalize_hybrid_overlay_input(
    ffmpeg: str, input_video: Path, output_video: Path, encoder: str,
    quality: str, log: LogFn = _noop, layout: dict[str, Any] | None = None,
    mirror_video: bool = True, zoom_factor: float = 1.05,
) -> Path:
    """Make a clean CFR intermediate for the optional Hybrid overlay flow."""
    output_video.unlink(missing_ok=True)
    pixel_format = "nv12" if encoder == "h264_qsv" else "yuv420p"
    # Hybrid assembles source-sized clips.  Production overlays, however, use
    # coordinates from the user-selected output canvas.  Apply the same frame
    # layout as standard Smart Sync here, before subtitle PNGs and blur boxes
    # are composited, so both paths use identical dimensions and positions.
    visual, _ = _visual_filters(mirror_video, zoom_factor, layout)
    graph = f"[0:v]setpts=PTS-STARTPTS,fps=30,{visual},format={pixel_format}[vout]"
    log("🔧 Hybrid Overlay Input — applying output canvas + zero-based CFR 30 FPS")
    cmd = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(input_video),
        "-an", "-filter_complex", graph, "-map", "[vout]",
        *_encoder_args(encoder, quality), "-fps_mode", "cfr", "-r", "30",
        "-video_track_timescale", "30000", "-progress", "pipe:1", "-nostats",
        "-movflags", "+faststart", str(output_video),
    ]
    import tempfile
    import time as _time

    total_duration = 0.0
    try:
        ffprobe_name = "ffprobe.exe" if Path(ffmpeg).suffix.lower() == ".exe" else "ffprobe"
        ffprobe_path = Path(ffmpeg).with_name(ffprobe_name)
        if not ffprobe_path.is_file():
            ffprobe_path = Path(shutil.which(ffprobe_name) or ffprobe_name)
        total_duration = max(0.001, probe_duration(str(ffprobe_path), input_video))
    except Exception as exc:
        # Progress reporting must never prevent the actual normalization.
        log(f"⚠️ Hybrid Overlay Input duration probe unavailable; continuing with elapsed-time logs: {exc}")

    started = _time.monotonic()
    last_logged_percent = -5
    last_logged_at = started
    last_out_seconds = 0.0
    log(f"🔧 Hybrid Overlay Input started | encoder={encoder} | input={input_video.name}")
    with tempfile.TemporaryFile(mode="w+t", encoding="utf-8", errors="replace") as err_file:
        proc = subprocess.Popen(
            cmd, stdout=subprocess.PIPE, stderr=err_file,
            text=True, encoding="utf-8", errors="replace", bufsize=1,
        )
        if proc.stdout is not None:
            for raw_line in proc.stdout:
                line = raw_line.strip()
                if "=" not in line:
                    continue
                key, value = line.split("=", 1)
                if key == "out_time_ms":
                    try:
                        last_out_seconds = max(0.0, int(value) / 1_000_000.0)
                    except ValueError:
                        pass
                elif key == "progress":
                    now = _time.monotonic()
                    elapsed = now - started
                    if total_duration > 0:
                        percent = min(100, int(last_out_seconds * 100 / total_duration))
                        if percent >= last_logged_percent + 5 or now - last_logged_at >= 10:
                            speed = last_out_seconds / elapsed if elapsed > 0 else 0.0
                            log(
                                f"🔧 Hybrid Overlay Input progress {percent:3d}% | "
                                f"{last_out_seconds:.1f}/{total_duration:.1f}s | "
                                f"elapsed={elapsed:.0f}s | speed={speed:.2f}x | encoder={encoder}"
                            )
                            last_logged_percent = percent
                            last_logged_at = now
                    elif now - last_logged_at >= 10:
                        log(
                            f"🔧 Hybrid Overlay Input still running | elapsed={elapsed:.0f}s | "
                            f"processed={last_out_seconds:.1f}s | encoder={encoder}"
                        )
                        last_logged_at = now
            proc.stdout.close()
        return_code = proc.wait()
        err_file.seek(0)
        stderr_text = err_file.read()
    elapsed = _time.monotonic() - started
    if return_code == 0:
        log(
            f"✅ Hybrid Overlay Input ended | elapsed={elapsed:.1f}s | "
            f"processed={last_out_seconds:.1f}s | encoder={encoder}"
        )
    else:
        log(f"❌ Hybrid Overlay Input failed | exit={return_code} | elapsed={elapsed:.1f}s | encoder={encoder}")
    if return_code != 0 or not output_video.is_file() or output_video.stat().st_size == 0:
        output_video.unlink(missing_ok=True)
        raise RuntimeError(f"Hybrid compatibility video normalization failed:\n{stderr_text[-4000:]}")
    return output_video


def fit_audio_to_window(ffmpeg: str, ffprobe: str, source: Path, output: Path,
                        target_duration: float) -> float:
    """Fit translated speech to its original window without retiming the picture."""
    target = audio_clock_seconds(max(0.08, float(target_duration)))
    target_samples = int(round(target * 48000))
    current = probe_wav_duration(ffprobe, source)
    if current <= 0.05:
        raise RuntimeError(f"Dub audio duration invalid: {source}")
    factor = current / target
    filters: list[str] = []
    while factor > 2.0:
        filters.append("atempo=2.0")
        factor /= 2.0
    while factor < 0.5:
        filters.append("atempo=0.5")
        factor /= 0.5
    filters += ["aresample=48000", f"atempo={factor:.8f}", f"atrim=end_sample={target_samples}", "apad",
                f"atrim=end_sample={target_samples}", "asetpts=PTS-STARTPTS"]
    cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(source),
           "-af", ",".join(filters), "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(output)]
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0 or not output.is_file():
        output.unlink(missing_ok=True)
        raise RuntimeError(f"Dub audio fitting failed:\n{result.stderr[-3000:]}")
    return probe_wav_duration(ffprobe, output)


def mix_full_movie_dub(ffmpeg: str, ffprobe: str, source_video: Path,
                       timing: list[dict[str, Any]], output: Path,
                       volume_percent: int = 100) -> None:
    """Build a complete timeline audio track without a giant filter graph.

    This compatibility helper mirrors the Full Movie Sync audio behavior: source
    music/effects are retained in gaps and translated speech replaces dialogue
    windows.  Each short part is rendered independently, so older FFmpeg builds
    and Windows command-line limits are both supported.
    """
    if not timing:
        raise ValueError("Full movie dub requires translated segments")
    source_duration = probe_duration(ffprobe, source_video)
    timing = sorted(timing, key=lambda row: float(row.get("source_start", row.get("video_start", 0.0))))
    work_dir = output.parent / (output.stem + "_parts")
    if work_dir.exists():
        shutil.rmtree(work_dir, ignore_errors=True)
    work_dir.mkdir(parents=True, exist_ok=True)
    parts: list[Path] = []
    cursor = 0.0
    index = 0
    try:
        for item in timing:
            start = max(cursor, float(item.get("source_start", item.get("video_start", 0.0))))
            end = min(source_duration, float(item.get("source_end", item.get("video_end", start))))
            if end <= start + 0.01:
                continue
            if start > cursor + 0.01:
                gap = start - cursor
                gap_path = work_dir / f"part_{index:06d}.wav"
                extract_audio_window(ffmpeg, ffprobe, source_video, cursor, gap, gap_path)
                parts.append(gap_path)
                index += 1
            target = audio_clock_seconds(max(0.08, float(item["audio_duration"])))
            fitted = work_dir / f"part_{index:06d}.wav"
            fit_audio_to_window(ffmpeg, ffprobe, Path(item["audio_file"]), fitted, target)
            parts.append(fitted)
            cursor = end
            index += 1
        if cursor < source_duration - 0.01:
            tail = source_duration - cursor
            tail_path = work_dir / f"part_{index:06d}.wav"
            extract_audio_window(ffmpeg, ffprobe, source_video, cursor, tail, tail_path)
            parts.append(tail_path)
        if not parts:
            raise RuntimeError("No valid dialogue windows found for full movie dub")
        concat_audio(ffmpeg, parts, output, work_dir)
        if int(volume_percent) != 100:
            adjusted = work_dir / "adjusted.wav"
            cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(output),
                   "-af", f"volume={max(0.01, int(volume_percent) / 100.0):.3f},alimiter=limit=0.95:level=disabled",
                   "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(adjusted)]
            result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
            if result.returncode != 0 or not adjusted.is_file():
                raise RuntimeError(f"Full movie dubbed-audio volume adjustment failed:\n{result.stderr[-3000:]}")
            adjusted.replace(output)
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)




def render_full_movie_sync(ffmpeg: str, ffprobe: str, source: Path,
                           timing: list[dict[str, Any]], video_output: Path,
                           audio_output: Path, encoder: str = "libx264",
                           quality: str = "1080", log: LogFn = _noop) -> None:
    """Retime speech windows while preserving every non-speech scene.

    This intentionally renders one short video/audio part at a time and then
    concatenates the parts.  It avoids a giant filter graph and therefore works
    with older Windows FFmpeg builds that do not provide
    script-based FFmpeg filter graphs and with long movies whose command line would
    exceed Windows' process-creation limit.
    """
    if not timing:
        raise ValueError("Hybrid Full Movie Sync requires translated segments")
    source_duration = probe_duration(ffprobe, source)
    timing = sorted(timing, key=lambda row: float(row.get("source_start", row.get("video_start", 0.0))))
    total_parts = 0
    count_cursor = 0.0
    for item in timing:
        count_start = max(count_cursor, float(item.get("source_start", item.get("video_start", 0.0))))
        count_end = min(source_duration, float(item.get("source_end", item.get("video_end", count_start))))
        if count_end <= count_start + 0.01:
            continue
        if count_start > count_cursor + 0.01:
            total_parts += 1
        total_parts += 1
        count_cursor = count_end
    if count_cursor < source_duration - 0.01:
        total_parts += 1
    total_parts = max(1, total_parts)
    log(f"🔄 Hybrid render queued: {total_parts} video parts + audio parts")
    work_dir = video_output.parent / (video_output.stem + "_parts")
    if work_dir.exists():
        shutil.rmtree(work_dir, ignore_errors=True)
    work_dir.mkdir(parents=True, exist_ok=True)
    video_parts: list[Path] = []
    audio_parts: list[Path] = []
    cursor_source = 0.0
    part_index = 0
    frames_done = 0
    timeline_target = 0.0

    def run_checked(cmd: list[str], label: str, output: Path) -> None:
        result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if result.returncode != 0 or not output.is_file() or output.stat().st_size == 0:
            output.unlink(missing_ok=True)
            raise RuntimeError(f"Hybrid Full Movie Sync {label} failed:\n{result.stderr[-4000:]}")

    def render_video_segment(start: float, duration: float, target: float, index: int, frame_count: int) -> Path:
        output = work_dir / f"part_{index:06d}_video.mp4"
        source_duration_part = max(0.02, float(duration))
        factor = max(0.01, float(target) / source_duration_part)
        percent = min(100, round(index * 100 / total_parts))
        log(f"🎞️ Hybrid part {index + 1}/{total_parts} ({percent}% complete) — source {start:.2f}s + {duration:.2f}s → {target:.2f}s")
        if abs(factor - 1.0) < 1e-7:
            vf = "setpts=PTS-STARTPTS"
        else:
            # The absolute sample-clock allocator below owns the output length.
            # Do not trim by the floating-point target here: when target*30 is
            # halfway between frame counts, a per-part trim can discard the
            # boundary frame selected by the cumulative CFR clock. Repeating
            # that rounding across thousands of parts causes gradual drift.
            vf = f"setpts={factor:.9f}*(PTS-STARTPTS),setpts=PTS-STARTPTS"
        cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
               "-ss", f"{start:.6f}", "-t", f"{source_duration_part:.6f}", "-i", str(source),
               "-an", "-vf", vf, "-frames:v", str(frame_count),
               *_encoder_args(encoder, quality), "-fps_mode", "cfr", "-r", "30",
               "-video_track_timescale", "30000", "-movflags", "+faststart", str(output)]
        run_checked(cmd, f"video part {index}", output)
        return output

    def render_gap_audio(start: float, duration: float, index: int) -> Path:
        output = work_dir / f"part_{index:06d}_audio.wav"
        cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
               "-ss", f"{start:.6f}", "-t", f"{duration:.6f}", "-i", str(source), "-vn",
               "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(output)]
        run_checked(cmd, f"gap audio part {index}", output)
        return output

    try:
        for item in timing:
            start = max(cursor_source, float(item.get("source_start", item.get("video_start", 0.0))))
            end = min(source_duration, float(item.get("source_end", item.get("video_end", start))))
            if end <= start + 0.01:
                continue
            if start > cursor_source + 0.01:
                gap = start - cursor_source
                gap_target = audio_clock_seconds(gap)
                gap_audio = work_dir / f"part_{part_index:06d}_audio.wav"
                gap_target = extract_audio_window(ffmpeg, ffprobe, source, cursor_source, gap, gap_audio)
                timeline_target += gap_target
                gap_frames, frames_done = next_cumulative_frame_count(
                    timeline_target, frames_done, fps=30, allow_zero=True
                )
                if gap_frames:
                    video_parts.append(render_video_segment(cursor_source, gap, gap_target, part_index, gap_frames))
                else:
                    log(f"⏭️ Hybrid sub-frame gap {gap_target:.4f}s — audio kept, video frame deferred to the next part")
                audio_parts.append(gap_audio)
                part_index += 1
            fitted = work_dir / f"part_{part_index:06d}_audio.wav"
            target = fit_audio_to_window(
                ffmpeg, ffprobe, Path(item["audio_file"]), fitted,
                audio_clock_seconds(max(0.08, float(item["audio_duration"])))
            )
            timeline_target += target
            dialogue_frames, frames_done = next_cumulative_frame_count(timeline_target, frames_done, fps=30)
            video_parts.append(render_video_segment(start, end - start, target, part_index, dialogue_frames))
            audio_parts.append(fitted)
            cursor_source = end
            part_index += 1

        if cursor_source < source_duration - 0.01:
            tail = source_duration - cursor_source
            tail_audio = work_dir / f"part_{part_index:06d}_audio.wav"
            tail_target = extract_audio_window(ffmpeg, ffprobe, source, cursor_source, tail, tail_audio)
            timeline_target += tail_target
            tail_frames, frames_done = next_cumulative_frame_count(timeline_target, frames_done, fps=30)
            video_parts.append(render_video_segment(cursor_source, tail, tail_target, part_index, tail_frames))
            audio_parts.append(tail_audio)
        if not video_parts or not audio_parts:
            raise RuntimeError("No valid speech windows found for Hybrid Full Movie Sync")

        joined_video = work_dir / "joined_video.mp4"
        joined_audio = work_dir / "joined_audio.wav"
        log(f"🔗 Hybrid parts rendered: {len(video_parts)}/{total_parts} — concatenating video and audio...")
        concat_video_parts(ffmpeg, video_parts, joined_video, work_dir)
        concat_audio(ffmpeg, audio_parts, joined_audio, work_dir)
        mux_audio(ffmpeg, joined_video, joined_audio, video_output)
        log("✅ Hybrid Full Movie Sync parts joined successfully")
        extract = subprocess.run(
            [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(video_output),
             "-map", "0:a:0", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(audio_output)],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if extract.returncode != 0 or not audio_output.is_file():
            audio_output.unlink(missing_ok=True)
            raise RuntimeError(f"Hybrid Full Movie Sync audio extraction failed:\n{extract.stderr[-3000:]}")
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)





def _clamp01(value: Any, default: float = 0.0) -> float:
    try:
        return max(0.0, min(1.0, float(value)))
    except Exception:
        return default


def _render_title_png(text: str, output: Path, font_path: str, font_size: int, max_width: int = 1500,
                      scale: float = 1.0) -> Path:
    """Render Myanmar title through shared Python Chromium renderer."""
    import sys
    project_root = Path(__file__).resolve().parents[1]
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))

    try:
        from services.text_overlay_service import make_video_title_png
    except Exception as exc:
        raise RuntimeError(
            f"Myanmar Chromium renderer import failed: services.text_overlay_service ({exc})"
        ) from exc

    text = str(text or "").strip()
    if not text:
        raise ValueError("Empty title")

    cfg = {
        "font_path": str(font_path or ""),
        "font_size": int(font_size),
        "max_width": int(max_width),
    }
    if scale < 0.999:   # 720p / 480p quality: the renderer's own pixel sizes, made for the 1080 frame, shrink too
        cfg.update({"panel_width": round(980 * scale), "video_title_panel_height": round(170 * scale),
                    "min_title_font_size": max(10, round(34 * scale)), "panel_radius": round(30 * scale),
                    "title_horizontal_padding": round(44 * scale), "title_vertical_padding": round(18 * scale),
                    "stroke_px": round(1.6 * scale, 2)})
    try:
        return make_video_title_png(text, output, cfg)
    except Exception as exc:
        raise RuntimeError(f"Myanmar Chromium title render failed: {exc}") from exc


def _render_extra_text_png(
    text: str,
    output: Path,
    font_size: int,
    background_alpha: float = 0.18,
    max_width: int = 1500,
    scale: float = 1.0,
) -> Path:
    """Render the draggable extra-text overlay with Unicode-safe Myanmar shaping.

    Extra text uses the same proven Chromium path as the main title, but keeps
    its own lighter panel, smaller font, and three-line allowance.  This helper
    intentionally lives beside ``_render_title_png`` so the production overlay
    pass cannot reference an editor-only or missing renderer.
    """
    import sys
    project_root = Path(__file__).resolve().parents[1]
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))

    try:
        from services.text_overlay_service import make_video_title_png
    except Exception as exc:
        raise RuntimeError(
            f"Myanmar Chromium renderer import failed: services.text_overlay_service ({exc})"
        ) from exc

    text = str(text or "").strip()
    if not text:
        raise ValueError("Empty extra text")

    k = min(1.0, max(0.2, float(scale)))           # 720p / 480p quality: every pixel size of the panel shrinks
    size = max(round(18 * k), min(int(font_size), 84))
    cfg = {
        "font_size": size,
        "min_title_font_size": max(round(16 * k), min(size, int(round(size * 0.62)))),
        "panel_width": max(round(320 * k), min(int(max_width), 1800)),
        "video_title_panel_height": max(round(110 * k), min(round(360 * k), int(round(size * 4.2)))),
        "max_title_lines": 3,
        "panel_bg_alpha": max(0.0, min(1.0, float(background_alpha))),
        "panel_radius": round(22 * k),
        "title_horizontal_padding": round(34 * k),
        "title_vertical_padding": round(14 * k),
        "stroke_px": round(1.4 * k, 2),
        "font_weight": 700,
    }
    try:
        return make_video_title_png(text, output, cfg)
    except Exception as exc:
        raise RuntimeError(f"Myanmar Chromium extra-text render failed: {exc}") from exc

def _encoder_args(encoder: str, quality: str = "1080") -> list[str]:
    q = video_quality(quality)
    if encoder == "h264_qsv":
        return ["-c:v", "h264_qsv", *_QSV_ARGS[q]]
    if encoder == "h264_nvenc":
        return ["-c:v", "h264_nvenc", *_NVENC_ARGS[q]]
    return ["-c:v", "libx264", *_X264_ARGS[q]]


def apply_production_overlays(
    ffmpeg: str,
    input_video: Path,
    output_video: Path,
    overlays: dict[str, Any] | None,
    encoder: str,
    work_dir: Path,
    log: LogFn = _noop,
    frame_size: tuple[int, int] = (1920, 1080),
    quality: str = "1080",
) -> Path:
    overlays = dict(overlays or {})
    k = quality_scale(quality)                 # text sizes are set on the 1080 frame
    fw, fh = int(frame_size[0]), int(frame_size[1])
    text_width = int(fw * 0.78)  # 1500 px on the 1920 frame
    boxes = [x for x in (overlays.get("blur_boxes") or []) if isinstance(x, dict)]
    title_text = str(overlays.get("title_text") or "").strip()
    # V19: logo overlay is explicitly opt-in. Legacy callers without the flag keep
    # their old behavior; new UI sends logo_enabled on every run.
    logo_enabled = bool(overlays.get("logo_enabled", True))
    logo_path = str(overlays.get("logo_path") or "").strip() if logo_enabled else ""
    logo_file = Path(logo_path) if logo_path else None
    extra_text = str(overlays.get("extra_text") or "").strip()
    subtitle_track = overlays.get("_subtitle_png_track") or {}
    if not boxes and not title_text and not extra_text and not subtitle_track and not (logo_file and logo_file.is_file()):
        return input_video

    # Keep the selected Intel QSV path for both Hybrid rendering and the final
    # production overlay pass. QSV expects NV12 at the encoder boundary; using
    # that format after the software alpha/blur filters avoids a silent pixel
    # conversion path that can drop the composited overlay on Windows.
    overlay_encoder = encoder

    cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(input_video)]
    input_index = 1
    title_file: Path | None = None
    title_idx: int | None = None
    logo_idx: int | None = None
    extra_file: Path | None = None
    extra_idx: int | None = None
    subtitle_idx: int | None = None
    if title_text:
        title_file = _render_title_png(
            title_text, work_dir / "title_overlay.png",
            str(overlays.get("title_font_path") or ""), max(10, round(int(overlays.get("title_font_size", 54)) * k)),
            max_width=text_width, scale=k,
        )
        title_idx = input_index
        cmd += ["-i", str(title_file)]
        input_index += 1
    if logo_file and logo_file.is_file():
        logo_idx = input_index
        cmd += ["-i", str(logo_file)]
        input_index += 1
    if extra_text:
        extra_file = _render_extra_text_png(
            extra_text,
            work_dir / "extra_text_overlay.png",
            max(10, round(int(overlays.get("extra_text_font_size", 42)) * k)),
            0.18,
            max_width=text_width, scale=k,
        )
        extra_idx = input_index
        cmd += ["-i", str(extra_file)]
        input_index += 1

    if subtitle_track:
        subtitle_idx = input_index
        cmd += ["-f", "concat", "-safe", "0", "-i", str(subtitle_track["timeline"])]
        input_index += 1

    graph: list[str] = []
    # Hybrid Full Movie Sync is assembled by concatenating many CFR parts. A
    # few FFmpeg builds preserve a non-zero/edited start PTS from that concat
    # output. Reset the production pass to the same zero-based clock used by
    # the subtitle FFconcat timeline; otherwise timed PNG overlays can land
    # outside the video timeline, making blur and subtitles appear skipped.
    graph.append("[0:v]setpts=PTS-STARTPTS[vbase]")
    current = "[vbase]"
    blur_strength = max(4, min(40, int(overlays.get("blur_strength", 18))))
    for i, b in enumerate(boxes):
        x = min(fw - 8, int(round(_clamp01(b.get("x")) * fw)))
        y = min(fh - 8, int(round(_clamp01(b.get("y")) * fh)))
        w = int(round(_clamp01(b.get("w"), 0.1) * fw))
        h = int(round(_clamp01(b.get("h"), 0.1) * fh))
        w = max(8, min(w, fw - x)); h = max(8, min(h, fh - y))
        # boxblur validates radius against the cropped frame dimensions.
        # For yuv420p, chroma planes are half-size, so clamp each plane's
        # radius independently. Radius must be strictly below half its size.
        luma_limit = max(0, min(w, h) // 2 - 1)
        chroma_limit = max(0, min(w, h) // 4 - 1)
        luma_radius = min(blur_strength, luma_limit)
        chroma_radius = min(blur_strength, chroma_limit)
        base = f"bbase{i}"; crop = f"bcrop{i}"; blur = f"bblur{i}"; out = f"bv{i}"
        graph.append(f"{current}split=2[{base}][{crop}]")
        graph.append(
            f"[{crop}]crop={w}:{h}:{x}:{y},"
            f"boxblur=luma_radius={luma_radius}:luma_power=2:"
            f"chroma_radius={chroma_radius}:chroma_power=1[{blur}]"
        )
        graph.append(f"[{base}][{blur}]overlay={x}:{y}[{out}]")
        current = f"[{out}]"

    if title_idx is not None and title_file is not None:
        pos = overlays.get("title_position") or [0.5, 0.12]
        tx = _clamp01(pos[0] if len(pos) > 0 else 0.5, 0.5)
        ty = _clamp01(pos[1] if len(pos) > 1 else 0.12, 0.12)
        out = "vtitle"
        graph.append(f"{current}[{title_idx}:v]overlay=x='W*{tx:.6f}-w/2':y='H*{ty:.6f}-h/2':eof_action=repeat[{out}]")
        current = f"[{out}]"

    if logo_idx is not None:
        pos = overlays.get("logo_position") or [0.80, 0.06]
        lx = _clamp01(pos[0] if len(pos) > 0 else 0.80, 0.80)
        ly = _clamp01(pos[1] if len(pos) > 1 else 0.06, 0.06)
        lw = max(0.04, min(0.40, float(overlays.get("logo_width_fraction", 0.16))))
        lo = max(0.10, min(1.00, float(overlays.get("logo_opacity", 0.65))))
        graph.append(f"[{logo_idx}:v]scale={max(24, int(round(fw * lw)))}:-1[lg0]")
        if lo < 0.999:
            graph.append(f"[lg0]format=rgba,colorchannelmixer=aa={lo:.3f}[lg]")
        else:
            graph.append(f"[lg0]copy[lg]")
        out = "vlogo"
        graph.append(f"{current}[lg]overlay=x='W*{lx:.6f}':y='H*{ly:.6f}':eof_action=repeat[{out}]")
        current = f"[{out}]"

    if extra_idx is not None and extra_file is not None:
        pos = overlays.get("extra_text_position") or [0.50, 0.84]
        ex = _clamp01(pos[0] if len(pos) > 0 else 0.50, 0.50)
        ey = _clamp01(pos[1] if len(pos) > 1 else 0.84, 0.84)
        eo = max(0.10, min(1.00, float(overlays.get("extra_text_opacity", 0.65))))
        if eo < 0.999:
            graph.append(f"[{extra_idx}:v]format=rgba,colorchannelmixer=aa={eo:.3f}[etxt]")
        else:
            graph.append(f"[{extra_idx}:v]copy[etxt]")
        out = "vextra"
        graph.append(f"{current}[etxt]overlay=x='W*{ex:.6f}-w/2':y='H*{ey:.6f}-h/2':eof_action=repeat[{out}]")
        current = f"[{out}]"

    if subtitle_idx is not None:
        graph.append(f"{current}[{subtitle_idx}:v]overlay=x={subtitle_track['x']}:y={subtitle_track['y']}:"
                     "eof_action=repeat:format=auto[vsubtitle]")
        current = "[vsubtitle]"
    graph.append(f"{current}format={'nv12' if overlay_encoder == 'h264_qsv' else 'yuv420p'}[vout]")
    cmd += ["-filter_complex", ";".join(graph), "-map", "[vout]", "-an"] + _encoder_args(overlay_encoder, quality) + ["-fps_mode", "cfr", "-r", "30", "-video_track_timescale", "30000", "-progress", "pipe:1", "-nostats", "-movflags", "+faststart", str(output_video)]

    # Stream FFmpeg's machine-readable progress so long blur/overlay renders are
    # visible in the app log instead of appearing frozen until subprocess.run ends.
    import tempfile
    import time as _time

    def run_overlay_with_progress(run_cmd: list[str], run_encoder: str) -> tuple[int, str]:
        total_duration = 0.0
        if ffmpeg.lower().endswith("ffmpeg.exe"):
            try:
                ffprobe_path = str(Path(ffmpeg).with_name("ffprobe.exe"))
                total_duration = max(0.001, probe_duration(ffprobe_path, input_video))
            except Exception as exc:
                # Progress reporting must never prevent the actual overlay render.
                log(f"⚠️ Overlay duration probe unavailable; continuing with elapsed-time logs: {exc}")
        started = _time.monotonic()
        last_logged_percent = -5
        last_logged_at = started
        last_out_seconds = 0.0
        log(f"🎨 Overlay render started | encoder={run_encoder} | filters={len(graph)} | size={fw}x{fh} | input={input_video.name}")
        with tempfile.TemporaryFile(mode="w+t", encoding="utf-8", errors="replace") as err_file:
            proc = subprocess.Popen(
                run_cmd, stdout=subprocess.PIPE, stderr=err_file,
                text=True, encoding="utf-8", errors="replace", bufsize=1,
            )
            if proc.stdout is not None:
                for raw_line in proc.stdout:
                    line = raw_line.strip()
                    if "=" not in line:
                        continue
                    key, value = line.split("=", 1)
                    if key == "out_time_ms":
                        try:
                            last_out_seconds = max(0.0, int(value) / 1_000_000.0)
                        except ValueError:
                            pass
                    elif key == "progress":
                        now = _time.monotonic()
                        elapsed = now - started
                        if total_duration > 0:
                            percent = min(100, int(last_out_seconds * 100 / total_duration))
                            if percent >= last_logged_percent + 5 or now - last_logged_at >= 10:
                                speed = last_out_seconds / elapsed if elapsed > 0 else 0.0
                                log(f"🎨 Overlay progress {percent:3d}% | {last_out_seconds:.1f}/{total_duration:.1f}s | elapsed={elapsed:.0f}s | speed={speed:.2f}x | encoder={run_encoder}")
                                last_logged_percent = percent
                                last_logged_at = now
                        elif now - last_logged_at >= 10:
                            log(f"🎨 Overlay still running | elapsed={elapsed:.0f}s | processed={last_out_seconds:.1f}s | encoder={run_encoder}")
                            last_logged_at = now
                proc.stdout.close()
            return_code = proc.wait()
            err_file.seek(0)
            stderr_text = err_file.read()
        elapsed = _time.monotonic() - started
        if return_code == 0:
            log(f"✅ Overlay render process ended | elapsed={elapsed:.1f}s | processed={last_out_seconds:.1f}s | encoder={run_encoder}")
        else:
            log(f"❌ Overlay render process failed | exit={return_code} | elapsed={elapsed:.1f}s | encoder={run_encoder}")
        return return_code, stderr_text

    return_code, stderr_text = run_overlay_with_progress(cmd, overlay_encoder)
    if return_code != 0 and overlay_encoder in _HARDWARE_ENCODERS:
        log(f"⚠️ Overlay {overlay_encoder} failed — libx264 CPU fallback")
        cmd2 = cmd[:]
        # Rebuild tail safely rather than trying to mutate codec options in-place.
        map_pos = cmd2.index("-map")
        prefix = cmd2[:map_pos] + ["-map", "[vout]", "-an"]
        cmd2 = prefix + _encoder_args("libx264", quality) + ["-fps_mode", "cfr", "-r", "30", "-video_track_timescale", "30000", "-progress", "pipe:1", "-nostats", "-movflags", "+faststart", str(output_video)]
        return_code, stderr_text = run_overlay_with_progress(cmd2, "libx264")
    if return_code != 0 or not output_video.is_file() or output_video.stat().st_size < 5000:
        raise RuntimeError("Production overlay render failed: " + stderr_text[-3000:])
    log(f"🎨 Overlay output ready | {output_video.name} | {output_video.stat().st_size / (1024 * 1024):.1f} MiB")
    return output_video


@dataclass
class PipelinePaths:
    root: Path
    tts_parts: Path
    video_parts: Path
    work: Path
    checkpoint: Path
    voice: Path
    synced_video_noaudio: Path
    decorated_video_noaudio: Path
    plan: Path
    final: Path


def make_paths(job_dir: Path) -> PipelinePaths:
    root = job_dir / "edge_tts_smart_sync"
    tts = root / "tts_parts"
    video = root / "video_parts"
    work = root / "work"
    for p in (root, tts, video, work):
        p.mkdir(parents=True, exist_ok=True)
    return PipelinePaths(
        root=root,
        tts_parts=tts,
        video_parts=video,
        work=work,
        checkpoint=root / "checkpoint.json",
        voice=root / "voice_edge_tts.wav",
        synced_video_noaudio=work / "video_synced_noaudio.mp4",
        decorated_video_noaudio=work / "video_synced_decorated_noaudio.mp4",
        plan=root / "smart_sync_plan_edge_tts.json",
        final=root / "final_edge_tts_smart_sync.mp4",
    )


class EdgeSmartSync:
    def __init__(
        self,
        *,
        job_dir: str = "",
        source_path: str | None = None,
        plan_path: str | None = None,
        voice: str,
        edge_tts_rate: str = "+0%",
        edge_tts_pitch: str = "+0Hz",
        ffmpeg_path: str | None = None,
        ffprobe_path: str | None = None,
        max_video_speed: float = 1.25,
        max_video_slow: float = 1.35,
        mirror_video: bool = True,
        zoom_factor: float = 1.05,
        smooth_freeze_fallback: bool = False,
        max_freeze_hold: float = 0.75,
        render_final_video: bool = True,
        output_ratio: str = "16:9",
        frame_fill: str = "blur",
        video_quality: str = "1080",
        full_movie_dub: bool = False,
        hybrid_overlay_mode: str = "auto",
        overlays: dict[str, Any] | None = None,
        log: LogFn = _noop,
        progress: Callable[[int, int, str], None] | None = None,
        should_stop: Callable[[], bool] | None = None,
    ) -> None:
        self.job_dir = Path(job_dir).resolve()
        self.source_path = Path(source_path).resolve() if source_path else (self.job_dir / "source.mp4")
        self.plan_path = Path(plan_path).resolve() if plan_path else (self.job_dir / "smart_sync_plan.json")
        self.voice = voice
        self.edge_tts_rate = str(edge_tts_rate or "+0%")
        self.edge_tts_pitch = str(edge_tts_pitch or "+0Hz")
        self.ffmpeg = resolve_binary(ffmpeg_path, "ffmpeg", [r"C:\ffmpeg\bin\ffmpeg.exe"])
        self.ffprobe = resolve_binary(ffprobe_path, "ffprobe", [r"C:\ffmpeg\bin\ffprobe.exe"])
        # Kept for backward config compatibility; exact Recap-style sync does
        # not clamp segment speed/slow when Auto Freeze is OFF.
        self.max_video_speed = max(1.0, float(max_video_speed))
        self.max_video_slow = max(1.0, float(max_video_slow))
        self.mirror_video = bool(mirror_video)
        self.zoom_factor = max(1.0, min(float(zoom_factor), 1.25))
        self.output_ratio = output_ratio if output_ratio in OUTPUT_RATIOS else "16:9"
        self.frame_fill = frame_fill if frame_fill in FRAME_FILLS else "blur"
        self.video_quality = globals()["video_quality"](video_quality)
        self.full_movie_dub = bool(full_movie_dub)
        mode = str(hybrid_overlay_mode or "auto").lower().strip()
        self.hybrid_overlay_mode = mode if mode in {"auto", "standard", "compatibility"} else "auto"
        self.smooth_freeze_fallback = bool(smooth_freeze_fallback)
        self.max_freeze_hold = max(0.15, min(float(max_freeze_hold), 1.50))
        self.render_final_video = bool(render_final_video)
        # Short pauses: see trim_edge_silence. Set by render_worker from the UI box.
        self.short_pauses = False
        self.overlays = dict(overlays or {})
        self.log = log
        self.progress = progress or (lambda a, b, c: None)
        self.should_stop = should_stop or (lambda: False)

    def _checkpoint_load(self, paths: PipelinePaths) -> dict[str, Any]:
        if paths.checkpoint.is_file():
            try:
                data = load_json(paths.checkpoint)
                if isinstance(data, dict):
                    return data
            except Exception:
                pass
        return {"version": 1, "audio": {}, "video": {}}

    def _log_sync_check(self, paths: "PipelinePaths", segments: list[dict[str, Any]], checkpoint: dict[str, Any]) -> None:
        """Automatic, language-independent sync report written to the run log.

        Narration is the clock; every video part is frame-locked to it. So if the
        concatenated picture and the narration track have the same length, every
        segment starts on its own narration line. Speed-capped/trimmed segments are
        listed only for information: trimming shortens footage, not the timeline.
        """
        try:
            video_len = probe_duration(self.ffprobe, paths.synced_video_noaudio)
            audio_len = probe_wav_duration(self.ffprobe, paths.voice)
            diff = video_len - audio_len
            trimmed = 0
            for seg in segments:
                sync = ((checkpoint.get("video") or {}).get(segment_basename(seg)) or {}).get("sync") or {}
                if float(sync.get("applied_factor", 0.0) or 0.0) > float(sync.get("desired_factor", 0.0) or 0.0) + 1e-6:
                    trimmed += 1
            # One 30 fps frame is the maximum acceptable total mux timeline error.
            status = "✅ SYNC OK" if abs(diff) <= (1.0 / 30.0 + 1.0 / 48000.0) else "⚠️ SYNC DRIFT"
            self.log(
                f"{status}: picture={video_len:.2f}s · narration={audio_len:.2f}s · diff={diff:+.3f}s "
                f"| {len(segments)} segments, {trimmed} speed-capped ({self.max_video_speed:g}x) + footage trimmed"
            )
        except Exception as exc:
            self.log(f"⚠️ Sync check skipped: {exc}")

    def run(self) -> dict[str, Any]:
        source = self.source_path
        plan_file = self.plan_path
        if not source.is_file():
            raise FileNotFoundError(f"Source video မတွေ့ပါ: {source}")
        if not plan_file.is_file():
            raise FileNotFoundError(f"smart_sync_plan.json မတွေ့ပါ: {plan_file}")

        plan = load_json(plan_file)
        segments = normalize_segments(plan)
        paths = make_paths(self.job_dir)
        checkpoint = self._checkpoint_load(paths)
        checkpoint.setdefault("audio", {})
        checkpoint.setdefault("video", {})
        provider = "gemini" if self.voice.startswith("gemini:") else "edge_tts"    # gemini_tts.py: one narrator
        tts_label = "Gemini TTS" if provider == "gemini" else "Edge TTS"
        checkpoint["engine"] = provider
        checkpoint["voice"] = self.voice

        self.log(f"📁 Job: {self.job_dir}")
        self.log(f"🧩 Timestamp segments: {len(segments)}")
        self.log(f"🎙️ TTS: {tts_label} | Voice: {self.voice}"
                 + (" · one narrator for the whole video" if provider == "gemini" else ""))
        if self.full_movie_dub:
            self.log("🎞️ Full Movie Dub: original picture timeline preserved; Myanmar dialogue is placed at source timestamps")
        else:
            self.log(f"🎞️ Smart Sync: Exact Recap timing — distributed freeze fallback={'ON' if self.smooth_freeze_fallback else 'OFF'}")
        try:
            source_w, source_h = probe_video_size(self.ffprobe, source)
        except Exception as exc:  # only the frame shape depends on it: Original falls back to 16:9
            source_w, source_h = 0, 0
            self.log(f"⚠️ Video size not readable ({exc}); Original ratio falls back to 16:9")
        layout = frame_layout(self.output_ratio, self.frame_fill, source_w, source_h,
                              canvas=output_canvas(self.output_ratio, source_w, source_h, self.video_quality))
        self.log(f"🪞 Mirror={'ON' if self.mirror_video else 'OFF'} | Ratio={layout['ratio']} "
                 f"{layout['cw']}x{layout['ch']} ({layout['fill']}) from {source_w}x{source_h} | Zoom={self.zoom_factor:.3f}x"
                 f" | Quality={self.video_quality}p")

        if provider == "gemini":
            from gemini_tts import GeminiTTSEngine
            engine = GeminiTTSEngine(ffmpeg=self.ffmpeg, work_dir=paths.work / "gemini_tts_temp",
                                     rate=self.edge_tts_rate, env_file=getattr(self, "gemini_env_path", ""),
                                     direction=getattr(self, "gemini_direction", ""), log=self.log)
            fingerprint_voice = engine.fingerprint(self.voice)
        else:
            engine = EdgeTTSEngine(ffmpeg=self.ffmpeg, work_dir=paths.work / "edge_tts_temp",
                                   rate=self.edge_tts_rate, pitch=self.edge_tts_pitch, log=self.log)
            fingerprint_voice = self.voice + "|edge-tts-v1|pron-v2|rate=" + self.edge_tts_rate + "|pitch=" + self.edge_tts_pitch
        checkpoint["tts_provider"] = provider

        from parallel_pipeline import run_ordered_pipeline
        checkpoint_lock = threading.Lock()
        timing: list[dict[str, Any]] = []
        audio_parts: list[Path] = []
        producer_state = {"cursor": 0.0, "source_cursor": 0.0, "tts_total": 0.0, "frames_done": 0}
        short_pauses = bool(self.short_pauses)
        tts_total = 0.0
        encoders = ffmpeg_encoders(self.ffmpeg) if self.render_final_video else set()
        # Prefer Intel QSV on the verified UHD 630, then NVIDIA NVENC, then CPU.
        preferred = next((name for name in ("h264_qsv", "h264_nvenc", "libx264") if name in encoders), "libx264")
        remembered = str(checkpoint.get("selected_encoder") or "")
        encoder = remembered if remembered in {"h264_qsv", "h264_nvenc", "libx264"} and remembered in encoders else preferred
        if self.render_final_video:
            self.log(f"🎛️ Video encoder selected: {encoder}")

        def produce_audio(seg: dict[str, Any]) -> dict[str, Any]:
            """Produce one deterministic narration clip and its frame-locked timing."""
            idx = int(seg["segment_id"])
            if self.should_stop():
                raise InterruptedError("STOP requested — လက်ရှိပြီးထားတာတွေ checkpoint ထဲသိမ်းထားပါတယ်။")
            base = segment_basename(seg)
            dst = paths.tts_parts / f"{base}.wav"
            fp = segment_fingerprint(seg, fingerprint_voice)
            with checkpoint_lock:
                rec = dict(checkpoint["audio"].get(base, {}))
            reusable = rec.get("fingerprint") == fp and dst.is_file() and dst.stat().st_size > 1000
            if reusable:
                duration = probe_wav_duration(self.ffprobe, dst)
                self.log(f"♻️ [{idx}/{len(segments)}] {base}.wav reuse ({duration:.2f}s)")
            else:
                self.progress(idx - 1, len(segments), f"{tts_label} {idx}/{len(segments)}")
                self.log(f"🗣️ [{idx}/{len(segments)}] {base} generate via {tts_label}")
                speak = normalize_grade_pronunciation(spoken_text(seg["narration"]))
                try:
                    try:
                        produced = engine.generate_channel99_voice(speak, self.voice)
                    except Exception as first:
                        plain = without_english(speak)
                        if provider == "gemini" or is_edge_refused(first) or plain == speak or not any(ch.isalpha() for ch in plain):
                            raise
                        self.log(f"⚠️ [{idx}/{len(segments)}] no audio — trying again without the English words (Edit Text can rewrite the line)")
                        produced = engine.generate_channel99_voice(plain, self.voice)
                    if not produced or not Path(produced).is_file():
                        raise RuntimeError("TTS output path မရပါ။")
                except Exception as exc:
                    if is_edge_refused(exc):
                        raise RuntimeError(f"Edge TTS stopped at line {idx}/{len(segments)}.\n\n{exc}") from exc
                    if provider == "gemini":
                        raise RuntimeError(f"Gemini TTS stopped at line {idx}/{len(segments)} ({base}).\n\n{exc}") from exc
                    raise RuntimeError(f"Edge TTS FAILED at segment {idx} ({base}): {exc}\n\nText: {seg['narration'][:200]}") from exc
                produced_path = Path(produced).resolve()
                shutil.copy2(produced_path, dst)
                if provider == "edge_tts":
                    produced_path.unlink(missing_ok=True)
                duration = probe_wav_duration(self.ffprobe, dst)
                if duration <= 0.05:
                    raise RuntimeError(f"Generated audio duration invalid: {dst}")
                with checkpoint_lock:
                    checkpoint["audio"][base] = {
                        "fingerprint": fp, "file": str(dst), "duration": round(duration, 3),
                        "video_start": seg["video_start"], "video_end": seg["video_end"],
                        "text": seg["narration"],
                    }
                    atomic_write_json(paths.checkpoint, checkpoint)
                self.log(f"✅ {base}.wav = {duration:.2f}s")
            producer_state["tts_total"] += duration
            part = dst
            if short_pauses:
                window = float(seg["video_end"]) - float(seg["video_start"])
                part, duration = trim_edge_silence(
                    dst, paths.tts_parts.parent / "tts_parts_short" / dst.name,
                    min_duration=window / self.max_video_speed,
                )
            if self.full_movie_dub:
                speech_start = max(0.0, float(seg.get("speech_start", seg["video_start"])))
                speech_end = max(speech_start + 0.08, float(seg.get("speech_end", seg["video_end"])))
                gap = max(0.0, speech_start - float(producer_state["source_cursor"]))
                start_time = float(producer_state["cursor"]) + gap
                end_time = start_time + duration
                producer_state["source_cursor"] = speech_end
                producer_state["cursor"] = end_time
                frame_count = 0
            else:
                start_time = producer_state["cursor"]
                end_time = start_time + duration
                producer_state["cursor"] = end_time
                frame_count, producer_state["frames_done"] = next_cumulative_frame_count(
                    end_time, int(producer_state["frames_done"]), fps=30
                )
            item = {
                "segment_id": seg["segment_id"], "source_index": seg["source_index"],
                "video_start": seg["video_start"], "video_end": seg["video_end"],
                "source_start": float(seg.get("speech_start", seg["video_start"])),
                "source_end": float(seg.get("speech_end", seg["video_end"])),
                # Keep sub-millisecond precision in the absolute timeline. The
                # WAV sample count is the clock; rounding each segment to 3 decimals
                # can otherwise throw away measurable time across thousands of lines.
                "audio_start": round(start_time, 6), "audio_end": round(end_time, 6),
                "audio_duration": float(duration), "text": seg["narration"],
                "audio_file": str(part),
            }
            self.progress(idx, len(segments), f"Audio {idx}/{len(segments)}")
            return {"index": idx, "seg": seg, "item": item, "base": base, "dst": None, "frame_count": frame_count}

        def consume_video(payload: dict[str, Any]) -> dict[str, Any]:
            """Render one ready audio segment while the producer makes the next one."""
            seg = payload["seg"]
            item = payload["item"]
            idx = int(payload["index"])
            base = payload["base"]
            dst = paths.video_parts / f"{base}.mp4"
            target = float(item["audio_duration"])
            frame_count = int(payload["frame_count"])
            vfp_raw = json.dumps({
                "frame_count": frame_count, "source": str(source.resolve()),
                "source_mtime": source.stat().st_mtime_ns,
                "start": seg["video_start"], "end": seg["video_end"], "target": target,
                "sync_mode": "hybrid_recap_distributed_freeze_cfr30_v2",
                "video_fps": 30, "video_track_timescale": 30000,
                "max_speed": self.max_video_speed, "max_slow": self.max_video_slow,
                "smooth_freeze": self.smooth_freeze_fallback, "max_freeze_hold": self.max_freeze_hold,
                "mirror": self.mirror_video, "zoom": self.zoom_factor, "encoder": encoder,
                "frame": [layout["ratio"], layout["fill"], layout["cw"], layout["ch"]],
                **({"quality": self.video_quality} if self.video_quality != "1080" else {}),
            }, sort_keys=True).encode()
            vfp = hashlib.sha256(vfp_raw).hexdigest()
            with checkpoint_lock:
                rec = dict(checkpoint["video"].get(base, {}))
            reusable = rec.get("fingerprint") == vfp and dst.is_file() and dst.stat().st_size > 5000
            if reusable:
                self.log(f"♻️ VIDEO [{idx}/{len(segments)}] {base}.mp4 reuse")
                metrics = rec.get("sync") or {}
            else:
                self.progress(idx - 1, len(segments), f"Smart Sync video {idx}/{len(segments)}")
                self.log(
                    f"🎞️ VIDEO [{idx}/{len(segments)}] {base} → {target:.2f}s | "
                    f"encoder={encoder} | timeout={_render_timeout_seconds(target, encoder):.0f}s"
                )
                actual_encoder = encoder
                try:
                    metrics = render_video_part(
                        self.ffmpeg, source, dst, seg, target, actual_encoder,
                        self.mirror_video, self.zoom_factor, self.max_video_speed, self.max_video_slow,
                        self.smooth_freeze_fallback, self.max_freeze_hold,
                        frame_count=frame_count, layout=layout, quality=self.video_quality,
                        timeout_seconds=_render_timeout_seconds(target, actual_encoder),
                    )
                except Exception as render_error:
                    if encoder in _HARDWARE_ENCODERS:
                        self.log(
                            f"⚠️ {encoder} render မအောင်မြင်ပါ ({str(render_error)[:240]}) — "
                            f"libx264 CPU fallback စမယ် | timeout={_render_timeout_seconds(target, 'libx264'):.0f}s"
                        )
                        actual_encoder = "libx264"
                        metrics = render_video_part(
                            self.ffmpeg, source, dst, seg, target, actual_encoder,
                            self.mirror_video, self.zoom_factor, self.max_video_speed, self.max_video_slow,
                            self.smooth_freeze_fallback, self.max_freeze_hold,
                            frame_count=frame_count, layout=layout, quality=self.video_quality,
                            timeout_seconds=_render_timeout_seconds(target, actual_encoder),
                        )
                        vfp_raw = vfp_raw.replace(f'"encoder": "{encoder}"'.encode(), f'"encoder": "{actual_encoder}"'.encode())
                        vfp = hashlib.sha256(vfp_raw).hexdigest()
                    else:
                        raise
                if metrics.get("hybrid_used", 0.0) >= 0.5:
                    self.log(f"   ↳ Hybrid: slow {metrics['applied_factor']:.3f}x + {int(metrics.get('freeze_count', 0))} short holds ({metrics.get('freeze_duration', 0.0):.2f}s total)")
                with checkpoint_lock:
                    checkpoint["video"][base] = {
                        "fingerprint": vfp, "file": str(dst), "target_duration": round(target, 3),
                        "encoder": actual_encoder, "sync": {k: round(v, 6) for k, v in metrics.items()},
                    }
                    atomic_write_json(paths.checkpoint, checkpoint)
            self.progress(idx, len(segments), f"Video {idx}/{len(segments)}")
            payload["dst"] = str(dst)
            return payload

        if self.render_final_video and not self.full_movie_dub:
            pipeline_consumer = consume_video
        else:
            pipeline_consumer = lambda payload: payload
        pipeline_results = run_ordered_pipeline(
            segments,
            produce=produce_audio,
            consume=pipeline_consumer,
            max_pending=2,
            should_stop=self.should_stop,
        )
        timing = [result["item"] for result in pipeline_results]
        audio_parts = [Path(item["audio_file"]) for item in timing]
        tts_total = float(producer_state["tts_total"])
        cursor = float(producer_state["cursor"])
        if short_pauses:
            self.log(f"✂️ Short pauses: Edge TTS silence trimmed · voice {tts_total / 60:.1f} → {cursor / 60:.1f} min (~0.25 s between lines; picture never cut for it)")
        if self.full_movie_dub:
            self.log("🔗 Hybrid Full Movie Sync — retiming dialogue windows only; preserving all other scenes...")
            render_full_movie_sync(
                self.ffmpeg, self.ffprobe, source, timing, paths.synced_video_noaudio,
                paths.voice, encoder=encoder, quality=self.video_quality,
                log=self.log,
            )
        else:
            self.log("🔗 Timestamp audio parts concat...")
            concat_audio(self.ffmpeg, audio_parts, paths.voice, paths.work)
        final_audio_duration = probe_wav_duration(self.ffprobe, paths.voice)
        self.log(f"✅ {paths.voice.name} = {final_audio_duration:.2f}s")
        sync_segments = [
            {"video_start": item["video_start"], "video_end": item["video_end"],
             "audio_start": item["audio_start"], "audio_end": item["audio_end"]}
            for item in timing
        ]
        out_plan = dict(plan)
        out_plan["segments"] = [dict(seg) for seg in plan.get("segments", [])]
        out_plan["tts_provider"] = provider
        out_plan["tts_voice"] = self.voice
        out_plan["actual_audio_duration"] = round(final_audio_duration, 3)
        out_plan["tts_timing_segments"] = timing
        out_plan["sync_segments"] = sync_segments
        out_plan["subtitle_segments"] = [{"start": item["audio_start"], "end": item["audio_end"], "text": item["text"]} for item in timing]
        out_plan["production_overlays"] = self.overlays
        atomic_write_json(paths.plan, out_plan)
        if not self.render_final_video:
            self.log("✅ Audio + Smart Sync plan READY (final video render skipped).")
            return {"audio": str(paths.voice), "plan": str(paths.plan), "final": None, "segments": len(timing)}
        if self.full_movie_dub:
            video_for_mux = paths.synced_video_noaudio
            self.log("🎬 Original movie scenes preserved — only dialogue windows were speed/slow adjusted")
        else:
            video_parts = [Path(result["dst"]) for result in pipeline_results]
            self.log("🔗 Smart Sync video parts concat...")
            concat_video_parts(self.ffmpeg, video_parts, paths.synced_video_noaudio, paths.work)
            self._log_sync_check(paths, segments, checkpoint)
            video_for_mux = paths.synced_video_noaudio
        render_overlays = dict(self.overlays)
        subtitle_style = render_overlays.get("subtitles") or {}
        if subtitle_style.get("enabled", False):
            from subtitle_png import prepare
            self.log("📝 Narration subtitles — Chromium PNG rendering")
            from subtitle_png import scaled
            track = prepare(out_plan["subtitle_segments"], scaled(subtitle_style, quality_scale(self.video_quality)),
                            (layout["cw"], layout["ch"]),
                            paths.work / "subtitle_png", final_audio_duration, should_stop=self.should_stop, log=self.log)
            render_overlays["_subtitle_png_track"] = track
            out_plan["subtitle_cues"] = [{k: c[k] for k in ("start", "end", "text")} for c in track["cues"]]
            out_plan["subtitle_srt"] = track["srt"]
            atomic_write_json(paths.plan, out_plan)
        if render_overlays.get("_subtitle_png_track") or self.overlays.get("blur_boxes") or str(self.overlays.get("title_text") or "").strip() or str(self.overlays.get("logo_path") or "").strip() or str(self.overlays.get("extra_text") or "").strip():
            requested_mode = self.hybrid_overlay_mode
            overlay_mode = ("compatibility" if self.full_movie_dub else "standard") if requested_mode == "auto" else requested_mode
            self.log(f"🎨 Production overlay pass — mode={overlay_mode} | Blur / Title PNG / Logo...")
            overlay_input = paths.synced_video_noaudio
            if self.full_movie_dub:
                overlay_input = normalize_hybrid_overlay_input(
                    self.ffmpeg, overlay_input, paths.work / "hybrid_overlay_cfr30.mp4",
                    encoder, self.video_quality, self.log, layout=layout,
                    mirror_video=self.mirror_video, zoom_factor=self.zoom_factor,
                )
            video_for_mux = apply_production_overlays(
                self.ffmpeg, overlay_input, paths.decorated_video_noaudio,
                render_overlays, encoder, paths.work, self.log, frame_size=(layout["cw"], layout["ch"]),
                quality=self.video_quality,
            )
        # Pre-mux gate: do not let -shortest silently hide a long-video timing error.
        pre_mux_video = probe_duration(self.ffprobe, video_for_mux)
        pre_mux_audio = probe_wav_duration(self.ffprobe, paths.voice)
        mux_audio_path = paths.voice
        frame_clock_adjustment = (2.0 / 30.0) + (1.0 / 48000.0)
        if abs(pre_mux_video - pre_mux_audio) > (1.0 / 30.0 + 1.0 / 48000.0):
            # A production overlay may add one extra CFR frame while converting
            # the already frame-locked video. Normalize only this small,
            # bounded quantization error; never mask genuine long-video drift.
            mux_audio_path, old_audio, aligned_audio = align_audio_to_video_clock(
                self.ffmpeg, self.ffprobe, paths.voice,
                paths.work / "voice_frame_aligned.wav", pre_mux_video,
                max_adjustment=frame_clock_adjustment,
            )
            pre_mux_audio = aligned_audio
            self.log(
                f"🧭 Frame-clock audio alignment: {old_audio:.6f}s → {aligned_audio:.6f}s "
                f"for picture={pre_mux_video:.6f}s"
            )
        pre_diff = assert_duration_sync(
            pre_mux_video, pre_mux_audio, tolerance=(1.0 / 30.0 + 1.0 / 48000.0),
            stage="Pre-mux 30fps timeline",
        )
        self.log(
            f"🧪 PRE-MUX SYNC PASS: picture={pre_mux_video:.6f}s · "
            f"narration={pre_mux_audio:.6f}s · diff={pre_diff:+.6f}s"
        )
        self.log(f"🎧 {tts_label} audio mux...")
        volume_percent = int(getattr(self, "voice_volume_percent", 100) or 100)
        if volume_percent != 100:
            self.log(f"🔊 Voice volume {volume_percent}% applied at final mux (limiter on)")
        mux_audio(self.ffmpeg, video_for_mux, mux_audio_path, paths.final, volume_percent)
        try:
            stream_durations = probe_stream_durations(self.ffprobe, paths.final)
            final_diff = assert_duration_sync(
                stream_durations["video"], stream_durations["audio"],
                tolerance=(1.0 / 30.0 + 1024.0 / 48000.0 + 0.005),
                stage="Final MP4 stream audit",
            )
        except Exception:
            paths.final.unlink(missing_ok=True)
            raise
        final_duration = probe_duration(self.ffprobe, paths.final)
        self.log(
            f"✅ FINAL A/V AUDIT PASS: video={stream_durations['video']:.6f}s · "
            f"audio={stream_durations['audio']:.6f}s · diff={final_diff:+.6f}s"
        )
        self.log(f"✅ FINAL READY: {paths.final}")
        self.log(f"⏱️ Final duration: {final_duration:.2f}s")
        srt = ""
        try:
            from subtitle_png import upload_srt
            srt = str(upload_srt(paths.final, out_plan["subtitle_segments"], out_plan.get("subtitle_srt")))
            self.log(f"📝 SRT for upload: {srt}")
        except Exception as exc:  # the video itself is finished
            self.log(f"⚠️ SRT for upload not written: {exc}")
        return {
            "audio": str(paths.voice),
            "plan": str(paths.plan),
            "final": str(paths.final),
            "srt": srt,
            "segments": len(timing),
            "duration": final_duration,
        }

"""Hybrid timing, ordered FFmpeg joins and speed-independent subtitle caching."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import core
import subtitle_png


class HybridTests(unittest.TestCase):
    def test_every_cut_at_multiple_rates(self):
        for rate in (0.8, 1.0, 1.2, 1.24):
            rows = [dict(source_start=i * 4, source_end=i * 4 + (3.988 if i % 2 else 3.8),
                         audio_duration=(4.123 + i % 7 / 10) / rate, audio_file="speech.wav")
                    for i in range(3200)]
            parts = core._hybrid_plan(rows, 12800)
            self.assertEqual(len(rows), 3200)
            samples = frames = n = 0
            for part in parts:
                if part.voice:
                    self.assertEqual(rows[n]["audio_start"], samples / 48000)
                    self.assertEqual(rows[n]["audio_end"], (samples + part.samples) / 48000)
                    n += 1
                frames += part.frames
                samples += part.samples
                self.assertLessEqual(abs(frames * 1600 - samples), 800)
            self.assertGreater(samples / 48000, 10800)
            self.assertTrue(any(not p.frames and not p.voice for p in parts))

    def test_cached_cards_retime_without_browser(self):
        with tempfile.TemporaryDirectory() as td, mock.patch.object(subtitle_png, "myanmar_fonts", return_value={}):
            folder = Path(td)
            rows = [dict(start=1, end=3, text="one two")]
            def prepare():
                return subtitle_png.prepare(rows, {}, (640, 360), folder, 6, log=lambda _: None)
            with mock.patch.object(subtitle_png.Renderer, "cards", return_value=["one", "two"]), \
                 mock.patch.object(subtitle_png.Renderer, "_open_browser", autospec=True) as launch:
                page = mock.Mock()
                page.screenshot.side_effect = lambda **kw: Path(kw["path"]).write_bytes(b"png")
                launch.side_effect = lambda renderer: setattr(renderer, "page", page)
                first = prepare()
            rows[0]["end"] = 5
            with mock.patch.object(subtitle_png.Renderer, "_open_browser", side_effect=AssertionError):
                second = prepare()
            self.assertEqual(first["cues"][0]["png"], second["cues"][0]["png"])
            self.assertEqual(second["cues"][1]["start"], 3)
            self.assertEqual(second["cues"][1]["end"], 5)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
    def test_parallel_cuts_and_direct_pcm(self):
        with tempfile.TemporaryDirectory() as td, mock.patch.dict(os.environ, RECAP_HYBRID_WORKERS="2"):
            root = Path(td)
            source, picture, voice = root/"src.mp4", root/"video.mp4", root/"audio.wav"
            subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i",
                            "color=black:s=160x90:r=24:d=3,drawbox=color=white:t=fill:enable='between(t,1,1.99)',"
                            "noise=alls=22:allf=t:all_seed=123",
                            "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo:d=3",
                            "-c:v", "libx264", "-c:a", "aac", str(source)], check=True)
            rows = []
            for i, count in enumerate([19003, 31227, 20111]):
                path = root / f"line{i}.wav"
                with wave.open(str(path), "wb") as w:
                    w.setparams((1, 2, 24000, 0, "NONE", ""))
                    w.writeframes((1000 + 3000 * i).to_bytes(2, "little") * count)
                rows.append(dict(source_start=i, source_end=i+1, audio_file=str(path),
                                 audio_duration=count/24000))
            with mock.patch.object(core, "mux_audio", side_effect=AssertionError):
                frames = core.render_full_movie_sync("ffmpeg", "ffprobe", source, rows, picture, voice)
            pixels = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(picture), "-vf",
                                              "scale=1:1,format=gray", "-f", "rawvideo", "-"])
            self.assertEqual(len(pixels), round(rows[-1]["audio_end"] * 30))
            white = [i for i, p in enumerate(pixels) if p > 128]
            self.assertEqual(white[0], round(rows[1]["audio_start"] * 30))
            self.assertEqual(white[-1] + 1, round(rows[1]["audio_end"] * 30))
            with wave.open(str(voice), "rb") as reader:
                self.assertEqual(reader.getnframes(), 2 * (19003 + 31227 + 20111))
                levels = []
                for item in rows:
                    reader.setpos(round(item["audio_start"] * 48000) + 500)
                    levels.append(int.from_bytes(reader.readframes(1)[:2], "little", signed=True))
                self.assertTrue(0 < levels[0] < levels[1] < levels[2])

            # A new canvas and a timed overlay must not move any of the cuts.
            from PIL import Image
            blank, card = root/"blank.png", root/"card.png"
            Image.new("RGBA", (32, 16)).save(blank)
            Image.new("RGBA", (32, 16), "red").save(card)
            track = subtitle_png.write_timeline(
                [dict(start=rows[1]["audio_start"], end=rows[1]["audio_end"], png=card)],
                blank, root/"track.ffconcat", rows[-1]["audio_end"])
            visual, _ = core._visual_filters(True, 1.05, core.frame_layout(
                "1:1", "blur", 160, 90, canvas=(256, 256)))
            decorated = core.apply_production_overlays(
                "ffmpeg", picture, root/"decorated.mp4",
                {"_subtitle_png_track": {"timeline": track, "x": 180, "y": 210},
                 "blur_boxes": [{"x": .1, "y": .1, "w": .2, "h": .2}]},
                "libx264", root, frame_size=(256, 256), hybrid_visual=visual, hybrid_frames=frames)
            self.assertEqual(core.probe_video_size("ffprobe", decorated), (256, 256))
            red = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(decorated), "-vf",
                                           "crop=16:8:186:214,scale=1:1,format=rgb24", "-f", "rawvideo", "-"])
            self.assertEqual(len(red), len(pixels) * 3)
            red_frames = [i for i in range(len(pixels)) if red[3*i] > red[3*i+1] + 100]
            self.assertAlmostEqual(red_frames[0], white[0], delta=1)
            self.assertAlmostEqual(red_frames[-1], white[-1], delta=1)
            final = root/"final.mp4"
            core.mux_audio("ffmpeg", decorated, voice, final, 120)
            streams = core.probe_stream_durations("ffprobe", final)
            self.assertAlmostEqual(streams["video"], frames / 30, places=5)
            self.assertAlmostEqual(streams["video"], streams["audio"], delta=1/30 + 1024/48000)

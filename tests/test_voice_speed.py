from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app"
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))

import core
from controller import _format_edge_rate, _parse_edge_rate_percent


class VoiceSpeedTests(unittest.TestCase):
    def test_speed_control_formats_and_clamps_edge_rate(self):
        self.assertEqual(_format_edge_rate(15), "+15%")
        self.assertEqual(_format_edge_rate(-10), "-10%")
        self.assertEqual(_format_edge_rate(999), "+100%")
        self.assertEqual(_format_edge_rate(-999), "-50%")
        self.assertEqual(_parse_edge_rate_percent("+15%"), 15)
        self.assertEqual(_parse_edge_rate_percent("-10%"), -10)

    def test_speed_change_invalidates_cached_tts_fingerprint(self):
        segment = {
            "video_start": 4.0,
            "video_end": 7.0,
            "narration": "မြန်မာစာကြောင်း စမ်းသပ်ချက်",
        }
        normal = core.segment_fingerprint(segment, "my-MM-Thiha|rate=+0%|pitch=+0Hz")
        faster = core.segment_fingerprint(segment, "my-MM-Thiha|rate=+15%|pitch=+0Hz")
        slower = core.segment_fingerprint(segment, "my-MM-Thiha|rate=-10%|pitch=+0Hz")
        self.assertNotEqual(normal, faster)
        self.assertNotEqual(normal, slower)
        self.assertNotEqual(faster, slower)

    def test_subtitle_text_matches_effective_tts_text(self):
        source = "ဇာတ်ကောင် (Character) က A အဆင့် ရရှိသည်။"
        self.assertEqual(
            core.narrator_spoken_text(source),
            "ဇာတ်ကောင် (Character) က အေ အဆင့် ရရှိသည်။",
        )

    def test_hybrid_mode_keeps_narrator_natural_and_retimes_picture(self):
        source = Path("app/core.py").read_text(encoding="utf-8")
        self.assertIn("natural narrator", source)
        self.assertNotIn("fit narrator", source)

    def _render_graph_for_target(self, target: float) -> str:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            video_output = root / "video.mp4"
            audio_output = root / "audio.wav"
            tts = root / "tts.wav"
            tts.write_bytes(b"tts")
            calls = []

            def fake_run(cmd, **_kwargs):
                calls.append(cmd)
                if "-filter_complex_script" in cmd:
                    calls.append(Path(cmd[cmd.index("-filter_complex_script") + 1]).read_text(encoding="utf-8"))
                Path(cmd[-1]).write_bytes(b"rendered")
                return SimpleNamespace(returncode=0, stderr="", stdout="")

            timing = [{
                "source_start": 2.0,
                "source_end": 5.0,
                "audio_duration": target,
                "audio_file": str(tts),
            }]
            with mock.patch.object(core, "probe_duration", return_value=10.0), mock.patch.object(
                core.subprocess, "run", side_effect=fake_run
            ):
                core.render_full_movie_sync(
                    "ffmpeg", "ffprobe", root / "source.mp4", timing,
                    video_output, audio_output,
                )
            return calls[2]

    def test_faster_voice_retimes_video_and_original_audio_together(self):
        graph = self._render_graph_for_target(1.5)
        self.assertIn("setpts=0.500000000*(PTS-STARTPTS)", graph)
        self.assertNotIn("atempo=2.00000000", graph)
        self.assertIn("trim=start=0.000000:end=2.000000", graph)
        self.assertIn("anullsrc=r=48000:cl=stereo", graph)

    def test_slower_voice_retimes_video_and_original_audio_together(self):
        graph = self._render_graph_for_target(4.5)
        self.assertIn("setpts=1.500000000*(PTS-STARTPTS)", graph)
        self.assertNotIn("atempo=0.66666667", graph)
        self.assertIn("trim=start=0.000000:end=2.000000", graph)
        self.assertIn("anullsrc=r=48000:cl=stereo", graph)

    def test_full_movie_voice_fit_keeps_original_window_duration(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "tts.wav"
            output = root / "window.wav"
            source.write_bytes(b"tts")
            calls = []

            def fake_run(cmd, **_kwargs):
                calls.append(cmd)
                Path(cmd[-1]).write_bytes(b"fitted")
                return SimpleNamespace(returncode=0, stderr="", stdout="")

            with mock.patch.object(core, "probe_wav_duration", side_effect=[6.0, 3.0]), \
                 mock.patch.object(core.subprocess, "run", side_effect=fake_run):
                duration = core.fit_audio_to_window("ffmpeg", "ffprobe", source, output, 3.0)

            self.assertEqual(duration, 3.0)
            self.assertIn("atempo=2.00000000", calls[0][calls[0].index("-af") + 1])
            self.assertIn("atrim=duration=3.000000", calls[0][calls[0].index("-af") + 1])

    def test_source_window_narrator_fit_preserves_pitch(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "tts.wav"
            output = root / "window.wav"
            source.write_bytes(b"tts")
            calls = []

            def fake_run(cmd, **_kwargs):
                calls.append(cmd)
                Path(cmd[-1]).write_bytes(b"fitted")
                return SimpleNamespace(returncode=0, stderr="", stdout="")

            with mock.patch.object(core, "probe_wav_duration", side_effect=[6.0, 3.0]), \
                 mock.patch.object(core.subprocess, "run", side_effect=fake_run):
                duration = core.fit_narrator_to_source_window("ffmpeg", "ffprobe", source, output, 3.0)

            self.assertEqual(duration, 3.0)
            af = calls[0][calls[0].index("-af") + 1]
            self.assertIn("rubberband=tempo=2.00000000:pitch=1:formant=preserved", af)
            self.assertIn("atrim=duration=3.000000", af)

    def test_source_window_fit_falls_back_without_rubberband(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "tts.wav"
            output = root / "window.wav"
            source.write_bytes(b"tts")
            failed = SimpleNamespace(returncode=1, stderr="No such filter: rubberband", stdout="")
            with mock.patch.object(core, "probe_wav_duration", return_value=6.0), \
                 mock.patch.object(core.subprocess, "run", return_value=failed), \
                 mock.patch.object(core, "fit_audio_to_window", return_value=3.0) as fallback:
                duration = core.fit_narrator_to_source_window("ffmpeg", "ffprobe", source, output, 3.0)

            self.assertEqual(duration, 3.0)
            fallback.assert_called_once_with("ffmpeg", "ffprobe", source, output, 3.0)


if __name__ == "__main__":
    unittest.main()

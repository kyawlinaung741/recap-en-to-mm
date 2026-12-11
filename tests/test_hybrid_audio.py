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


class HybridAudioTests(unittest.TestCase):
    def test_atempo_filters_stay_within_ffmpeg_limits(self):
        fast = core._atempo_filters_for_duration(12.0, 1.0)
        slow = core._atempo_filters_for_duration(1.0, 12.0)
        self.assertEqual(fast[:3], ["atempo=2.0"] * 3)
        self.assertEqual(slow[:3], ["atempo=0.5"] * 3)
        self.assertTrue(fast[-1].startswith("atempo="))
        self.assertTrue(slow[-1].startswith("atempo="))

    def test_hybrid_render_ducks_original_audio_in_dialogue_window(self):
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
                "source_end": 4.0,
                "audio_duration": 3.0,
                "audio_start": 2.0,
                "audio_end": 5.0,
                "audio_file": str(tts),
            }]
            with mock.patch.object(core, "probe_duration", return_value=8.0), mock.patch.object(
                core.subprocess, "run", side_effect=fake_run
            ):
                core.render_full_movie_sync(
                    "ffmpeg", "ffprobe", root / "source.mp4", timing,
                    video_output, audio_output,
                    original_audio_duck_percent=18,
                    bgm_volume_percent=40,
                )

            graph = calls[2]
            self.assertIn("anullsrc=r=48000:cl=stereo", graph)
            self.assertIn("volume=0.400", graph)
            self.assertIn("volume=1.000", graph)
            self.assertIn("alimiter=limit=0.92", graph)
            self.assertTrue(video_output.is_file())
            self.assertTrue(audio_output.is_file())

    def test_hybrid_render_can_keep_previous_mute_behavior(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            video_output = root / "video.mp4"
            audio_output = root / "audio.wav"
            tts = root / "tts.wav"
            tts.write_bytes(b"tts")

            def fake_run(cmd, **_kwargs):
                if "-filter_complex_script" in cmd:
                    fake_run.graph = Path(cmd[cmd.index("-filter_complex_script") + 1]).read_text(encoding="utf-8")
                Path(cmd[-1]).write_bytes(b"rendered")
                return SimpleNamespace(returncode=0, stderr="", stdout="")

            timing = [{
                "source_start": 0.0,
                "source_end": 2.0,
                "audio_duration": 2.0,
                "audio_start": 0.0,
                "audio_end": 2.0,
                "audio_file": str(tts),
            }]
            with mock.patch.object(core, "probe_duration", return_value=2.0), mock.patch.object(
                core.subprocess, "run", side_effect=fake_run
            ) as run:
                core.render_full_movie_sync(
                    "ffmpeg", "ffprobe", root / "source.mp4", timing,
                    video_output, audio_output,
                )

            graph = fake_run.graph
            self.assertIn("anullsrc", graph)

    def test_hybrid_render_applies_selected_canvas_before_overlays(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            video_output = root / "video.mp4"
            audio_output = root / "audio.wav"
            tts = root / "tts.wav"
            tts.write_bytes(b"tts")

            def fake_run(cmd, **_kwargs):
                if "-filter_complex_script" in cmd:
                    fake_run.graph = Path(cmd[cmd.index("-filter_complex_script") + 1]).read_text(encoding="utf-8")
                Path(cmd[-1]).write_bytes(b"rendered")
                return SimpleNamespace(returncode=0, stderr="", stdout="")

            timing = [{"source_start": 0.0, "source_end": 2.0,
                       "audio_duration": 2.0, "audio_start": 0.0,
                       "audio_file": str(tts)}]
            layout = core.frame_layout("9:16", "blur", 1920, 1080, canvas=(1080, 1920))
            with mock.patch.object(core, "probe_duration", return_value=2.0), mock.patch.object(
                core.subprocess, "run", side_effect=fake_run
            ):
                core.render_full_movie_sync(
                    "ffmpeg", "ffprobe", root / "source.mp4", timing,
                    video_output, audio_output, layout=layout,
                    mirror_video=False, zoom_factor=1.0,
                )

            self.assertIn("concat=n=1:v=1:a=0[vhybrid]", fake_run.graph)
            self.assertIn("[vhybrid]split=2", fake_run.graph)
            self.assertIn("scale=1080:1920", fake_run.graph)

    def test_final_mux_keeps_video_clock_instead_of_shortest_truncation(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            output = root / "final.mp4"
            calls = []

            def fake_run(cmd, **_kwargs):
                calls.append(cmd)
                output.write_bytes(b"muxed")
                return SimpleNamespace(returncode=0, stderr="", stdout="")

            with mock.patch.object(core.subprocess, "run", side_effect=fake_run):
                core.mux_audio("ffmpeg", root / "video.mp4", root / "audio.wav", output)

            self.assertNotIn("-shortest", calls[0])

    def test_old_ffmpeg_filter_script_error_uses_per_part_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            video_output = root / "video.mp4"
            audio_output = root / "audio.wav"
            tts = root / "tts.wav"
            tts.write_bytes(b"tts")
            calls = []

            def fake_run(cmd, **_kwargs):
                calls.append(cmd)
                if "-filter_complex_script" not in cmd:
                    Path(cmd[-1]).write_bytes(b"stub")
                    return SimpleNamespace(returncode=0, stderr="", stdout="")
                return SimpleNamespace(
                    returncode=1,
                    stderr="Unrecognized option 'filter_complex_script'",
                    stdout="",
                )

            timing = [{"source_start": 0.0, "source_end": 1.0,
                       "audio_duration": 1.0, "audio_file": str(tts)}]
            with mock.patch.object(core, "probe_duration", return_value=1.0), mock.patch.object(
                core.subprocess, "run", side_effect=fake_run
            ), mock.patch.object(core, "_render_hybrid_parts_fallback") as fallback:
                core.render_full_movie_sync(
                    "ffmpeg", "ffprobe", root / "source.mp4", timing,
                    video_output, audio_output,
                )
            fallback.assert_called_once()
            unsupported = next(cmd for cmd in calls if "-filter_complex_script" in cmd)
            self.assertIn("-filter_complex_script", unsupported)

    def test_fallback_aligns_mixed_audio_to_cfr_video_duration(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "source.mp4"
            video_output = root / "video.mp4"
            audio_output = root / "audio.wav"
            tts = root / "tts.wav"
            source.write_bytes(b"source")
            tts.write_bytes(b"tts")
            calls = []

            def fake_run(cmd, **_kwargs):
                calls.append(cmd)
                Path(cmd[-1]).write_bytes(b"rendered")
                return SimpleNamespace(returncode=0, stderr="", stdout="")

            def fake_concat(_ffmpeg, _parts, output, _work):
                output.write_bytes(b"concat")

            timing = [{"source_start": 0.0, "source_end": 1.0,
                       "audio_duration": 1.5, "audio_start": 0.0,
                       "audio_file": str(tts)}]
            with mock.patch.object(core, "probe_duration", side_effect=[10.0, 3.0]), \
                 mock.patch.object(core.subprocess, "run", side_effect=fake_run), \
                 mock.patch.object(core, "concat_video_parts", side_effect=fake_concat), \
                 mock.patch.object(core, "concat_audio", side_effect=fake_concat), \
                 mock.patch.object(core, "_build_hybrid_tts_timeline", side_effect=fake_concat):
                core._render_hybrid_parts_fallback(
                    "ffmpeg", "ffprobe", source, timing, video_output, audio_output,
                    "libx264", "1080", True, 18,
                )

            alignment = calls[-1]
            self.assertIn("apad,atrim=duration=3.000000,asetpts=PTS-STARTPTS", alignment)
            self.assertTrue(audio_output.is_file())


if __name__ == "__main__":
    unittest.main()

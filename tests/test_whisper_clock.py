"""Source timestamp discontinuities, legacy job reuse and narrator onset."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
sys.path.insert(0, str(ROOT / "recap_runtime" / "services"))
import core
import recap_planner as planner
import whisper_service


def write_wave(path, samples):
    with wave.open(str(path), "wb") as out:
        out.setparams((1, 2, 16000, 0, "NONE", ""))
        out.writeframes(samples)


class ClockTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.job = Path(tmp.name)
        self.source = self.job / "source.mp4"

    @unittest.skipUnless(shutil.which("ffmpeg"), "needs FFmpeg")
    def test_source_start_gap_and_cache(self):
        source = self.job / "gap.mkv"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=32x32:r=10:d=2",
                        "-f", "lavfi", "-i", "sine=sample_rate=16000:duration=1.2",
                        "-af", "asetpts=PTS+0.2/TB+gte(T\\,0.5)*0.3/TB",
                        "-c:v", "ffv1", "-c:a", "pcm_s16le", str(source)], check=True)
        old = self.job / "_whisper_audio_16k.wav"
        write_wave(old, bytes(64000))
        # A cached transcript of this source heard the tone without either gap.
        plan = dict(source_duration=2, translation_rules={"timestamp_authority": "local-whisper"},
                    segments=[dict(gemini_start=0.1, gemini_end=0.8)])
        repaired = planner.align_cached_whisper_plan(plan, source, print, lambda: False)
        self.assertEqual(repaired["segments"][0]["gemini_start"], 0.3)
        self.assertEqual(repaired["segments"][0]["gemini_end"], 1.3)
        args = ("ffmpeg", source, self.job, 2.0, lambda _: None)
        audio = planner._prepare_whisper_audio(*args)
        self.assertNotEqual(audio, old)
        with wave.open(str(audio), "rb") as wav:
            self.assertEqual(wav.getparams()[:4], (1, 2, 16000, 32000))
            for t, active in [(0.1, False), (0.3, True), (0.8, False), (1.1, True), (1.9, False)]:
                wav.setpos(round(t * 16000))
                self.assertEqual(any(wav.readframes(400)), active)
        with mock.patch.object(planner.subprocess, "run") as run:
            self.assertEqual(planner._prepare_whisper_audio(*args), audio)
            run.assert_not_called()
        audio.write_bytes(b"truncated")
        self.assertEqual(planner._prepare_whisper_audio(*args), audio)
        self.assertGreater(audio.stat().st_size, 64000)

    def test_chunk_offsets_follow_samples_for_words_and_segments(self):
        def split(cmd, **kwargs):
            for i, n in enumerate([960512, 959744, 8000]):
                write_wave(cmd[-1] % i, bytes(2 * n))
            return subprocess.CompletedProcess(cmd, 0)

        svc = whisper_service.WhisperTimestampService()
        segment = dict(start=0, end=0.4, words=[dict(start=0.1, end=0.3)])
        with mock.patch.dict(os.environ, WHISPER_CHUNK_SECONDS="60", WHISPER_CHUNK_THRESHOLD_SECONDS="60"), \
             mock.patch.object(shutil, "which", return_value="ffmpeg"), \
             mock.patch.object(subprocess, "run", side_effect=split), \
             mock.patch.object(svc, "_transcribe_faster", return_value={"segments": [segment]}):
            result = svc._transcribe_faster_chunked("test", media_duration=121)
        rows = result["segments"]
        self.assertEqual([s["start"] for s in rows], [0, 60.032, 120.016])
        self.assertEqual([s["words"][0]["end"] for s in rows], [0.3, 60.332, 120.316])

    def test_cached_plan_corrected_once_without_changing_edits(self):
        rows = [dict(gemini_start=t, gemini_end=t+1, narration="edited", video_start=30, video_end=30)
                for t in (2, 12, 18, 30.5)]
        plan = dict(source_duration=30, translation_rules={"timestamp_authority": "local-whisper"},
                    segments=rows)
        args = (self.source, print, lambda: False)
        with mock.patch.object(planner, "_legacy_audio_clock",
                               return_value=[(0, 0), (10, -0.5), (16, -2)]) as clock:
            updated = planner.align_cached_whisper_plan(plan, *args)
            self.assertIs(planner.align_cached_whisper_plan(updated, *args), updated)
            external = {"segments": rows}
            self.assertIs(planner.align_cached_whisper_plan(external, *args), external)
            clock.assert_called_once()
        self.assertEqual(rows[-1]["gemini_start"], 30.5)
        valid = core.normalize_segments(updated)
        self.assertEqual([s["speech_start"] for s in valid], [2, 11.5, 16, 28.5])
        self.assertEqual(valid[-1]["narration"], "edited")
        self.assertEqual(valid[-1]["video_end"], 30)
        self.assertEqual(valid[-1]["video_start"], valid[-2]["video_end"])

    def test_hybrid_reuses_old_audio_and_removes_only_the_requested_silence(self):
        self.source.touch()
        plan = dict(source_duration=6, translation_rules={"timestamp_authority": "local-whisper"},
                    segments=[dict(gemini_start=t, gemini_end=t+1, video_start=t-1, video_end=t+2,
                                   narration="မြန်မာ") for t in (1, 4)])
        core.atomic_write_json(self.job / "smart_sync_plan.json", plan)
        paths = core.make_paths(self.job)
        voice = "my-MM-ThihaNeural"
        fingerprint = voice + "|edge-tts-v1|rate=+24%|pitch=+0Hz"
        checkpoint = {}
        raw = bytes(6400) + b"\x00\x40" * 16000 + bytes(19200)
        for seg in core.normalize_segments(plan):
            base = core.segment_basename(seg)
            checkpoint[base] = {"fingerprint": core.segment_fingerprint(seg, fingerprint)}
            write_wave(paths.tts_parts / (base + ".wav"), raw)
        core.atomic_write_json(paths.checkpoint, {"audio": checkpoint})
        runner = core.EdgeSmartSync(job_dir=str(self.job), voice=voice, edge_tts_rate="+24%",
                                    render_final_video=False, full_movie_dub=True,
                                    ffmpeg_path=sys.executable, ffprobe_path=sys.executable)

        def render(_ff, _fp, _src, timing, _video, audio, **kwargs):
            core._hybrid_plan(timing, 6)
            write_wave(audio, bytes(32000))
            return 30

        for short, duration in [(False, 1.62), (True, 1.22)]:
            runner.short_pauses = short
            with mock.patch.object(planner, "_legacy_audio_clock", return_value=[(0, 0), (2, -0.5)]), \
                 mock.patch.object(core, "probe_video_size", return_value=(100, 100)), \
                 mock.patch.object(core, "EdgeTTSEngine") as engine, \
                 mock.patch.object(core, "render_full_movie_sync", side_effect=render):
                runner.run()
                engine.return_value.generate_channel99_voice.assert_not_called()
            rows = json.loads(paths.plan.read_text(encoding="utf-8"))["tts_timing_segments"]
            self.assertEqual(rows[1]["source_start"], 3.5)
            self.assertAlmostEqual(rows[1]["audio_duration"], duration)
            with wave.open(rows[1]["audio_file"], "rb") as wav:
                self.assertFalse(any(wav.readframes(320)))
                self.assertTrue(any(wav.readframes(1)))

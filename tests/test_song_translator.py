import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

APP = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP))
import song_translator_worker as song


def rows():
    return [{"id": i, "start": i - 1., "end": float(i), "original": f"Original {i}",
             "translation": "", "flags": []} for i in (1, 2)]


class SongTests(unittest.TestCase):
    def test_invalid_ids_rejected_without_partial_mutation(self):
        data = rows()
        for invalid in ([{"id": 1, "translation": "စာ"}],
                        [{"id": 1, "translation": "စာ"}, {"id": 1, "translation": "စာ"}],
                        [{"id": True, "translation": "စာ"}, {"id": 2, "translation": "စာ"}]):
            with self.assertRaises(ValueError):
                song.apply_translation(data, {"lines": invalid})
            self.assertTrue(all(not row["translation"] for row in data))

    def test_translation_preserves_time_and_original(self):
        data = rows()
        original = [(r["start"], r["end"], r["original"]) for r in data]
        song.apply_translation(data, {"lines": [{"id": 2, "translation": "English"},
                                                {"id": 1, "translation": "မျှော်လင့်ချက်", "uncertain": True}]})
        self.assertEqual(original, [(r["start"], r["end"], r["original"]) for r in data])
        self.assertIn("AI uncertain", data[0]["flags"])
        self.assertIn("Check Myanmar text", data[1]["flags"])

    def test_srt_skips_empty_and_keeps_time(self):
        data = rows()
        data[1]["translation"] = "စာ"
        self.assertEqual(song.export_srt(data), "1\n00:00:01,000 --> 00:00:02,000\nစာ\n")

    def test_translation_pipeline(self):
        data = rows()
        client = Mock()
        client.ask.side_effect = [{"context": "Hope"},
                                  {"lines": [{"id": 1, "translation": "စာ"}]},
                                  {"lines": [{"id": 1, "translation": "စာ"}, {"id": 2, "translation": "မျှော်လင့်ချက်"}]}]
        checkpoint = Mock()
        self.assertEqual(song.translate_rows(data, client, "Natural", Mock(), checkpoint), "Hope")
        self.assertEqual(checkpoint.call_count, 2)
        self.assertEqual(data[1]["translation"], "မျှော်လင့်ချက်")

    def test_context_metadata_optional_and_preserves_translation(self):
        data = rows()
        client = Mock()
        client.ask.side_effect = [{"context": "A new beginning", "mood": "Reflective", "theme": "Hope"},
                                  {"lines": [{"id": 1, "translation": "စာ"}, {"id": 2, "translation": "မျှော်လင့်ချက်"}]}]
        details = Mock()
        self.assertEqual(song.translate_rows(data, client, "Natural", Mock(), Mock(), details), "A new beginning")
        details.assert_called_once_with({"mood": "Reflective", "theme": "Hope"})
        self.assertEqual(data[1]["translation"], "မျှော်လင့်ချက်")

    def test_ollama_requires_local_installed_model(self):
        session = Mock()
        session.get.return_value.json.return_value = {"models": [{"name": "qwen:8b"}, {"name": "foo:cloud"}]}
        with patch.dict(sys.modules, {"requests": SimpleNamespace(Session=lambda: session)}):
            with self.assertRaisesRegex(RuntimeError, "not installed"):
                song.Translator({"engine": "Ollama", "model": "missing"})
            with self.assertRaisesRegex(RuntimeError, "not installed"):
                song.Translator({"engine": "Ollama", "model": "foo:cloud"})
            t = song.Translator({"engine": "Ollama", "model": "qwen:8b"})
            session.post.return_value.json.return_value = {"message": {"content": '{"context":"ok"}'}}
            self.assertEqual(t.ask("test"), {"context": "ok"})
            self.assertEqual(session.post.call_args.args[0], "http://127.0.0.1:11434/api/chat")
            self.assertEqual(session.post.call_args.kwargs["json"]["keep_alive"], 0)
            self.assertFalse(session.trust_env)

    def test_song_asr_does_not_use_speech_vad_or_change_timestamps(self):
        seg = SimpleNamespace(start=.5, end=1.5, text="User text", avg_logprob=-1.2,
                              no_speech_prob=.1, compression_ratio=1.1)
        svc = Mock()
        model = svc._model
        model.transcribe.return_value = (iter([seg]), SimpleNamespace(language="en"))
        with patch("recap_runtime.services.whisper_service.WhisperTimestampService", return_value=svc):
            result, language = song.transcribe_song("local.wav", "medium", "auto", "CPU", 2)
        self.assertEqual(language, "en")
        self.assertFalse(model.transcribe.call_args.kwargs["vad_filter"])
        self.assertEqual((result[0]["start"], result[0]["end"]), (.5, 1.5))
        self.assertIn("Low ASR confidence", result[0]["flags"])
        self.assertIsNone(svc._model)

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg missing")
    def test_audio_extraction_and_waveform(self):
        with tempfile.TemporaryDirectory() as tmp:
            original = Path(tmp) / "silent.wav"
            output = Path(tmp) / "converted.wav"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
                            "-t", "1", str(original)], check=True)
            song.extract_audio("ffmpeg", original, output)
            duration, peaks = song.waveform(output)
            self.assertAlmostEqual(duration, 1., places=2)
            self.assertTrue(peaks)
            self.assertEqual(max(peaks), 0.)


if __name__ == "__main__":
    unittest.main()


class EditableTimeTests(unittest.TestCase):
    def test_parse_time(self):
        self.assertAlmostEqual(song.parse_time("00:41.200"), 41.2)
        self.assertAlmostEqual(song.parse_time("01:02:03,500"), 3723.5)
        for invalid in ("", "00:61", "-1:02", "01:99:00", "NaN:00"):
            with self.assertRaises(ValueError):
                song.parse_time(invalid)

    def test_optional_romanization(self):
        data = rows()
        song.apply_translation(data, {"lines": [
            {"id": 1, "translation": "မင်္ဂလာပါ", "romanization": "mingalaba"},
            {"id": 2, "translation": "စာ"}]})
        self.assertEqual(data[0]["romanization"], "mingalaba")
        self.assertNotIn("romanization", data[1])

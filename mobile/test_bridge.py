import base64
import hashlib
from http.client import HTTPSConnection
import json
from pathlib import Path
import ssl
import subprocess
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import bridge


class Tests(unittest.TestCase):
    def test_options(self):
        for bad in [{"seconds": 0}, {"quality": "bad"}, {"voice": "../file"}]:
            with self.assertRaises(ValueError):
                bridge.settings(bad)
        self.assertEqual(bridge.settings({"pitch": -5})["edge_tts_pitch"], "-5Hz")

    def test_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = bridge.Studio()
            s.folder = Path(tmp)
            s.options = bridge.settings({"review": True})
            plan = s.folder / "plan.json"
            plan.write_text(json.dumps(dict(segments=[{}, dict(narration="old", video_start=0, video_end=3)])))
            with patch.object(s, "worker", return_value={"plan_path": str(plan)}):
                s.run()
            self.assertEqual(s.state, "review")
            s.action(dict(op="edit", index=0, job=s.folder.name, text="အသစ်"))
            self.assertEqual(json.loads(plan.read_text(encoding="utf8"))["segments"][1]["translation"], "အသစ်")
            with patch.object(s, "worker", return_value={"final": str(plan), "result": {"audio": str(plan)}}) as worker:
                s.run()
                self.assertEqual(worker.call_args.args[0], "render")
                self.assertEqual(s.state, "done")

    def test_smart_sync_from_cached_voice(self):
        import core
        with tempfile.TemporaryDirectory() as tmp:
            s = bridge.Studio()
            s.folder = Path(tmp).resolve()
            s.plan = s.folder / "plan.json"
            s.options = bridge.settings({"quality":"480"})
            plan = dict(segments=[dict(narration="မင်္ဂလာပါ။", video_start=0, video_end=3)])
            s.plan.write_text(json.dumps(plan), encoding="utf8")
            subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "color=blue:size=640x360:rate=30",
                            "-t", "3", "-c:v", "libx264", str(s.folder/"source.mp4")], check=True)
            seg = core.normalize_segments(plan)[0]
            base = core.segment_basename(seg)
            paths = core.make_paths(s.folder)
            subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=440",
                            "-t", "2.7", "-ar", "24000", str(paths.tts_parts / (base+".wav"))], check=True)
            fp = core.segment_fingerprint(seg, s.options["voice"]+"|edge-tts-v1|rate=+0%|pitch=+0Hz")
            paths.checkpoint.write_text(json.dumps({"audio":{base:{"fingerprint":fp}}}))
            s.run()
            self.assertEqual(s.state, "done")
            self.assertEqual({p.suffix for p in s.files}, {".mp4",".wav",".srt"})
            self.assertAlmostEqual(core.probe_duration("ffprobe", paths.final),2.7,delta=.15)

    def test_https_split(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(bridge, "ROOT", Path(tmp)), bridge.server("127.0.0.1", 0) as http:
            threading.Thread(target=http.serve_forever, daemon=True).start()
            self.addCleanup(http.shutdown)
            def request(path, body=None, auth=True):
                c = HTTPSConnection(*http.server_address, timeout=15, context=ssl._create_unverified_context())
                c.connect()
                self.assertEqual(hashlib.sha256(c.sock.getpeercert(True)).hexdigest()[:32], http.pin)
                headers = {"X-Options": base64.b64encode(b'{"mode":"split","seconds":5,"quality":"480","smart":false}')}
                if auth:
                    headers["Authorization"] = "Bearer " + http.token
                c.request("POST" if body else "GET", path, body, headers)
                r = c.getresponse()
                data = r.read()
                c.close()
                self.assertEqual(r.status, 200 if auth else 403)
                return data
            request("/status", auth=False)
            src = Path(tmp) / "clip.mp4"
            subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "color=blue:size=320x180:rate=15",
                            "-f", "lavfi", "-i", "sine=frequency=440", "-t", "8", "-c:v", "libx264", str(src)], check=True)
            request("/upload", src.read_bytes())
            for _ in range(100):
                status = json.loads(request("/status"))
                if status["state"] != "running":
                    break
                time.sleep(.2)
            self.assertEqual(status["state"], "done", status)
            self.assertEqual(len(status["files"]), 2)
            for i in range(2):
                data = request(f"/files/{status['job']}/{i}")
                self.assertEqual(data[4:8], b"ftyp")


if __name__ == "__main__":
    unittest.main()

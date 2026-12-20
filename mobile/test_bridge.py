import base64
import io
from PIL import Image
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

    def test_networks(self):
        for ip in ["192.168.0.9","10.0.0.2","172.16.1.1","100.64.0.1","100.127.255.254"]:
            self.assertTrue(bridge.allowed(ip))
        for ip in ["0.0.0.0","::","127.0.0.1","100.128.0.1","100.63.255.255","8.8.8.8"]:
            self.assertFalse(bridge.allowed(ip))

    def test_layout(self):
        data = dict(boxes=[[0,.5,.25,.3],[.6,.1,.4,.5]], titlePos=[.2,.6], logoSize=22,
                    splitPos=[.35,.66],partPos=[.4,.8],subPos=[.3,.7],extraAlpha=55)
        o=bridge.settings(data)
        self.assertEqual(o["overlays"]["subtitles"]["position"],[.3,.7])
        self.assertEqual(o["overlays"]["extra_text_opacity"],.55)
        self.assertEqual(o["split_layout"]["text_pos"],[.35,.66])
        self.assertEqual(o["split_layout"]["label_pos"],[.4,.8])
        self.assertEqual(o["overlays"]["blur_boxes"][1]["w"],.4)
        for bad in [dict(boxes=[[0,.8,1,.4]]),dict(logoID="../"),dict(titlePos=[2,0]),dict(subPos=[float("nan"),0])]:
            with self.assertRaises(ValueError):
                bridge.settings(bad)

    def test_queue(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(bridge,"ROOT",Path(tmp)):
            batch=bridge.Batch()
            started,release=threading.Event(),threading.Event()
            calls=[]
            def process(job):
                calls.append(job.name)
                if job.name=="A":
                    started.set()
                    release.wait(4)
                    return None
                return [job.folder/"source.mp4"]
            def enqueue(n):
                return batch.upload(io.BytesIO(b"0000ftyp0000"),12,dict(name=n))["job"]
            with patch.object(bridge.Studio,"process",process):
                a=enqueue("A")
                self.assertTrue(started.wait(2))
                b=enqueue("B")
                c=enqueue("C")
                self.assertEqual(batch.status(b)["state"],"queued")
                batch.get(b).action(dict(job=b,op="stop"))
                batch.get(b).action(dict(job=b,op="resume"))
                release.set()
                for i in range(100):
                    if batch.status(b)["state"]=="done":break
                    time.sleep(.02)
                self.assertEqual(calls,["A","C","B"])
                self.assertEqual(batch.status(a)["state"],"review")
                self.assertEqual(batch.status(c)["state"],"done")
            batch.close()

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
            with patch.object(bridge,"ROOT",s.folder):
                png=io.BytesIO()
                Image.new("RGB",(60,50),"red").save(png,"PNG")
                key=bridge.save_logo(dict(png=base64.b64encode(png.getvalue())))["id"]
                s.options=bridge.settings(dict(quality="480",logo=True,logoID=key,logoPos=[.2,.3],
                                               logoAlpha=100,logoSize=20,boxes=[[0,.5,.3,.4],[.9,.8,.03,.05]],strength=40))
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
            sample=subprocess.check_output(["ffmpeg","-v","error","-ss","1","-i",str(paths.final),
                "-frames:v","1","-vf","crop=8:8:70:60","-pix_fmt","rgb24","-f","rawvideo","pipe:1"])
            self.assertGreater(sum(sample[::3])/64,180)
            self.assertAlmostEqual(core.probe_duration("ffprobe", paths.final),2.7,delta=.15)

    def test_https_split(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(bridge, "ROOT", Path(tmp)), bridge.server("127.0.0.1", 0) as http:
            threading.Thread(target=http.serve_forever, daemon=True).start()
            self.addCleanup(http.shutdown)
            other=bridge.server("127.0.0.1",0,batch=http.batch)
            threading.Thread(target=other.serve_forever,daemon=True).start()
            self.addCleanup(other.server_close)
            self.addCleanup(other.shutdown)
            self.addCleanup(http.batch.close)
            def request(path, body=None, auth=True,http=http):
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
            first=json.loads(request("/upload",src.read_bytes()))["job"]
            second=json.loads(request("/upload",src.read_bytes(),http=other))["job"]
            self.assertNotEqual(first,second)
            for _ in range(100):
                status = json.loads(request("/status"))
                if status["state"] not in ("running","queued"):
                    break
                time.sleep(.2)
            self.assertEqual(status["state"], "done", status)
            self.assertEqual(len(status["files"]), 2)
            self.assertEqual(len(status["jobs"]),2)
            self.assertEqual(len(json.loads(request("/completed"))["completed"]),2)
            self.assertEqual(json.loads(request("/status/"+first,http=other))["state"],"done")
            self.assertEqual(request("/files/"+first+"/0",http=other)[4:8],b"ftyp")
            for i in range(2):
                data = request(f"/files/{status['job']}/{i}")
                self.assertEqual(data[4:8], b"ftyp")


if __name__ == "__main__":
    unittest.main()

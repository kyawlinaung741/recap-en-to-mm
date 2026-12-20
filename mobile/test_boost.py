"""Integration tests for long video input without passing it through the phone."""
import tempfile
from pathlib import Path
import time
import subprocess
import unittest
from unittest.mock import patch
import bridge


class BoostTests(unittest.TestCase):
    def test_library(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(bridge,"ROOT",Path(tmp)):
            root=Path(tmp)/"PC-Inbox"
            root.mkdir()
            (root/"demo.mp4").write_bytes(b"a")
            (root/".env").write_bytes(b"hidden")
            outside=Path(tmp)/"external.mp4"
            outside.write_bytes(b"x")
            try:
                (root/"link.mp4").symlink_to(outside)
            except OSError:
                pass
            ids=bridge.inbox()
            self.assertEqual(list(ids.values()),[root/"demo.mp4"])
            batch=bridge.Batch()
            with self.assertRaises(ValueError):
                batch.boost({"ids":["../external.mp4"],"options":{}})
            (root/"demo.mp4").write_bytes(b"changed")
            with self.assertRaises(ValueError):
                batch.boost({"ids":list(ids),"options":{}})
            batch.close()

    def test_ninety_minute_pc_input_and_restart(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(bridge,"ROOT",Path(tmp)):
            root=Path(tmp)/"PC-Inbox"
            root.mkdir()
            src=root/"movie.mp4"
            # Short CPU test with 5400 seconds of timestamps; no actual film or cloud API.
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=s=320x180:r=1/10:d=5400",
                            "-c:v","libx264","-g","6",str(src)],check=True)
            body={"ids":list(bridge.inbox()),"options":dict(mode="split",quality="480",smart=False,seconds=1800)}
            previous=None
            for attempt in range(2):
                batch=bridge.Batch()
                try:
                    id=batch.boost(body)["job"]
                    s=batch.get(id)
                    for _ in range(900):
                        if s.state not in ("running","queued"):break
                        time.sleep(.1)
                    self.assertEqual(s.state,"done",s.message)
                    self.assertFalse((s.folder/"source.mp4").exists())
                    self.assertEqual(len(s.files),3)
                    durations=[float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration",
                                          "-of","csv=p=0",str(p)])) for p in s.files]
                    self.assertAlmostEqual(sum(durations),5400,delta=1)
                    saved=(id,[f.stat().st_mtime_ns for f in s.files])
                    if previous:self.assertEqual(previous,saved)
                    previous=saved
                finally:
                    batch.close()


if __name__=="__main__":
    unittest.main()

"""Regression tests for the offline setup smoke check."""
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

APP = Path(__file__).resolve().parents[1] / "app"
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))

import check_install as setup


class InstallCheckTests(unittest.TestCase):
    @patch.object(setup, "run")
    def test_pinned_pair_version(self, run):
        run.return_value = "ffmpeg version 8.0.1-essentials_build\n"
        setup.check_version("ffmpeg.exe", "ffmpeg")
        run.return_value = "ffprobe version 8.0.1-essentials_build\n"
        setup.check_version("ffprobe.exe", "ffprobe")
        run.return_value = "ffprobe version 9.0\n"
        with self.assertRaisesRegex(RuntimeError, "Expected ffprobe 8.0.1"):
            setup.check_version("ffprobe.exe", "ffprobe")

    @patch.object(setup, "run")
    def test_ffprobe_checks_the_real_encoded_result(self, run):
        run.side_effect = ["", '{"streams":[{"codec_name":"hevc","width":128,"height":128}]}']
        with self.assertRaisesRegex(RuntimeError, "Unexpected FFprobe result"):
            setup.check_cpu_video("ffmpeg.exe", "ffprobe.exe")

    @patch.object(setup, "run")
    def test_unavailable_gpu_does_not_fail_cpu_install(self, run):
        run.side_effect = [
            " V..... h264_nvenc\n V..... h264_qsv\n",
            RuntimeError("NVENC incompatible driver"),
            subprocess.TimeoutExpired("ffmpeg", 20),
        ]
        setup.check_gpu_video("ffmpeg.exe")
        self.assertEqual(run.call_count, 3)

    @patch.object(setup, "check_gpu_video")
    @patch.object(setup, "check_cpu_video", side_effect=RuntimeError("CPU encoding failed"))
    @patch.object(setup, "check_version")
    @patch.object(setup, "check_browser")
    @patch.object(setup, "check_packages")
    def test_cpu_failure_never_reports_setup_success(self, packages, browser, version, cpu, gpu):
        self.assertEqual(setup.main(), 1)
        gpu.assert_not_called()

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg pair missing")
    def test_real_cpu_encode_and_probe(self):
        setup.check_cpu_video(shutil.which("ffmpeg"), shutil.which("ffprobe"))


if __name__ == "__main__":
    unittest.main()

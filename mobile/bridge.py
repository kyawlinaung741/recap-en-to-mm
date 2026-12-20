"""Private, single-user LAN companion for Recap Myanmar Android."""
from __future__ import annotations

import base64
import datetime as dt
import ipaddress
import json
from pathlib import Path
import secrets
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
from core import normalize_segments
from gemini_tts import GEMINI_VOICES
from splitter import split_video

VOICES = ("my-MM-ThihaNeural", "my-MM-NilarNeural", *GEMINI_VOICES)
LIMIT = 8 * 1024**3


def tool(name):
    for folder in (ROOT / "ffmpeg", ROOT / "ffmpeg/bin", Path(r"C:\ffmpeg\bin")):
        path = folder / (name + ".exe")
        if path.is_file():
            return str(path)
    return shutil.which(name) or name


def settings(data):
    def choice(key, values):
        value = data.get(key, values[0])
        if value not in values:
            raise ValueError(key)
        return value

    def number(key, default, low, high):
        value = int(data.get(key, default))
        if not low <= value <= high:
            raise ValueError(key)
        return value

    blur = choice("blur", ["off", "top", "bottom"])
    logo = ROOT / "mobile/logo.png"
    if data.get("logo") and not logo.is_file():
        raise ValueError("Put logo.png in mobile/")
    return dict(
        voice=choice("voice", VOICES),
        source_language=choice("language", "auto en zh hi ko ja th vi id ms tl es pt fr de it ru tr ar bn ta te ur".split()),
        output_ratio=choice("ratio", ["Original", "16:9", "9:16", "1:1"]),
        frame_fill=choice("fill", ["blur", "black", "crop"]),
        video_quality=choice("quality", ["720", "480", "1080"]),
        edge_tts_rate=f"{number('rate', 0, -50, 100):+d}%",
        edge_tts_pitch=f"{number('pitch', 0, -50, 50):+d}Hz",
        voice_volume_percent=number("volume", 100, 10, 200),
        zoom_factor=number("zoom", 100, 100, 150) / 100,
        mirror_video=bool(data.get("mirror")), short_pauses=bool(data.get("pauses", True)),
        gemini_direction=str(data.get("direction", ""))[:500],
        smooth_freeze_fallback=bool(data.get("smooth")),
        max_video_speed=number("speed",150,100,200)/100,
        max_video_slow=number("slow",135,100,200)/100,
        overlays={"logo_enabled": bool(data.get("logo")), "logo_path": str(logo),
                  "blur_boxes": [] if blur=="off" else [dict(x=0, y=0 if blur=="top" else .76, w=1, h=.24)],
                  "blur_strength": 6,
                  "title_text": str(data.get("title", ""))[:180],
                  "extra_text": str(data.get("text", ""))[:180],
                  "subtitles": {"enabled": bool(data.get("subs")), "size": number("size",48,24,96),
                                "bold": bool(data.get("bold")),
                                "position": [.5, number("position",92,10,95)/100],
                                "color": choice("color", ["#FFFFFF","#FFDE59","#66FFCC"]) }},
        seconds=number("seconds", 60, 5, 7200), label=bool(data.get("label")),
        smart=bool(data.get("smart", True)), review=bool(data.get("review")),
        mode=choice("mode", ["dub", "split"]),
        render_final_video=not data.get("audioOnly", False),
    )


class Studio:
    def __init__(self):
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.state = "idle"
        self.message = ""
        self.files = []
        self.plan = None
        self.folder = None
        self.options = {}

    def status(self):
        with self.lock:
            return dict(state=self.state, message=self.message, files=[p.name for p in self.files],
                        review=bool(self.plan), job=self.folder.name if self.folder else "")

    def upload(self, stream, length, data):
        options = settings(data)
        if not 12 <= length <= LIMIT:
            raise ValueError("MP4 size")
        with self.lock:
            if self.state in ("running", "uploading"):
                raise ValueError("busy")
            previous = self.state
            self.state = "uploading"
        try:
            root = ROOT / "jobs/mobile"
            root.mkdir(parents=True, exist_ok=True)
            if shutil.disk_usage(root).free < length + 100*1024**2:
                raise ValueError("storage")
            folder = Path(tempfile.mkdtemp(dir=root, prefix="recap-"))
            src = folder / "source.mp4"
            try:
                with src.open("wb") as out:
                    header = stream.read(12)
                    if len(header) != 12 or header[4:8] != b"ftyp":
                        raise ValueError("MP4 required")
                    out.write(header)
                    left = length - 12
                    while left:
                        block = stream.read(min(left, 256*1024))
                        if not block:
                            raise ValueError("incomplete")
                        out.write(block)
                        left -= len(block)
            except Exception:
                src.unlink(missing_ok=True)
                raise
        except Exception:
            with self.lock:
                self.state = previous
            raise
        with self.lock:
            self.folder, self.options = folder, options
            self.files, self.plan = [], None
            self.start()

    def start(self):
        self.stop.clear()
        (self.folder / "stop").unlink(missing_ok=True)
        self.state, self.message = "running", "Starting…"
        threading.Thread(target=self.run, daemon=True).start()

    def action(self, body):
        with self.lock:
            if not self.folder or self.folder.name != body.get("job"):
                raise ValueError("refresh")
            op = body.get("op")
            if op == "stop" and self.state == "running":
                self.stop.set()
                (self.folder / "stop").touch()
                return {}
            if self.state in ("uploading", "running"):
                raise ValueError("busy")
            if op == "resume":
                if "options" in body and self.plan:
                    updated = settings(body["options"])
                    updated["mode"] = "dub"
                    self.options = updated
                self.start()
                return {}
            if not self.plan or op not in ("line", "edit"):
                raise ValueError("no plan")
            plan = json.loads(self.plan.read_text(encoding="utf8"))
            rows = normalize_segments(plan)
            index = int(body["index"])
            if not 0 <= index < len(rows):
                raise ValueError("index")
            seg = rows[index]
            raw = plan["segments"][seg["source_index"]]
            if op == "edit":
                text = str(body["text"]).strip()
                if not 0 < len(text) <= 3000:
                    raise ValueError("text")
                raw["translation"] = raw["narration"] = seg["narration"] = text
                tmp = self.plan.with_suffix(".tmp")
                tmp.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf8")
                tmp.replace(self.plan)
                self.state, self.files = "review", []
            return dict(text=seg["narration"], source=raw.get("source_text", ""),
                        start=seg["video_start"], count=len(rows))

    def worker(self, name, config):
        path = self.folder / (name + ".json")
        path.write_text(json.dumps(config), encoding="utf8")
        result = None
        with subprocess.Popen([sys.executable, "-X", "utf8", "-u", str(ROOT / f"app/{name}_worker.py"), str(path)],
                              cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, encoding="utf8", errors="replace") as process:
            for line in process.stdout:
                if not line.startswith("@@VRS_EVENT@@"):
                    print(line.rstrip())
                    continue
                event = json.loads(line.split("@@VRS_EVENT@@", 1)[1])
                kind = event["kind"]
                if kind == "result":
                    result = event
                elif kind == "progress":
                    self.message = f"{name} · {event['current']}/{event['total']} · {event['label']}"
                else:
                    print(event.get("text", event.get("message", kind)))
            if process.wait() or not result:
                raise RuntimeError(name)
        return result

    def run(self):
        try:
            outputs = self.process()
            with self.lock:
                if self.stop.is_set():
                    self.state = "stopped"
                elif outputs is None:
                    self.state = "review"
                else:
                    self.files = [p for p in outputs if p.is_file() and p.resolve().is_relative_to(self.folder)]
                    if not self.files:
                        raise RuntimeError("Missing output")
                    self.state = "done"
                self.message = ""
        except Exception:
            traceback.print_exc()
            with self.lock:
                self.state = "stopped" if self.stop.is_set() else "error"
                self.message = "Check PC console · " + self.message[:100]

    def process(self):
        o = self.options
        src = self.folder / "source.mp4"
        ff, probe = tool("ffmpeg"), tool("ffprobe")
        if o["mode"] == "split":
            def progress(fraction, label):
                self.message = f"{label} · {fraction:.0%}"
            opts = dict(minutes=o["seconds"]/60, ratio=o["output_ratio"], fill=o["frame_fill"],
                        quality=o["video_quality"], text=o["overlays"]["title_text"],
                        smart_cut=o["smart"], label_on=o["label"], output_root=str(self.folder))
            return split_video(src, opts, ffmpeg=ff, ffprobe=probe, log=print, progress=progress, stop=self.stop)
        config = {**o, "source_path": str(src), "job_dir": str(self.folder),
                  "runtime_root": str(ROOT / "recap_runtime"), "stop_file": str(self.folder / "stop"),
                  "ffmpeg_path": ff, "ffprobe_path": probe, "gemini_env_path": str(ROOT / ".env"),
                  "source_title": o["overlays"]["title_text"]}
        if (ROOT / "config.json").is_file():
            pc = json.loads((ROOT / "config.json").read_text(encoding="utf-8-sig"))
            for key in ("gemini_text_model", "whisper_model_other", "ffmpeg_path", "ffprobe_path"):
                if pc.get(key):
                    config[key] = pc[key]
        if not self.plan:
            self.message = "Whisper · Gemini"
            self.plan = Path(self.worker("planner", config)["plan_path"])
            if o["review"] or self.stop.is_set():
                return None
        if self.stop.is_set():
            return None
        self.message = "Myanmar voice · Smart Sync"
        result = self.worker("render", dict(config, plan_path=str(self.plan)))["result"]
        return [Path(result[k]) for k in ("final", "audio", "srt") if result.get(k)]


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(90)
        self.request = self.server.context.wrap_socket(self.request, server_side=True)
        super().setup()

    def finish(self):
        try:
            super().finish()
        finally:
            self.request.close()

    def reply(self, data):
        blob = json.dumps(data).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(blob)))
        self.end_headers()
        self.wfile.write(blob)

    def handle_api(self):
        token = self.headers.get("Authorization", "")
        if not secrets.compare_digest(token.encode(), ("Bearer " + self.server.token).encode()):
            return self.send_error(403)
        studio = self.server.studio
        try:
            length = int(self.headers.get("Content-Length", 0))
            if self.command == "GET" and self.path == "/status":
                return self.reply(studio.status())
            if self.command == "GET" and self.path.startswith("/files/"):
                _, _, job, index = self.path.split("/")
                with studio.lock:
                    if not studio.folder or studio.folder.name != job or studio.state != "done":
                        raise ValueError("refresh")
                    path = studio.files[int(index)]
                with path.open("rb") as file:
                    self.send_response(200)
                    self.send_header("Content-Length", str(path.stat().st_size))
                    self.end_headers()
                    shutil.copyfileobj(file, self.wfile)
                return
            if self.command == "POST" and self.path == "/upload":
                data = json.loads(base64.b64decode(self.headers["X-Options"]))
                studio.upload(self.rfile, length, data)
                return self.reply(studio.status())
            if self.command == "POST" and self.path == "/action" and 0 < length <= 65536:
                return self.reply(studio.action(json.loads(self.rfile.read(length))))
            self.send_error(404)
        except (IndexError, TypeError, KeyError, ValueError, AttributeError) as exc:
            print(exc)
            self.send_error(400)
        except OSError as exc:
            print(exc)
            self.send_error(500)

    do_GET = do_POST = handle_api


def server(host, port=8765):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    key = rsa.generate_private_key(65537, 2048)
    now = dt.datetime.now(dt.timezone.utc)
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "Recap Myanmar")])
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now-dt.timedelta(days=1))
            .not_valid_after(now+dt.timedelta(days=30))
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address(host))]), False)
            .sign(key, hashes.SHA256()))
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    with tempfile.TemporaryDirectory() as tmp:
        pem = Path(tmp) / "server.pem"
        pem.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                          serialization.NoEncryption()) + cert.public_bytes(serialization.Encoding.PEM))
        ctx.load_cert_chain(str(pem))
    http = ThreadingHTTPServer((host, port), Handler)
    http.context = ctx
    http.token = secrets.token_hex(12)
    http.pin = cert.fingerprint(hashes.SHA256()).hex()[:32]
    http.studio = Studio()
    return http


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf8", errors="replace")
    addresses = [ip for ip in socket.gethostbyname_ex(socket.gethostname())[2]
                 if ipaddress.ip_address(ip).is_private and not ip.startswith("127.")]
    print("Private Wi-Fi addresses:", addresses)
    host = input("PC Wi-Fi IPv4 (Enter for first): ").strip() or next(iter(addresses), "")
    if not host or not ipaddress.ip_address(host).is_private or host == "0.0.0.0":
        sys.exit("Use a private LAN IPv4 address.")
    with server(host) as http:
        print("Paste this private pairing code into Android. Keep it secret. Ctrl+C to stop.")
        code = f"{host} {http.pin} {http.token}"
        print(code, flush=True)
        try:
            import qrcode
            import tkinter as tk
            from PIL import ImageTk
            def pairing():
                win = tk.Tk()
                win.title("Recap Myanmar · Private pairing")
                qr = ImageTk.PhotoImage(qrcode.make(code).convert("RGB"))
                tk.Label(win, image=qr).pack()
                tk.Label(win, text="Scan with phone camera, copy text to PC Studio.").pack()
                tk.Button(win, text="Hide code", command=win.destroy).pack(pady=10)
                win.mainloop()
            threading.Thread(target=pairing, daemon=True).start()
        except ImportError:
            print("QR unavailable; copy the code above.")
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            if http.studio.folder:
                http.studio.stop.set()
                (http.studio.folder / "stop").touch()

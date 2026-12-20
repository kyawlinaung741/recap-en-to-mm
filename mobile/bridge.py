"""Private, single-user LAN companion for Recap Myanmar Android."""
from __future__ import annotations

import base64
import time
import hashlib
import hmac
import io
import re
import datetime as dt
import ipaddress
import json
import queue
import math
import contextlib
import os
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

    def unit(x):
        x = float(x)
        if not math.isfinite(x) or not 0 <= x <= 1:
            raise ValueError("position")
        return x

    def point(key, x, y):
        a, b = data.get(key, [x, y])
        return [unit(a), unit(b)]

    blur = choice("blur", ["off", "top", "bottom"])
    boxes = [] if blur=="off" else [dict(x=0, y=0 if blur=="top" else .76, w=1, h=.24)]
    if "boxes" in data:
        if len(data["boxes"]) > 16:
            raise ValueError("blur limit")
        boxes = []
        for rect in data["boxes"]:
            x, y, w, h = map(unit, rect)
            if w < .01 or h < .01 or x+w > 1.0001 or y+h > 1.0001:
                raise ValueError("blur bounds")
            boxes.append(dict(x=x,y=y,w=w,h=h))
    logo = ROOT / "mobile/logo.png"
    if data.get("logoID"):
        key = data["logoID"]
        if not re.fullmatch("[0-9a-f]{32}",key):
            raise ValueError("logo")
        logo = ROOT / "jobs/mobile/logos" / (key+".png")
    if data.get("mode") != "split" and data.get("logo") and not logo.is_file():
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
        split_layout=dict(text_pos=point("splitPos",.5,.86), text_size=number("splitSize",42,12,144),
                          text_opacity=number("splitAlpha",100,10,100)/100,
                          text_box=bool(data.get("textBox",True)),
                          label_pos=point("partPos",.5,.1), label_size=number("partSize",48,12,144),
                          label_opacity=number("partAlpha",100,10,100)/100,
                          label_box=bool(data.get("partBox",True)),
                          label_template=str(data.get("partTemplate") or "Part {n}")[:80]),
        overlays={"logo_enabled": bool(data.get("logo")), "logo_path": str(logo),
                  "blur_boxes": boxes, "blur_strength": number("strength",6,4,40),
                  "logo_position": point("logoPos",.8,.06),
                  "logo_width_fraction": number("logoSize",16,4,40)/100,
                  "logo_opacity": number("logoAlpha",65,10,100)/100,
                  "title_position": point("titlePos",.5,.12),
                  "title_font_size": number("titleSize",54,12,144),
                  "extra_text_position": point("extraPos",.5,.84),
                  "extra_text_font_size": number("extraSize",42,12,144),
                  "extra_text_opacity": number("extraAlpha",65,10,100)/100,
                  "title_text": str(data.get("title", ""))[:180],
                  "extra_text": str(data.get("text", ""))[:180],
                  "subtitles": {"enabled": bool(data.get("subs")), "size": number("size",48,24,96),
                                "bold": bool(data.get("bold")),
                                "width": number("subWidth",86,20,100)/100,
                                "box_enabled": bool(data.get("subBox",True)),
                                "box_opacity": number("subAlpha",62,0,100),
                                "position": point("subPos",.5,number("position",92,10,95)/100),
                                "color": choice("color", ["#FFFFFF","#FFDE59","#66FFCC"]) }},
        seconds=number("seconds", 60, 5, 7200), label=bool(data.get("label")),
        smart=bool(data.get("smart", True)), review=bool(data.get("review")),
        mode=choice("mode", ["dub", "split"]),
        render_final_video=not data.get("audioOnly", False),
    )


def inbox():
    """Expose opaque identifiers, never accept a filesystem path from a client."""
    base = ROOT / "PC-Inbox"
    if not base.is_dir() or base.is_symlink() or base.resolve().parent != ROOT.resolve():
        return {}
    result = {}
    for path in sorted(base.iterdir()):
        if path.suffix.lower() not in {".mp4",".m4v",".mkv",".mov",".webm"}:
            continue
        try:
            if path.is_symlink() or not path.is_file() or path.resolve().parent != base.resolve():
                continue
            st = path.stat()
            fp = f"{path.name}|{st.st_size}|{st.st_mtime_ns}"
            result[hashlib.sha256(fp.encode()).hexdigest()] = path
        except OSError:
            continue
    return result


class Studio:
    def __init__(self, batch=None):
        self.batch = batch
        self.ticket = 0
        self.name = ""
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.state = "idle"
        self.message = ""
        self.files = []
        self.plan = None
        self.folder = None
        self.options = {}
        self.library_id = None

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
        self.accept(folder, data, options)

    def accept(self, folder, data, options):
        with self.lock:
            self.name = str(data.get("name") or folder.name)[:100]
            self.folder, self.options = folder, options
            self.files, self.plan = [], None
            self.start()

    def start(self):
        self.stop.clear()
        (self.folder / "stop").unlink(missing_ok=True)
        self.state, self.message = "running", "Starting…"
        self.files = []
        if self.batch:
            self.ticket += 1
            self.state, self.message = "queued", ""
            self.batch.pending.put((self, self.ticket))
        else:
            threading.Thread(target=self.run, daemon=True).start()

    def action(self, body):
        with self.lock:
            if not self.folder or self.folder.name != body.get("job"):
                raise ValueError("refresh")
            op = body.get("op")
            if op == "stop" and self.state == "queued":
                self.state = "stopped"
                return {}
            if op == "stop" and self.state == "running":
                self.stop.set()
                (self.folder / "stop").touch()
                return {}
            if self.state in ("uploading", "running", "queued"):
                raise ValueError("busy")
            if op == "resume":
                if "options" in body and (self.plan or self.options["mode"] == "split"):
                    updated = settings(body["options"])
                    if updated["mode"] != self.options["mode"]:
                        raise ValueError("Select the original job mode")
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
        src = inbox()[self.library_id] if self.library_id else self.folder / "source.mp4"
        if self.library_id:
            print("PC Boost:", src.name, "->", self.folder, flush=True)
        ff, probe = tool("ffmpeg"), tool("ffprobe")
        if o["mode"] == "split":
            def progress(fraction, label):
                self.message = f"{label} · {fraction:.0%}"
            opts = dict(**o["split_layout"], minutes=o["seconds"]/60, ratio=o["output_ratio"], fill=o["frame_fill"],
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


class Batch:
    """One render at a time; pending reviews and failed jobs do not block the rest."""
    def __init__(self):
        self.items = {}
        self.lock = threading.Lock()
        self.pending = queue.Queue()
        threading.Thread(target=self.consume, daemon=True).start()

    def consume(self):
        while True:
            entry = self.pending.get()
            if entry is None:
                return
            job, ticket = entry
            with job.lock:
                if job.ticket != ticket or job.state != "queued":
                    continue
                job.state = "running"
            job.run()

    def upload(self, stream, length, data):
        job = Studio(self)
        job.upload(stream, length, data)
        with self.lock:
            self.items[job.folder.name] = job
        return self.status(job.folder.name)

    def boost(self, body):
        available = inbox()
        opts = settings(body["options"])
        ids = body["ids"]
        if not isinstance(ids,list) or not 1 <= len(ids) <= 100 or any(i not in available for i in ids):
            raise ValueError("Refresh PC-Inbox")
        with self.lock:
            for key in dict.fromkeys(ids):
                fingerprint = key+"-"+opts["mode"]+"-"+opts["source_language"]
                job_id = "boost-"+hashlib.sha256(fingerprint.encode()).hexdigest()[:24]
                if job_id in self.items and self.items[job_id].state in ("running","queued","review"):
                    continue
                directory = ROOT / "jobs/mobile" / job_id
                directory.mkdir(parents=True,exist_ok=True)
                job = Studio(self)
                job.library_id = key
                job.accept(directory, {"name":available[key].name}, opts.copy())
                self.items[job_id] = job
        return self.status(job_id)

    def get(self, key):
        with self.lock:
            return self.items[key]

    def status(self, key=""):
        with self.lock:
            jobs = list(self.items.values())
            focus = self.items.get(key, jobs[-1] if jobs else None)
        state = (focus or Studio()).status()
        state["jobs"] = [dict(job=j.folder.name, name=j.name, state=j.state) for j in jobs]
        state["mode"] = focus.options.get("mode") if focus else None
        return state

    def downloads(self):
        with self.lock:
            jobs = list(self.items.values())
        return {"completed": [entry for j in jobs if (entry := j.status())["state"] == "done"]}

    def close(self):
        with self.lock:
            for j in self.items.values():
                with j.lock:
                    if j.state == "queued":
                        j.state = "stopped"
                    elif j.state == "running":
                        j.stop.set()
                        (j.folder / "stop").touch()
        self.pending.put(None)


def save_logo(data):
    from PIL import Image
    with Image.open(io.BytesIO(base64.b64decode(data["png"],validate=True))) as image:
        if image.format != "PNG" or max(image.size)>1024:
            raise ValueError("PNG up to 1024px")
        folder = ROOT / "jobs/mobile/logos"
        folder.mkdir(parents=True,exist_ok=True)
        key = secrets.token_hex(16)
        image.convert("RGBA").save(folder/(key+".png"))
        return {"id":key}


CHUNK = 2 * 1024 * 1024


class Transfers:
    """A lost response can be retried, including the one that enqueues the job."""
    def __init__(self, batch):
        self.batch = batch
        self.lock = threading.Lock()
        self.pending = {}
        self.finished = {}

    def expire(self, all_files=False):
        with self.lock:
            for key, part in list(self.pending.items()):
                if all_files or time.monotonic() - part["updated"] > 1800:
                    part["path"].unlink(missing_ok=True)
                    del self.pending[key]

    def put(self, key, offset, total, block, data):
        if not re.fullmatch("[a-f0-9]{32}", key) or not 12 <= total <= LIMIT:
            raise ValueError("id or size")
        if not 0 <= offset < total or offset % CHUNK or len(block) != min(CHUNK, total-offset):
            raise ValueError("length or offset")
        digest = hashlib.sha256(block).digest()
        with self.lock:
            if key in self.finished:
                job, last = self.finished[key]
                if (offset,total,digest) != last:
                    raise ValueError("finished")
                return self.batch.status(job)
            if key not in self.pending:
                if offset or block[4:8] != b"ftyp" or len(self.pending)>=16:
                    raise ValueError("start")
                options = settings(data)
                root = ROOT / "jobs/mobile"
                root.mkdir(parents=True,exist_ok=True)
                if shutil.disk_usage(root).free < total + 100*1024**2:
                    raise ValueError("storage")
                temp = Path(tempfile.mkdtemp(dir=root,prefix="recap-")) / "source.part"
                self.pending[key] = dict(path=temp, data=data, options=options, total=total, next=0,
                                         updated=time.monotonic(),last=None)
            part = self.pending[key]
            if part["last"] == (offset,total,digest):
                return {"next":part["next"]}
            if total != part["total"] or offset != part["next"]:
                raise ValueError("order")
            path = part["path"]
            with path.open("r+b" if path.exists() else "wb") as f:
                f.seek(offset)
                f.write(block)
                f.truncate()
            end = offset+len(block)
            if end < total:
                part.update(next=end,last=(offset,total,digest),updated=time.monotonic())
                return {"next":end}
            path.replace(path.with_name("source.mp4"))
            del self.pending[key]
            job = Studio(self.batch)
            job.accept(path.parent,part["data"],part["options"])
            with self.batch.lock:
                self.batch.items[path.parent.name] = job
            self.finished[key] = (path.parent.name,(offset,total,digest))
            return self.batch.status(path.parent.name)


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(90)
        if self.server.context is not None:
            self.request = self.server.context.wrap_socket(self.request, server_side=True)
        super().setup()

    def finish(self):
        try:
            super().finish()
        finally:
            self.request.close()

    def end_headers(self):
        self.send_header("Cache-Control","private, no-store, no-transform")
        super().end_headers()

    def reply(self, data):
        blob = json.dumps(data).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(blob)))
        self.end_headers()
        self.wfile.write(blob)

    def handle_api(self):
        # Confirm a temporary Internet address still belongs to this session
        # before a paired phone sends its bearer token.
        if (self.command=="GET" and getattr(self.server,"auto",False)
                and re.fullmatch(r"/verify/[0-9a-f]{32}",self.path)):
            proof = hmac.digest(self.server.token.encode(),self.path.encode(),"sha256")
            return self.reply({"proof":base64.b64encode(proof).decode()})
        token = self.headers.get("Authorization", "")
        if not secrets.compare_digest(token.encode(), ("Bearer " + self.server.token).encode()):
            return self.send_error(403)
        batch = self.server.batch
        try:
            length = int(self.headers.get("Content-Length", 0))
            if self.command=="GET" and self.path=="/auto" and getattr(self.server,"auto",False):
                # Only the pinned private LAN listener supplies updated Internet credentials.
                return self.reply({"web":getattr(self.server,"web","") if self.server.context else ""})
            if self.command == "GET" and (self.path == "/status" or self.path.startswith("/status/")):
                return self.reply(batch.status(self.path[8:]))
            if self.command == "GET" and self.path == "/inbox":
                return self.reply(dict(videos=[dict(id=k,name=p.name,size=p.stat().st_size)
                                              for k,p in inbox().items()]))
            if self.command == "POST" and self.path == "/boost" and 0 < length <= 65536:
                return self.reply(batch.boost(json.loads(self.rfile.read(length))))
            if self.command == "GET" and self.path == "/completed":
                return self.reply(batch.downloads())
            if self.command == "GET" and self.path.startswith(("/files/","/slice/")):
                pieces = self.path.split("/")
                partial = pieces[1]=="slice"
                offset = int(pieces.pop()) if partial else 0
                _, _, job, index = pieces
                studio = batch.get(job)
                with studio.lock:
                    if not studio.folder or studio.folder.name != job or studio.state != "done":
                        raise ValueError("refresh")
                    path = studio.files[int(index)]
                with path.open("rb") as file:
                    stat = os.fstat(file.fileno())
                    total = stat.st_size
                    if not 0 <= offset < total:
                        return self.send_error(416)
                    count = min(2*CHUNK,total-offset) if partial else total
                    self.send_response(200)
                    self.send_header("Content-Type","application/octet-stream")
                    self.send_header("X-Recap-Size", str(total))
                    self.send_header("X-Recap-Version", str(stat.st_mtime_ns))
                    self.send_header("Content-Length", str(count))
                    self.end_headers()
                    file.seek(offset)
                    if partial:
                        self.wfile.write(file.read(count))
                    else:
                        shutil.copyfileobj(file, self.wfile)
                return
            if self.command == "POST" and self.path == "/logo" and 0 < length <= 2097152:
                return self.reply(save_logo(json.loads(self.rfile.read(length))))
            if self.command == "POST" and self.path.startswith("/chunks/") and 0 < length <= CHUNK:
                _, _, key, offset, total = self.path.split("/")
                data = json.loads(base64.b64decode(self.headers["X-Options"])) if offset=="0" else {}
                block = self.rfile.read(length)
                return self.reply(self.server.transfers.put(key,int(offset),int(total),block,data))
            if self.command == "POST" and self.path == "/upload" and self.server.context is not None:
                data = json.loads(base64.b64decode(self.headers["X-Options"]))
                return self.reply(batch.upload(self.rfile, length, data))
            if self.command == "POST" and self.path == "/action" and 0 < length <= 65536:
                body = json.loads(self.rfile.read(length))
                return self.reply(batch.get(body["job"]).action(body))
            self.send_error(404)
        except (IndexError, TypeError, KeyError, ValueError, AttributeError) as exc:
            print(exc)
            self.send_error(400)
        except OSError as exc:
            print(exc)
            self.send_error(500)

    do_GET = do_POST = handle_api


def server(host, port=8765, batch=None, identity=None):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    saved = identity is not None and identity.exists()
    if saved:
        info = json.loads(identity.read_text(encoding="ascii"))
        key = serialization.load_pem_private_key(info["key"].encode(),password=None)
    else:
        key = rsa.generate_private_key(65537, 2048)
    now = dt.datetime.now(dt.timezone.utc)
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "Recap Myanmar")])
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now-dt.timedelta(days=1))
            .not_valid_after(now+dt.timedelta(days=3650 if identity is not None else 30))
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address(host))]), False)
            .sign(key, hashes.SHA256()))
    if saved and info["ip"]==host:
        cert = x509.load_pem_x509_certificate(info["cert"].encode())
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    with tempfile.TemporaryDirectory() as tmp:
        pem = Path(tmp) / "server.pem"
        pem.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                          serialization.NoEncryption()) + cert.public_bytes(serialization.Encoding.PEM))
        ctx.load_cert_chain(str(pem))
    http = ThreadingHTTPServer((host, port), Handler)
    http.context = ctx
    http.token = info["token"] if saved else secrets.token_hex(12)
    if identity is not None and (not saved or info["ip"]!=host):
        try:
            identity.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
            with tempfile.NamedTemporaryFile(dir=identity.parent,delete=False) as f:
                f.write(json.dumps(dict(ip=host,token=http.token,
                    key=key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,
                                          serialization.NoEncryption()).decode(),
                    cert=cert.public_bytes(serialization.Encoding.PEM).decode())).encode())
            Path(f.name).replace(identity)
        except Exception:
            http.server_close()
            raise
    http.pin = cert.fingerprint(hashes.SHA256()).hex()[:32]
    http.batch = batch or Batch()
    http.transfers = Transfers(http.batch)
    return http


NETWORKS = tuple(map(ipaddress.ip_network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10")))


def allowed(host):
    try:
        return any(ipaddress.IPv4Address(host) in net for net in NETWORKS)
    except ValueError:
        return False


def addresses():
    found = list(socket.gethostbyname_ex(socket.gethostname())[2])
    exe = shutil.which("tailscale") or Path(os.getenv("ProgramFiles", "C:/Program Files")) / "Tailscale/tailscale.exe"
    try:
        found.extend(subprocess.check_output([str(exe), "ip", "-4"], timeout=4,
                                             stderr=subprocess.DEVNULL, text=True).split())
    except (OSError, subprocess.SubprocessError):
        pass
    return list(dict.fromkeys(ip for ip in found if allowed(ip)))


def pairing(codes):
    import tkinter as tk
    import qrcode
    from PIL import ImageTk
    win = tk.Tk()
    win.title("Recap Myanmar · Private pairing")
    label = tk.Label(win)
    label.pack()
    def show(code):
        label.image = ImageTk.PhotoImage(qrcode.make(code).convert("RGB"))
        label.configure(image=label.image)
    for code in codes:
        host = code.split()[0]
        mode = "Auto" if host=="AUTO" else "Internet" if host=="WEB" else ("VPN" if ipaddress.ip_address(host) in NETWORKS[-1] else "LAN")
        tk.Button(win,text=mode+"   "+host,command=lambda c=code:show(c)).pack(fill="x")
    show(codes[0])
    tk.Label(win,text="Scan with the phone camera and copy the text to PC Studio.").pack()
    tk.Button(win,text="Hide codes",command=win.destroy).pack()
    win.mainloop()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf8", errors="replace")
    found = addresses()
    print("Available LAN or VPN addresses:", ", ".join(found))
    raw = input("Enter one or more PC IPv4 addresses separated by spaces (Enter = first): ")
    hosts = list(dict.fromkeys(raw.replace(",", " ").split())) or found[:1]
    if not hosts or not all(map(allowed,hosts)):
        sys.exit("Use a local LAN or Tailscale IPv4 address.")
    with contextlib.ExitStack() as stack:
        batch = Batch()
        codes = []
        for host in hosts:
            try:
                http = stack.enter_context(server(host,batch=batch))
            except OSError as exc:
                print(host, exc)
                continue
            threading.Thread(target=http.serve_forever,daemon=True).start()
            stack.callback(http.shutdown)
            codes.append(f"{host} {http.pin} {http.token}")
        if not codes:
            sys.exit("No local listener available.")
        print("Private pairing codes. Never share them. Ctrl+C to stop.")
        print(*codes,sep="\n",flush=True)
        try:
            threading.Thread(target=pairing,args=(codes,),daemon=True).start()
            while True:
                threading.Event().wait(1)
        except KeyboardInterrupt:
            batch.close()

"""One paired Android client, one queue and two transports. Opt-in personal test mode."""
import contextlib
import ipaddress
import os
from pathlib import Path
import queue
import shutil
import socket
import subprocess
import sys
import threading

import bridge
import internet


def local_address():
    # A UDP connect chooses the default interface without transmitting a packet.
    found = []
    try:
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
            sock.connect(("1.1.1.1",443))
            found.append(sock.getsockname()[0])
    except OSError:
        pass
    try:
        found.extend(bridge.addresses())
    except OSError:
        pass
    return next((x for x in found if bridge.allowed(x)
                 and ipaddress.ip_address(x) not in bridge.NETWORKS[-1]),None)


def bind_pair(local, web):
    local.auto = web.auto = True
    local.web = ""
    web.batch = local.batch
    web.transfers = local.transfers


def pairing_code(local):
    return f"AUTO {local.server_address[0]} {local.pin} {local.token} {local.web}".strip()


def listen(stack,http):
    stack.enter_context(http)
    threading.Thread(target=http.serve_forever,daemon=True).start()
    stack.callback(http.shutdown)


def watch(proc,events):
    for line in proc.stdout:
        host = internet.tunnel_host(line)
        if host:
            events.put(host)
        elif "ERR" in line:
            print(line.strip())
    events.put(None)


def stop(proc):
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


def run(ip,exe,identity):
    with contextlib.ExitStack() as stack:
        local = bridge.server(ip,identity=identity)
        stack.callback(local.batch.close)
        stack.callback(local.transfers.expire, True)
        web = internet.origin(local.batch)
        bind_pair(local,web)
        listen(stack,local)
        listen(stack,web)
        print("LAN ready:",ip,"TCP 8765")
        events = queue.Queue()
        if exe:
            try:
                proc = stack.enter_context(subprocess.Popen(
                    [exe,"tunnel","--protocol","http2","--url",f"http://127.0.0.1:{web.server_port}"],
                    stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf8",errors="replace"))
                stack.callback(stop,proc)
                threading.Thread(target=watch,args=(proc,events),daemon=True).start()
            except OSError as exc:
                print(exc)
                events.put(None)
        else:
            events.put(None)
        shown = False
        print("Waiting for Internet route. Ctrl+C stops both routes.")
        while True:
            try:
                host = events.get(timeout=3 if shown else 20)
            except queue.Empty:
                local.transfers.expire()
                if shown:
                    continue
                host = None
            local.web = f"{host} {web.token}" if host else ""
            print("LAN + Internet ready" if host else "LAN only. Reopen PC Studio on LAN if Internet starts later.")
            code = pairing_code(local)
            print("Private code for PC Studio. Never share it.\n"+code,flush=True)
            if not shown:
                threading.Thread(target=bridge.pairing,args=([code],),daemon=True).start()
            shown = True


if __name__=="__main__":
    sys.stdout.reconfigure(encoding="utf8",errors="replace")
    home = Path(os.environ.get("LOCALAPPDATA", Path.home()/".local/share")) / "RecapMyanmar"
    identity = home / "auto-private.json"
    if "--reset" in sys.argv:
        if input("Revoke existing AUTO pairing? Close all bridges first. [y/N] ").lower()=="y":
            identity.unlink(missing_ok=True)
        sys.exit()
    ip = local_address()
    if not ip:
        sys.exit("Connect the PC to a private LAN first.")
    paths = [shutil.which("cloudflared"),Path(os.environ.get("ProgramFiles","C:/Program Files"))/"cloudflared/cloudflared.exe",
             Path(os.environ.get("ProgramFiles(x86)","C:/Program Files (x86)"))/"cloudflared/cloudflared.exe"]
    exe = next((str(p) for p in paths if p and Path(p).is_file()),None)
    if exe:
        print("Auto uses LAN first, then a public Cloudflare Quick Tunnel. Cloudflare can see Internet traffic and its token.")
        print("Use non-sensitive videos. Anyone with the code can access files and use your API quota.")
        if input("Enable Internet fallback? Y = Auto, Enter = LAN only: ").strip().lower()!="y":
            exe = None
    else:
        print("cloudflared missing. LAN only. Install cloudflared and restart for Internet access.")
    try:
        run(ip,exe,identity)
    except KeyboardInterrupt:
        pass
    except OSError as exc:
        print("Could not start. Close other Recap bridges and retry.",exc)

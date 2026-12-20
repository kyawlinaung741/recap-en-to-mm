"""Opt-in Cloudflare Quick Tunnel for personal testing. Never started by the LAN launcher."""
import os
import queue
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from http.server import ThreadingHTTPServer

from bridge import Batch, Handler, Transfers, pairing


def origin(batch=None):
    http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    http.context = None
    http.token = secrets.token_hex(24)
    http.batch = batch or Batch()
    http.transfers = Transfers(http.batch)
    return http


def tunnel_host(line):
    match = re.search(r"https://([a-z0-9-]{1,63}\.trycloudflare\.com)(?=[\s/|]|$)", line)
    return match.group(1) if match else None


def run(executable):
    with origin() as http:
        local = f"http://127.0.0.1:{http.server_port}"
        result = queue.Queue()
        with subprocess.Popen([executable, "tunnel", "--protocol", "http2", "--url", local],
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, encoding="utf8", errors="replace") as proc:
            def watch():
                for line in proc.stdout:
                    host = tunnel_host(line)
                    if host:
                        result.put(host)
                    elif "ERR" in line:
                        print(line.strip())
                result.put(None)

            threading.Thread(target=http.serve_forever,daemon=True).start()
            threading.Thread(target=watch,daemon=True).start()
            try:
                host = result.get(timeout=60)
                if not host:
                    raise SystemExit("No tunnel. Check cloudflared, Internet and outbound TCP 7844.")
                code = f"WEB {host} {http.token}"
                print("Private pairing code for PC Studio. Copy the entire line, including WEB.")
                print(code,flush=True)
                print("Leave this window open. Ctrl+C stops the tunnel and bridge.")
                threading.Thread(target=pairing,args=([code],),daemon=True).start()
                while proc.poll() is None:
                    http.transfers.expire()
                    time.sleep(5)
                print("Tunnel exited. Restart Internet Bridge for a new code.")
            except queue.Empty:
                print("No tunnel URL within 60 seconds. Check Internet or try LAN.")
            except KeyboardInterrupt:
                pass
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(5)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                http.shutdown()
                http.transfers.expire(True)
                http.batch.close()


if __name__=="__main__":
    sys.stdout.reconfigure(encoding="utf-8",errors="replace")
    candidates = [shutil.which("cloudflared"),Path(os.environ.get("ProgramFiles","C:/Program Files"))/"cloudflared/cloudflared.exe",
                  Path(os.environ.get("ProgramFiles(x86)","C:/Program Files (x86)"))/"cloudflared/cloudflared.exe"]
    exe = next((str(p) for p in candidates if p and Path(p).is_file()),None)
    if not exe:
        sys.exit("Install Cloudflare.cloudflared via winget and restart this window.")
    print("Personal test mode. Cloudflare will proxy the bridge at a temporary public address.")
    print("Cloudflare terminates HTTPS and can see the media and token. Use non-sensitive files.")
    print("Anyone with the pairing code can access this session and spend your API quota.")
    if input("Start Internet Bridge? [y/N] ").strip().lower()=="y":
        run(exe)

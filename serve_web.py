"""Serve one application on loopback. Fetch missing release assets by checksum."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import threading
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import unquote, urlsplit

BASE = Path(__file__).resolve().parent
ROOT = BASE / "webapp"
META = json.loads((BASE / "web-assets.json").read_text())
ASSETS = META["assets"]
LOCKS = {key: threading.Lock() for key in ASSETS}


def verify(p, item):
    with p.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != item["sha256"]:
            raise ValueError(f"Different asset revision: {p.name}")


def materialize(key, check=False):
    info = ASSETS[key]
    p = ROOT / key
    if not p.resolve().is_relative_to(ROOT):
        raise ValueError("Invalid local path")
    with LOCKS[key]:
        if p.is_file():
            if check:
                verify(p, info)
            return
        p.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=BASE) as tmp:
            target = Path(tmp) / "download"
            print("Downloading", key, flush=True)
            subprocess.run(["curl", "--proto", "=https", "--proto-redir", "=https", "-fLsS",
                            "--retry", "2", "--max-time", "1200", info["url"], "-o", str(target)], check=True)
            verify(target, info)
            target.replace(p)


class Site(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".wasm": "application/wasm", ".mjs": "text/javascript"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def send_head(self):
        key = unquote(urlsplit(self.path).path.lstrip("/")) or "index.html"
        path = ROOT / key
        if key not in META["files"] or not path.resolve().is_relative_to(ROOT):
            self.send_error(404)
            return None
        try:
            if key in ASSETS:
                materialize(key)
        except (ValueError, OSError, subprocess.CalledProcessError) as err:
            print(err, file=sys.stderr)
            self.send_error(503, "Asset unavailable")
            return None
        return super().send_head()

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        super().end_headers()


if __name__ == "__main__":
    if "--prepare" in sys.argv:
        for key in ASSETS:
            materialize(key, check=True)
        print("Assets verified")
    else:
        port = int(os.environ.get("PORT", META["port"]))
        with ThreadingHTTPServer(("127.0.0.1", port), Site) as http:
            print(f"{META['name']}  http://127.0.0.1:{port}/"+META['page'], flush=True)
            try:
                http.serve_forever()
            except KeyboardInterrupt:
                pass

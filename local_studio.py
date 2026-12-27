"""Serve the public studio with explicitly local model options on loopback only."""
import argparse
from io import BytesIO
import json
import os
import threading
from urllib.parse import unquote, urlsplit
import webbrowser

from serve_web import Site, ROOT, ThreadingHTTPServer
from native_models import CHECKPOINTS, LocalModels, checkpoint


class NativeSite(Site):
    def host_ok(self):
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def send_head(self):
        if not self.host_ok():
            self.send_error(403)
            return None
        if urlsplit(self.path).path in ("/", "/index.html"):
            content=(ROOT/"index.html").read_bytes().replace(
                b"<head>", b'<head><meta name="sado-native" content="1">', 1)
            self.send_response(200)
            self.send_header("Content-Type","text/html; charset=utf-8")
            self.send_header("Content-Length",str(len(content)))
            self.send_header("Cache-Control","no-store")
            self.end_headers()
            return BytesIO(content)
        return super().send_head()

    def log_message(self, *_):
        pass

    def end_headers(self):
        self.send_header("X-Frame-Options","DENY")
        self.send_header("Cross-Origin-Resource-Policy","same-origin")
        super().end_headers()

    def respond(self, code, data, mime="text/plain; charset=utf-8"):
        if isinstance(data,dict):
            data=json.dumps(data,ensure_ascii=False).encode()
            mime="application/json"
        if isinstance(data,str):
            data=data.encode()
        self.send_response(code)
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Content-Type",mime)
        self.send_header("Cache-Control","no-store")
        self.end_headers()
        try:
            self.wfile.write(data)
        except (ConnectionResetError,BrokenPipeError):
            pass

    def do_POST(self):
        if (not self.host_ok() or self.headers.get("Origin") != "http://"+self.headers["Host"]
                or self.headers.get("X-Sado-Studio")!="1"
                or self.headers.get_content_type()!="application/octet-stream"
                or self.headers.get("Transfer-Encoding")):
            return self.respond(403,"Faqat shu qurilmadagi SadoAI sahifasidan foydalaning.")
        models=self.server.models
        if self.path=="/native/status":
            return self.respond(200,models.status())
        if self.path not in ("/native/hear","/native/speak"):
            return self.respond(404,"Noma’lum amal.")
        if not self.server.slots.acquire(blocking=False):
            return self.respond(429,"Model band. Joriy amal tugashini kuting.")
        try:
            size=int(self.headers.get("Content-Length","0"))
            if not 0<size<=(3840000 if self.path=="/native/hear" else 2000):
                return self.respond(413,"Bo‘lak hajmini tekshiring.")
            opts=json.loads(unquote(self.headers.get("X-Sado-Options","{}")))
            if not isinstance(opts,dict):
                raise ValueError()
            self.connection.settimeout(60)
            data=self.rfile.read(size)
            if len(data)!=size:
                raise ValueError()
            if self.path=="/native/hear":
                out=models.execute(models.hear,data,opts.get("region","general"),opts.get("context",""))
                return self.respond(200,out)
            out=models.execute(models.speak,data.decode(),opts["voice"],float(opts.get("speed",1)),int(opts.get("steps",32)))
            return self.respond(200,out,"audio/wav")
        except (KeyError,UnicodeError,TypeError,ValueError,OverflowError) as exc:
            print("Local inference:", type(exc).__name__, flush=True)
            return self.respond(422,"Model sozlamasi yoki kirish ma’lumotini tekshiring. Yengil modelni ham sinash mumkin.")
        except Exception as exc:
            print("Local inference:", type(exc).__name__, flush=True)
            return self.respond(503,"Mahalliy model ochilmadi. Internet, disk va xotirani tekshiring yoki Ovoz modelini tanlang.")
        finally:
            self.server.slots.release()


def server_for(models,port):
    server=ThreadingHTTPServer(("127.0.0.1",port),NativeSite)
    server.models=models
    server.slots=threading.BoundedSemaphore(2)
    return server


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--device",choices=["auto","cpu","cuda"],default="auto")
    parser.add_argument("--prepare",action="store_true")
    parser.add_argument("--no-open",action="store_true")
    parser.add_argument("--port",type=int,default=int(os.getenv("PORT","8913")))
    opts=parser.parse_args()
    if opts.prepare:
        from serve_web import ASSETS,materialize
        for key in CHECKPOINTS:
            print("Preparing",key,flush=True)
            checkpoint(key)
        for name in ASSETS:
            materialize(name,check=True)
        return
    models=LocalModels(opts.device)
    with server_for(models,opts.port) as server:
        url=f"http://127.0.0.1:{server.server_port}/"
        print("SadoAI",models.status()["device"],url,flush=True)
        if not opts.no_open:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__=="__main__":
    main()

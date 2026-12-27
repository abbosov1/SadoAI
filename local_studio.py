"""Serve the public studio with explicitly local model options on loopback only."""
import argparse
from io import BytesIO
import json
import os
import threading
import time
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
            marker = b'<div id="contextBox">'
            guidance = (
                '<p id="regionalAdvice">O‘qilgan matnga avval GigaAM yoki Ovoz STT’ni sinang. '
                'Mahalliy Turbo bilan “Xorazm”ni faqat nutq Xorazm shevasida bo‘lsa tanlang. '
                'Adabiy o‘zbekcha uchun “Umumiy o‘zbekcha”ni qoldiring.</p>'
            )
            content = content.replace(marker, marker + guidance.encode(), 1)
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


def check_device(models):
    """Time native inference with a fixed public recording and a generated voice."""
    import math
    import numpy as np
    import soundfile as sf
    from scipy.signal import resample_poly
    from serve_web import materialize

    materialize("uz.wav", check=True)
    audio, rate = sf.read(ROOT / "uz.wav", dtype="float32", always_2d=True)
    factor = math.gcd(rate, 16000)
    signal = resample_poly(audio.mean(axis=1), 16000 // factor, rate // factor)
    pcm = signal.astype("<f4").tobytes()
    cuda = models.torch.cuda
    print("Qurilma", models.status()["device"], flush=True)
    if models.device == "cuda":
        free, total = cuda.mem_get_info()
        print(f"GPU bo‘sh {free//2**20} MiB / {total//2**20} MiB", flush=True)
    elif cuda.is_available():
        print("CUDA mavjud, lekin CPU tanlandi. GPU xotirasi va --device parametrini tekshiring.")
    else:
        print("Bu muhitda CUDA ishlamayapti. Sinov CPU’da bajariladi.")

    for key in ("uz", "khorezm", "voice"):
        models.clear()
        gpu = models.device == "cuda"
        if gpu:
            cuda.reset_peak_memory_stats()
        print("Model yuklanmoqda", key, flush=True)
        models.execute(models.load, key)
        if models.device == "cuda":
            cuda.synchronize()
        started = time.perf_counter()
        if key == "voice":
            data = models.execute(models.speak, "Bugun Samarqandda havo juda yaxshi.",
                                  "nilufar_uz", 1.0, 32)
        else:
            data = models.execute(models.hear, pcm, "khorezm" if key == "khorezm" else "general")
        if models.device == "cuda":
            cuda.synchronize()
        elapsed = time.perf_counter() - started
        if key == "voice":
            sound, sr = sf.read(BytesIO(data))
            if sr != 24000 or not np.isfinite(sound).all() or len(sound) < sr or not np.any(sound):
                raise RuntimeError("Sinov ovozi yaroqsiz")
            seconds = len(sound) / sr
        else:
            if not data["text"].strip():
                raise RuntimeError("Namunadan nutq topilmadi")
            seconds = len(signal) / 16000
        peak = f" · GPU {cuda.max_memory_allocated()/2**20:.0f} MiB" if gpu else ""
        fallback = " · GPU xotirasi yetmadi, CPU ishladi" if gpu and models.fallback else ""
        print(f"Device {key} · {models.status()['device']} · {seconds:.2f} s audio · "
              f"{elapsed:.2f} s hisoblash · RTF {elapsed/seconds:.2f}{peak}{fallback}", flush=True)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--device",choices=["auto","cpu","cuda"],default="auto")
    modes=parser.add_mutually_exclusive_group()
    modes.add_argument("--prepare",action="store_true")
    modes.add_argument("--check",action="store_true",help="Sinov audiosi bilan tezlik va GPU xotirasini o‘lchash")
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
    if opts.check:
        check_device(models)
        return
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

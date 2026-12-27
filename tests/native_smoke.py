"""Loopback transport and browser controls. Checkpoints run separately in local_models.py."""
import contextlib
from http.client import HTTPConnection
from pathlib import Path
import sys
import threading
from types import SimpleNamespace

import numpy as np
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from local_studio import ROOT, server_for
from native_models import LocalModels, pauses


class Fixtures:
    def status(self):
        return {"device": "CPU", "fallback": False}

    def execute(self, method, *args):
        return method(*args)

    def hear(self, data, region, context):
        assert len(data)>32000 and not len(data)%4
        assert region=="khorezm" and context=="Xiva"
        return {"text":"Xiva", "chunks":[{"text":"Xiva", "timestamp":[0,1]}]}

    def speak(self, text, voice, speed, steps):
        assert voice=="jasur_uz" and steps==40 and "kilogramm" in text
        return (ROOT/"uz.wav").read_bytes()


def check_fallback():
    model=LocalModels.__new__(LocalModels)
    model.lock=threading.Lock()
    model.torch=SimpleNamespace(inference_mode=contextlib.nullcontext,
        cuda=SimpleNamespace(OutOfMemoryError=MemoryError, is_available=lambda:False))
    model.device="cuda"
    model.prompts={}
    def operation():
        if model.device=="cuda":
            raise MemoryError()
        return "ok"
    assert model.execute(operation)=="ok" and model.status()["fallback"]
    ranges=list(pauses(np.zeros(16000*60,dtype="float32")))
    assert ranges[0][0]==0 and ranges[-1][-1]==16000*60
    assert all(0<end-start<=22*16000 for start,end in ranges)
    assert all(a[1]==b[0] for a,b in zip(ranges,ranges[1:]))


def check_web(page,port):
    url=f"http://127.0.0.1:{port}"
    for origin,host in [(url,"invalid.example"),("https://invalid.example",url[7:])]:
        conn=HTTPConnection("127.0.0.1",port)
        conn.request("POST","/native/status",headers={"Host":host,"Origin":origin,
            "Content-Type":"application/octet-stream","X-Sado-Studio":"1"})
        assert conn.getresponse().status==403
        conn.close()
    page.goto(url,wait_until="domcontentloaded")
    page.wait_for_function("() => document.querySelector('.local-info')?.textContent.includes('CPU')")
    assert page.input_value("#uzModel")=="native"
    assert "GigaAM" in page.inner_text("#regionalAdvice")
    page.select_option("#audioLang","en")
    assert not page.is_visible("#regionalAdvice")
    page.select_option("#audioLang","uz")
    page.select_option("#region","khorezm")
    page.fill("#context","Xiva")
    page.click("#transcribe")
    page.wait_for_function("() => !document.querySelector('#transcribe').disabled")
    assert page.input_value("#script")=="Xiva",page.inner_text("#progress")
    assert "turbo-khorezm" in page.inner_text("#recognizedBy")
    page.select_option("#voice","jasur_uz")
    page.select_option("#steps","40")
    page.fill("#text","Bugun 15 kg olma oldim.")
    page.click("#go")
    page.wait_for_function("() => !document.querySelector('#go').disabled")
    assert page.locator("#out audio").count(),page.inner_text("#status")


if __name__=="__main__":
    check_fallback()
    with server_for(Fixtures(),0) as server, sync_playwright() as pw:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        browser=pw.chromium.launch(channel="chrome")
        try:
            check_web(browser.new_page(),server.server_port)
        finally:
            browser.close()
            server.shutdown()
    print("PASS loopback and native controls")

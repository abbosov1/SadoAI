"""Browser smoke test against the same loopback launcher used in the README."""
from pathlib import Path
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from serve_web import Site, ThreadingHTTPServer


def exercise(page, base):
    page.on("pageerror", lambda e: print("page error", str(e)[:200], flush=True))
    page.on("requestfailed", lambda req: print("request failed", req.url.split("?")[0][:150], flush=True))
    page.on("console", lambda msg: print("console", msg.text[:180], flush=True)
            if msg.type == "error" else None)
    page.goto(base, wait_until="domcontentloaded")
    page.locator("#qualityRun").wait_for(state="attached")
    page.locator("#quality summary").click()
    page.fill("#script", "ot")
    page.fill("#gold", "o‘t")
    page.click("#qualityRun")
    assert "100.00%" in page.locator("#qualityScore").inner_text()
    if os.environ.get("SADO_MODELS") != "1":
        return
    page.select_option("#audioLang", "uz")
    for margin in [0.2,0.5,0.75,1.0]:
        import io, wave
        with wave.open('webapp/uz.wav','rb') as raw:
            temp=io.BytesIO()
            with wave.open(temp,'wb') as f:
                f.setparams(raw.getparams())
                silence=bytes(round(margin*raw.getframerate())*raw.getnchannels()*raw.getsampwidth())
                f.writeframes(silence+raw.readframes(raw.getnframes())+silence)
            page.set_input_files('#clip',{'name':'sample.wav','mimeType':'audio/wav','buffer':temp.getvalue()})
            page.click("#transcribe")
            page.wait_for_function("() => !document.getElementById('transcribe').disabled",timeout=200000)
            print('Margin',margin,page.input_value('#script'),flush=True)
    failures = []
    for kind, lang in [("asr","ru")]:
        page.goto(base, wait_until="domcontentloaded")
        page.locator("#qualityRun").wait_for(state="attached")
        page.select_option("#lang" if kind == "tts" else "#audioLang", lang)
        if kind == "translation":
            page.fill("#script", "Bugun Toshkentda havo yaxshi.")
            page.select_option("#to", "eng_Latn")
        button = {"tts":"go","asr":"transcribe","translation":"translate"}[kind]
        print("Start", kind, lang, flush=True)
        try:
            page.click("#"+button)
            page.wait_for_function("(id) => !document.getElementById(id).disabled", arg=button, timeout=300000)
            if kind == "tts":
                page.wait_for_function("() => document.querySelector('#out audio')?.duration > 0", timeout=8000)
                print("audio seconds", page.locator("#out audio").evaluate("a => a.duration"), flush=True)
            else:
                value = page.input_value("#script" if kind == "asr" else "#translated")
                print(kind, lang, value[:160], flush=True)
                assert value.strip()
                if kind == "asr":
                    assert page.is_visible("#subtitles")
        except Exception as exc:
            failures.append((kind, lang))
            print("ERROR", type(exc).__name__, page.locator("#status" if kind=="tts" else "#progress").inner_text(),flush=True)
    assert not failures, failures


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 0), Site) as server, sync_playwright() as playwright:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            browser = playwright.chromium.launch(channel="chrome", headless=True)
            exercise(browser.new_page(viewport={"width":390,"height":844}),
                     f"http://127.0.0.1:{server.server_port}/")
            browser.close()
        finally:
            server.shutdown()

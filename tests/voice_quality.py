"""Generate and recognize original test sentences through the public UI."""
from io import BytesIO
import os
from pathlib import Path
import sys
import threading

import numpy as np
import soundfile as sf
from playwright.sync_api import sync_playwright
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from serve_web import Site, ThreadingHTTPServer


def check_defaults(browser,url):
    for width,ram,expected in [(390,8,"ovoz"),(1400,4,"ovoz"),(1400,8,"large")]:
        p=browser.new_page(viewport={"width":width,"height":850})
        p.add_init_script(f"""Object.defineProperty(navigator,'deviceMemory',{{value:{ram}}})
            Object.defineProperty(navigator,'hardwareConcurrency',{{value:8}})""")
        p.goto(url,wait_until="load")
        assert p.input_value("#uzModel")==expected
        assert not p.locator("#voice option[value=jasur_uz]").count()
        assert p.evaluate("document.body.scrollWidth")<=width
        p.close()
    print("PASS mobile and desktop model selection",flush=True)


def run(p,url):
    p.goto(url,wait_until="domcontentloaded")
    p.wait_for_function("() => document.querySelector('#voice').options.length>0")
    p.click("#sayAs summary")
    p.fill("#pronounce","SadoAI=sado ey ay")
    p.fill("#text","SadoAI bugun 3,5 kg va 14:05 ni o‘qiydi.")
    p.click("#sayPreview")
    preview=p.inner_text("#spokenPreview")
    assert 'kilogramm' in preview and 'nol besh' in preview and 'sado ey ay' in preview,preview
    p.fill("#pronounce","")
    p.click("#sayAs summary")
    examples=[
        ("Bugun soat 14:05 da uchrashamiz. Manzilni bilasizmi?",
         "Bugun soat o‘n to‘rt nol beshda uchrashamiz. Manzilni bilasizmi?"),
        ("Ertalab havo ochiq bo‘ladi. Kechqurun esa yomg‘ir yog‘adi.",
         "Ertalab havo ochiq bo‘ladi. Kechqurun esa yomg‘ir yog‘adi."),
        ("Jami 15 kg olma oldim. Sizga necha kilogramm kerak?",
         "Jami o‘n besh kilogramm olma oldim. Sizga necha kilogramm kerak?"),
    ]
    clips=[]
    for style in ['original','natural','calm','story','news']:
        p.select_option("#delivery",style)
        for i,(text,gold) in enumerate(examples):
            if style not in ('original','natural') and i!=1:
                continue
            p.fill('#text',text)
            p.click('#go')
            p.wait_for_function("() => !document.querySelector('#go').disabled",timeout=180000)
            assert p.locator("#out a").count(),p.inner_text("#status")
            with p.expect_download() as download:
                p.click("#out a")
            data=download.value.path().read_bytes()
            wave,rate=sf.read(BytesIO(data))
            peak=np.max(np.abs(wave))
            rms=np.mean(wave**2)**.5
            print('Audio',style,i,rate,round(len(wave)/rate,2),round(peak,4),round(rms,4),flush=True)
            assert rate==24000 and .01<rms<.5 and .05<peak<1 and np.isfinite(wave).all()
            if style!='original':
                assert peak<=.931
            clips.append((style,i,data,gold))
    p.select_option('#uzModel','ovoz')
    for style,i,data,gold in clips:
        p.set_input_files('#clip',{'name':'reading.wav','mimeType':'audio/wav','buffer':data})
        p.click('#transcribe')
        p.wait_for_function("() => !document.querySelector('#transcribe').disabled",timeout=200000)
        result=p.input_value('#script')
        assert result.strip(),p.inner_text('#progress')
        score=p.evaluate("async ([a,b]) => (await import('./quality.mjs')).measure(a,b)",[gold,result])
        print('Roundtrip',style,i,score['edits'],score['total'],result[:145],flush=True)
    from usc_author_holdout import requested, load_samples, run_live_model, MissingFFmpeg
    holdout_samples=None
    if requested(os.environ):
        # Ovoz worker is active; file input changes do not release it.
        try:
            holdout_samples=load_samples()
        except MissingFFmpeg as exc:
            raise RuntimeError(str(exc)) from None
        except Exception as exc:
            raise RuntimeError("Author-test source verification failed: "+type(exc).__name__) from None
        run_live_model(p,"ovoz",holdout_samples)
        # Restore the previous generated test clip before normal region checks.
        p.set_input_files('#clip',{'name':'reading.wav','mimeType':'audio/wav','buffer':clips[-1][2]})
    # Keep comparisons separate from raw ASR. A generated recording is not
    # evidence of dialect accuracy, but exercises the selected decoder path.
    for region in ['tashkent','fergana','khorezm']:
        p.select_option('#region',region)
        p.click('#transcribe')
        p.wait_for_function("() => !document.querySelector('#transcribe').disabled",timeout=120000)
        assert region in p.inner_text('#recognizedBy'),p.inner_text('#progress')
        assert p.input_value('#script').strip()
    assert p.is_visible('#comparePrev') and p.inner_text('#previousText')
    p.fill('#script',p.input_value('#script')+' Qibray Qibray')
    p.click('#useEdits')
    assert p.input_value('#context')=='Qibray'
    p.fill('#context','')
    p.click('#sampleAudio')
    assert not p.is_visible('#comparePrev') and not p.is_visible('#useEdits')
    p.select_option('#region','')
    p.click('#transcribe')
    p.wait_for_function("() => !document.querySelector('#transcribe').disabled",timeout=100000)
    p.click('#quality summary')
    p.fill('#gold','Toshkentdan Samarqandga soat sakkizda jo‘naymiz.')
    p.click('#secondModel')
    p.wait_for_function("() => !document.querySelector('#transcribe').disabled",timeout=320000)
    value=p.input_value('#script')
    print('Large model',value[:140],p.inner_text('#progress'),flush=True)
    assert value.strip() and 'giga-600m' in p.inner_text('#recognizedBy')
    assert p.input_value('#gold').startswith('Toshkentdan') and 'ovoz-220m' in p.inner_text('#previousModel')
    print('PASS region selector and speaker styles',flush=True)
    if holdout_samples is not None:
        run_live_model(p,"large",holdout_samples)
        print('USC_AUTHOR_HOLDOUT PAIR COMPLETE: live workers; model network fallback blocked.',flush=True)


if __name__=='__main__':
    with ThreadingHTTPServer(("127.0.0.1",0),Site) as server, sync_playwright() as pw:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        browser=pw.chromium.launch(channel="chrome")
        try:
            url=f"http://127.0.0.1:{server.server_port}/"
            check_defaults(browser,url)
            run(browser.new_page(viewport={"width":390,"height":844}),url)
        finally:
            browser.close()
            server.shutdown()

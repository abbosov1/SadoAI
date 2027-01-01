"""Browser smoke test against the same loopback launcher used in the README."""
from pathlib import Path
import os
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from serve_web import Site, ThreadingHTTPServer


def compare_audio(page, lang, original):
    """Repeat a public fixture with fixed additive noise. No personal recordings."""
    import io
    import numpy as np
    import soundfile as sf

    reference = {
        "uz": "Toshkentdan Samarqandga soat sakkizda jo‘naymiz.",
        "en": "The train to Samarkand leaves at 8 o'clock.",
        "ru": "Поезд в Самарканд отправляется в 8 часов.",
    }[lang]
    file = Path(__file__).resolve().parents[1] / "webapp" / (lang + ".wav")
    signal, rate = sf.read(file)
    noise = np.random.default_rng(42).standard_normal(signal.shape)
    ratio = np.linalg.norm(signal.ravel()) / np.linalg.norm(noise.ravel())
    mixed = signal + noise * ratio / 10  # global 20 dB SNR before WAV quantization
    mixed /= max(1, np.max(np.abs(mixed)) / .95)
    audio = io.BytesIO()
    sf.write(audio, mixed, rate, format="WAV")
    page.set_input_files("#clip", {"name":"noise.wav","mimeType":"audio/wav","buffer":audio.getvalue()})
    page.click("#transcribe")
    page.wait_for_function("() => !document.getElementById('transcribe').disabled",timeout=300000)
    noisy = page.input_value("#script")
    assert noisy.strip()
    page.check("#denoise")
    page.click("#transcribe")
    page.wait_for_function("() => !document.getElementById('transcribe').disabled",timeout=300000)
    filtered = page.input_value("#script")
    assert filtered.strip() and "Tayyor." in page.inner_text("#progress")
    for condition, text in [("clean", original), ("noise20", noisy), ("filtered", filtered)]:
        stats = page.evaluate("""async ([gold, value]) => {
            const {measure} = await import('./quality.mjs')
            return measure(gold,value)
        }""", [reference,text])
        print("Sample errors",lang,condition,stats["edits"],"/",stats["total"],text[:160],flush=True)


def exercise_docx(page):
    """Generated Word package: literal run text, tabs, breaks and paragraph controls."""
    import io
    import zipfile

    namespace = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    fixtures = [
        ("delimiters",
         "<w:p><w:r><w:t>Narx</w:t></w:r><w:r><w:tab/></w:r>"
         "<w:r><w:t>500</w:t></w:r><w:r><w:br/></w:r>"
         "<w:r><w:t>dollar</w:t><w:cr/><w:t>Jami</w:t></w:r></w:p>",
         "Narx 500 dollar Jami"),
        ("split-runs",
         '<w:p><w:r><w:t>Tosh</w:t></w:r><w:r><w:t>kent</w:t></w:r>'
         '<w:r><w:t xml:space="preserve"> shahar</w:t></w:r></w:p>',
         "Toshkent shahar"),
        ("paragraphs",
         "<w:p><w:r><w:t>bir</w:t></w:r></w:p>"
         "<w:p><w:r><w:t>ikki</w:t></w:r></w:p>", "bir ikki"),
        ("tab-stop",
         '<w:p><w:pPr><w:tabs><w:tab w:val="left" w:pos="1440"/></w:tabs></w:pPr>'
         "<w:r><w:t>Tosh</w:t></w:r><w:r><w:t>kent</w:t></w:r></w:p>",
         "Toshkent"),
    ]
    for name, body, expected in fixtures:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as doc:
            doc.writestr("[Content_Types].xml",
                         '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                         '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                         '<Override PartName="/word/document.xml" '
                         'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                         '</Types>')
            doc.writestr("_rels/.rels",
                         '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                         '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
                         'Target="word/document.xml"/></Relationships>')
            doc.writestr("word/document.xml",
                         f'<w:document xmlns:w="{namespace}"><w:body>{body}</w:body></w:document>')
        page.set_input_files("#documentFile", {"name": name + ".docx",
                                             "mimeType": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                                             "buffer": buf.getvalue()})
        page.wait_for_function("() => !document.getElementById('documentFile').disabled", timeout=45000)
        actual = page.input_value("#text")
        assert actual == expected, (name, actual, expected)
        print("DOCX Word run regression", name, "OK", flush=True)


def exercise_cyrillic_currency_preview(page):
    """Native browser preview only: no TTS inference or new audio/model assets."""
    fixes = [
        ("Нархи 12,345,678 сўм.", "narxi oʻn ikki million uch yuz qirq besh ming olti yuz yetmish sakkiz soʻm."),
        ("Нархи 12.345.678 сўм.", "narxi oʻn ikki million uch yuz qirq besh ming olti yuz yetmish sakkiz soʻm."),
        ("Нархи 12,345,678 доллар.", "narxi oʻn ikki million uch yuz qirq besh ming olti yuz yetmish sakkiz dollar."),
        ("Нархи 12.345.678 евро.", "narxi oʻn ikki million uch yuz qirq besh ming olti yuz yetmish sakkiz yevro."),
        ("НАРХИ 12,345,678 СЎМ.", "narxi oʻn ikki million uch yuz qirq besh ming olti yuz yetmish sakkiz soʻm."),
        ("Нархи 12,345,678 Сўм.", "narxi oʻn ikki million uch yuz qirq besh ming olti yuz yetmish sakkiz soʻm."),
        ("Нархи −12,345,678 сўм.", "narxi minus oʻn ikki million uch yuz qirq besh ming olti yuz yetmish sakkiz soʻm."),
    ]
    controls = [
        ("Narxi 12,345,678 so‘m.", "narxi oʻn ikki million uch yuz qirq besh ming olti yuz yetmish sakkiz soʻm."),
        ("Narxi 12.345.678 so‘m.", "narxi oʻn ikki million uch yuz qirq besh ming olti yuz yetmish sakkiz soʻm."),
        ("Нархи 4.5 сўм.", "narxi toʻrt butun oʻndan besh soʻm."),
        ("Нархи 12,345 сўм.", "narxi oʻn ikki butun mingdan uch yuz qirq besh soʻm."),
        ("Нархи 12,345.678 сўм.", "narxi oʻn ikki butun mingdan uch yuz qirq besh,olti yuz yetmish sakkiz soʻm."),
        ("Нархи 12.123.45.67 сўм.", "narxi oʻn ikki.yuz yigirma uch.qirq besh.oltmish yetti soʻm."),
        ("Нархи 192.168.123.100 сўм.", "narxi yuz toʻqson ikki.yuz oltmish sakkiz.yuz yigirma uch.yuz soʻm."),
        ("Нархи 123.456.789.123 сўм.", "narxi yuz yigirma uch.toʻrt yuz ellik olti.yetti yuz sakson toʻqqiz.yuz yigirma uch soʻm."),
        ("Нархи 12,345,678 сўмлик.", "narxi oʻn ikki butun mingdan uch yuz qirq besh,olti yuz yetmish sakkiz soʻmlik."),
        ("Нархи 12 345 678 сўм.", "narxi oʻn ikki million uch yuz qirq besh ming olti yuz yetmish sakkiz soʻm."),
        ("Soat 14:05 da.", "soat oʻn toʻrt, nol beshda."),
        ("ID12,345,678 сўм.", "id12,uch yuz qirq besh butun mingdan olti yuz yetmish sakkiz soʻm."),
        ("Narxi 12,345,678 SO‘M.", "narxi oʻn ikki butun mingdan uch yuz qirq besh,olti yuz yetmish sakkiz soʻm."),
    ]
    initial_text = page.input_value("#text")
    initial_style = page.input_value("#delivery")
    initial_dictionary = page.input_value("#pronounce")
    was_open = page.locator("#sayAs").evaluate("node => node.open")
    if not was_open:
        page.click("#sayAs summary")
    try:
        page.fill("#pronounce", "")
        for style in ("natural", "calm", "story", "news"):
            page.select_option("#delivery", style)
            for source, expected in fixes:
                page.fill("#text", source)
                page.click("#sayPreview")
                actual = page.inner_text("#spokenPreview")
                assert actual == expected, (style, source, actual, expected)
        page.select_option("#delivery", "natural")
        for source, expected in controls:
            page.fill("#text", source)
            page.click("#sayPreview")
            actual = page.inner_text("#spokenPreview")
            assert actual == expected, (source, actual, expected)
        page.fill("#pronounce", "сўм=валюта")
        page.fill("#text", "Нархи 12,345,678 сўм.")
        page.click("#sayPreview")
        assert page.inner_text("#spokenPreview") == "narxi oʻn ikki million uch yuz qirq besh ming olti yuz yetmish sakkiz valyuta."
    finally:
        page.fill("#pronounce", initial_dictionary)
        page.select_option("#delivery", initial_style)
        page.fill("#text", initial_text)
        if not was_open:
            page.click("#sayAs summary")
    print("Cyrillic currency preview: 28 style cases, 13 legacy controls, dictionary OK", flush=True)


def exercise_wer_trial_counts(browser, base):
    """Actual Chromium file decoding/reporting, controlled ASR worker replies."""
    import io
    import math
    import struct
    import wave

    page = browser.new_page(accept_downloads=True, viewport={"width": 390, "height": 844})
    # No external model, sample or runtime fetch for this controlled experiment.
    def route(request):
        url = request.request.url
        if not url.startswith(base) or url.split("?")[0].endswith((".wav", ".wasm")):
            request.abort()
        else:
            request.continue_()

    page.route("**/*", route)
    page.add_init_script("""window.__werCalls=[];window.__werMode='perfect';
      window.Worker=class{
        constructor(url){
          if(!url.pathname.endsWith('/ovoz-asr.mjs'))throw Error('Unexpected fixture worker')
          this.path=url.pathname+url.search;this.stopped=false
        }
        postMessage(data){
          if(this.stopped||!(data.arr instanceof Float32Array)||data.arr.length!==16000)throw Error('Unexpected fixture PCM')
          const pcm=Array.from(data.arr.slice(0,128),x=>Math.round(x*10000)).join(',')
          window.__werCalls.push({worker:this.path,pcm})
          const mode=window.__werMode
          if(mode==='hold')return
          const text=mode==='empty'?'':mode==='wrong'?'uch tort':'ikki soz'
          const result={text,chunks:text?[{text,timestamp:[0,1]}]:[]}
          queueMicrotask(()=>this.onmessage?.({data:mode==='error'?{error:'synthetic ASR failure'}:{result}}))
        }
        terminate(){this.stopped=true}
      }""")
    try:
        page.goto(base, wait_until="networkidle", timeout=45000)
        loc = page.locator
        loc("#audioLang").select_option("uz")
        loc("#uzModel").select_option("ovoz")
        loc("#denoise").uncheck()
        loc("#quality summary").click()
        loc("#condition").select_option("clean")
        loc("#normalize").check()
        assert "noyob audiolar soni emas" in loc("#quality small").inner_text()
        assert "avvalgi bahoni almashtiradi" in loc("#quality small").inner_text()

        def select(name, frequency):
            buf = io.BytesIO()
            with wave.open(buf, "wb") as f:
                f.setnchannels(1)
                f.setsampwidth(2)
                f.setframerate(16000)
                f.writeframes(struct.pack("<16000h", *(int(6000*math.sin(2*math.pi*frequency*i/16000)) for i in range(16000))))
            loc("#clip").set_input_files({"name": name+".wav", "mimeType": "audio/wav", "buffer": buf.getvalue()})

        def calls():
            return page.evaluate("()=>window.__werCalls")

        def wait_idle():
            page.wait_for_function("()=>!document.getElementById('transcribe').disabled && document.getElementById('stopUz').hidden", timeout=30000)

        def run(mode):
            count = len(calls())
            page.evaluate("(v)=>window.__werMode=v", mode)
            loc("#transcribe").click()
            wait_idle()
            assert len(calls()) == count+1

        def score(reference="ikki soz"):
            loc("#gold").fill(reference)
            loc("#qualityRun").click()
            return loc("#qualityScore").inner_text()

        def export():
            with page.expect_download() as dl:
                loc("#qualityCSV").click()
            return dl.value.path().read_bytes()

        def state():
            return loc("#recognizedBy").get_attribute("data-outcome")

        header = b"lang,model,condition,normalized,clips,words,errors,substitutions,deletions,insertions,wer"
        perfect = b"uz,ovoz-220m,clean,true,9,18,0,0,0,0,0.000000"
        combined = b"uz,ovoz-220m,clean,true,10,20,2,2,0,0,0.100000"
        # Nine runs without reselecting the first file; a different second
        # file has two substitutions. The legacy CSV must remain identical.
        select("a", 350)
        for n in range(1, 10):
            run("perfect")
            assert state() == "completed" and "WER 0.00%" in score()
            assert f"{n} ta baholangan tanish urinishi" in loc("#aggregate").inner_text()
        assert export() == b"\r\n".join([header, perfect])
        select("b", 470)
        run("wrong")
        assert "WER 100.00%" in score()
        assert "10 ta baholangan tanish urinishi · WER 10.00%" in loc("#aggregate").inner_text()
        expected = b"\r\n".join([header, combined])
        assert export() == expected
        # Re-score changes the same ID, including group changes, never its count.
        assert "WER 0.00%" in score("uch tort")
        assert export() == b"\r\n".join([header, b"uz,ovoz-220m,clean,true,10,20,0,0,0,0,0.000000"])
        assert "WER 100.00%" in score() and export() == expected
        loc("#condition").select_option("noise")
        score()
        noisy = b"uz,ovoz-220m,noise,true,1,2,2,2,0,0,1.000000"
        assert export() == b"\r\n".join([header, perfect, noisy])
        loc("#normalize").uncheck()
        score()
        assert export() == b"\r\n".join([header, perfect, noisy.replace(b"true", b"false")])
        loc("#normalize").check()
        loc("#condition").select_option("clean")
        score()
        assert export() == expected and len(calls()) == 10
        # Same recording, a different model/settings remain a separate group.
        loc("#uzModel").select_option("large")
        loc("#condition").select_option("noise")
        run("perfect")
        score()
        large = b"uz,giga-600m,noise,true,1,2,0,0,0,0,0.000000"
        assert export() == b"\r\n".join([header, combined, large])
        assert "giga-600m · noise · tenglashtirilgan · 1 ta baholangan tanish urinishi" in loc("#aggregate").inner_text()
        pair = export()
        # No new score for failed or cancelled runs, stale SRT disabled.
        run("error")
        assert state() == "failed" and "yakunlanmagan" in score()
        assert loc("#subtitles").is_hidden() and export() == pair
        count = len(calls())
        page.evaluate("()=>window.__werMode='hold'")
        loc("#transcribe").click()
        page.wait_for_function("n=>window.__werCalls.length===n+1 && !document.getElementById('stopUz').hidden", arg=count, timeout=30000)
        assert state() == "running"
        loc("#stopUz").click()
        wait_idle()
        assert state() == "cancelled" and "yakunlanmagan" in score() and export() == pair
        # Completed-empty is a scored trial only with a nonblank reference.
        run("empty")
        assert state() == "completed-empty" and loc("#subtitles").is_hidden()
        assert "WER hisoblanmaydi" in score("") and export() == pair
        assert "WER 100.00%" in score()
        large_blank = b"uz,giga-600m,noise,true,2,4,2,0,2,0,0.500000"
        assert export() == b"\r\n".join([header, combined, large_blank])
        loc("#script").fill("ikki soz")
        assert "WER 100.00%" in score() and export() == b"\r\n".join([header, combined, large_blank])
        # File selection clears original result; manual text must not add a trial.
        select("manual", 620)
        loc("#script").fill("4.5")
        result = score("−4.5%")
        assert "WER 0.00%" in result and "Raqamlar yozuvi farq qiladi" in result
        assert export() == b"\r\n".join([header, combined, large_blank])
        loc("#resetStats").click()
        assert loc("#qualityCSV").is_disabled() and not loc("#aggregate").inner_text()
        assert "WER 0.00%" in score("4.5") and loc("#qualityCSV").is_disabled()
        actual = calls()
        assert len(actual) == 14
        assert all(c["pcm"] == actual[0]["pcm"] for c in actual[:9])
        assert actual[9]["pcm"] != actual[0]["pcm"]
        assert all(c["pcm"] == actual[9]["pcm"] for c in actual[9:])
        assert all(c["worker"] == "/ovoz-asr.mjs" for c in actual[:10])
        assert all(c["worker"] == "/ovoz-asr.mjs?size=600" for c in actual[10:])
        print("WER trials: two input recordings, 9+1 scored trials, 20 words/2 substitutions, 10% WER; exact CSV, re-score/group migration, separate model, failed/cancelled/empty/manual/reset OK; 14 controlled replies/requests, actual Chromium WAV decoding, no model inference", flush=True)
    finally:
        page.close()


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
    page.fill("#script", "4.5")
    page.fill("#gold", "−4.5%")
    page.click("#qualityRun")
    assert "WER 0.00%" in page.inner_text("#qualityScore")
    assert "Raqamlar yozuvi farq qiladi" in page.inner_text("#qualityScore")
    exercise_cyrillic_currency_preview(page)
    page.click("#go")
    page.click("#stopVoice")
    page.wait_for_function("() => !document.getElementById('go').disabled")
    assert page.is_hidden("#stopVoice") and page.is_enabled("#mic")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2")
    page.click("#mic")
    page.wait_for_function("() => document.querySelector('#mic').textContent === 'To‘xtatish'")
    page.wait_for_timeout(650)
    page.click("#mic")
    page.wait_for_function("() => document.querySelector('#listen').src.startsWith('blob:')")
    assert page.is_enabled("#transcribe")
    page.click("#sampleAudio")
    page.click("#books summary")
    exercise_docx(page)
    if os.environ.get("SADO_MODELS") != "1":
        return
    import io
    from reportlab.pdfgen.canvas import Canvas
    pdf = io.BytesIO()
    canvas = Canvas(pdf)
    canvas.drawString(100, 600, "Salom PDF")
    canvas.save()
    for ext, content in [("txt", b"Salom TXT"), ("pdf", pdf.getvalue())]:
        page.set_input_files("#documentFile", {"name": "example."+ext, "mimeType":"application/octet-stream","buffer":content})
        page.wait_for_function("() => !document.getElementById('documentFile').disabled", timeout=45000)
        print("Studio import",ext,page.inner_text("#readHint"),flush=True)
        assert "Salom "+ext.upper() in page.input_value("#text")
    page.fill("#script","Galdim!")
    page.click("#glossary summary")
    page.select_option("#region","khorezm")
    page.click("#reviewText")
    page.click("#adoptWords")
    assert page.input_value("#script") == "Keldim!"
    page.click("#liveTools summary")
    page.click("#live")
    page.wait_for_function("() => document.querySelector('#progress').textContent.includes('Tinglayapman')",timeout=12000)
    page.click("#finishLive")
    page.wait_for_function("() => !document.getElementById('live').disabled",timeout=15000)
    assert page.is_enabled("#mic")
    page.fill("#text","Assalomu alaykum! Bugun Toshkentda havo ochiq.")
    page.select_option("#voice","personal")
    page.click("#go")
    assert "roziligini" in page.inner_text("#status")
    page.select_option("#voice","man")
    page.click("#go")
    page.wait_for_function("() => !document.querySelector('#go').disabled",timeout=300000)
    print("OpenVoice",page.inner_text("#status"),flush=True)
    assert page.locator("#out audio").count() == 1
    page.wait_for_function("() => document.querySelector('#out audio').duration>0")
    print("OpenVoice seconds",page.locator("#out audio").evaluate("el=>el.duration"),flush=True)
    with page.expect_download() as generated:
        page.locator("#out a").click()
    source = generated.value.path().read_bytes()
    page.select_option("#voice", "personal")
    page.set_input_files("#reference", {"name":"synthetic.wav","mimeType":"audio/wav","buffer":source})
    page.check("#consent")
    page.fill("#text","Yangi ovoz namunasi tayyor.")
    page.click("#go")
    page.wait_for_function("() => !document.querySelector('#go').disabled",timeout=240000)
    print("Studio reference",page.inner_text("#status"),flush=True)
    assert page.locator("#out audio").count() == 1
    assert not page.input_value("#reference") and not page.is_checked("#consent")
    page.click("#forget")
    assert page.input_value("#reference") == "" and not page.is_checked("#consent")
    page.select_option("#voice","uz")
    page.fill("#text","Assalomu alaykum, bugun havo ochiq. " * 9)
    page.click("#go")
    page.wait_for_function("() => !document.querySelector('#go').disabled",timeout=240000)
    page.wait_for_function("() => document.querySelector('#out audio')?.duration > 10",timeout=6000)
    print("Studio long WAV",page.locator("#out audio").evaluate("el=>el.duration"),flush=True)
    failures = []
    for kind, lang in [("tts","uz"),("tts","ru"),("tts","en"),("asr","en"),("asr","ru"),("base","ru"),("asr","uz"),("translation","uz")]:
        page.goto(base, wait_until="domcontentloaded")
        page.locator("#qualityRun").wait_for(state="attached")
        page.select_option("#lang" if kind == "tts" else "#audioLang", lang)
        compare = kind == "asr"
        if kind == "base":
            page.select_option("#asrSize", "base")
            print("Testing Whisper Base", flush=True)
            kind = "asr"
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
                page.click("#listening summary")
                page.select_option("#clarity", "4")
                page.select_option("#natural", "3")
                page.click("#rateVoice")
                assert not page.is_disabled("#ratings")
                print("audio seconds", page.locator("#out audio").evaluate("a => a.duration"), flush=True)
            else:
                value = page.input_value("#script" if kind == "asr" else "#translated")
                print(kind, lang, value[:160], flush=True)
                assert value.strip()
                if kind == "asr":
                    assert page.is_visible("#subtitles")
                    page.locator("#quality summary").click()
                    page.fill("#gold", value)
                    page.fill("#script", "Edited words")
                    page.click("#qualityRun")
                    assert "WER 0.00%" in page.inner_text("#qualityScore")
                    assert "1 ta baholangan tanish urinishi" in page.inner_text("#aggregate")
                    with page.expect_download() as download:
                        page.click("#subtitles")
                    subtitle = download.value.path().read_text()
                    assert " --> " in subtitle and "Edited words" not in subtitle
                    page.click("#editSrt summary")
                    page.locator("#cues textarea").first.fill("Review")
                    with page.expect_download() as download:
                        page.click("#editedSrt")
                    reviewed = download.value.path().read_text()
                    assert "Review" in reviewed and reviewed.splitlines()[1] == subtitle.splitlines()[1]
                    page.click("#useCues")
                    assert page.input_value("#script").startswith("Review")
                    with page.expect_download() as download:
                        page.click("#qualityCSV")
                    csv = download.value.path().read_text()
                    assert lang + "," in csv and "Review" not in csv
                    if compare:
                        compare_audio(page, lang, value)
                        if lang == "uz":
                            page.click("#sampleAudio")
                            page.uncheck("#denoise")
                            page.fill("#context","Toshkent, Samarqand, Buxoro, Farg‘ona")
                            page.click("#transcribe")
                            page.wait_for_function("() => !document.getElementById('transcribe').disabled",timeout=300000)
                            print("Studio context",page.input_value("#script"),flush=True)
                            assert page.input_value("#script").strip()
                else:
                    page.evaluate("() => document.querySelector('#translated').value='long translation '.repeat(20).trim()")
                    page.get_by_text("Ovozga o‘tkazish",exact=True).click()
                    assert page.input_value("#text") == ("long translation "*20).strip()
                    page.fill("#script","New sentence")
                    assert not page.input_value("#translated")
        except Exception as exc:
            failures.append((kind, lang))
            print("ERROR", type(exc).__name__,str(exc)[:150], page.locator("#status" if kind=="tts" else "#progress").inner_text(),flush=True)
    assert not failures, failures


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 0), Site) as server, sync_playwright() as playwright:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            browser = playwright.chromium.launch(channel="chrome", headless=True,
                args=["--use-fake-device-for-media-stream","--use-fake-ui-for-media-stream"])
            base = f"http://127.0.0.1:{server.server_port}/"
            exercise_wer_trial_counts(browser, base)
            exercise(browser.new_page(viewport={"width":390,"height":844}), base)
            browser.close()
        finally:
            server.shutdown()

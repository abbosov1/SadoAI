"""Local SadoAI speech API and optional Telegram long-poll client.

Run with python studio_service.py. Only localhost is served. A fresh page per
request makes the same tested browser engines usable without a GPU or PyTorch.
"""
import argparse
import asyncio
import contextlib
import getpass
import os
import secrets
import threading
from typing import Literal

import httpx
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Response, UploadFile
from pydantic import BaseModel, Field

from serve_web import Site, ThreadingHTTPServer

Lang = Literal["uz", "ru", "en"]
Style = Literal["natural","calm","story","news","original"]
Region = Literal["general","tashkent","fergana","khorezm"]
LANG = {"uz":"uzn_Latn","en":"eng_Latn","ru":"rus_Cyrl"}
VOICES = {"uz":"uz","ru":"ru","en":"af_heart"}


class Text(BaseModel):
    text: str = Field(min_length=1, max_length=12000)
    lang: Lang = "uz"
    style: Style = "natural"
    voice: Literal["default","man","woman"] = "default"


class Translation(BaseModel):
    text: str = Field(min_length=1, max_length=1200)
    lang: Lang = "uz"
    target: Lang = "en"


class Engine:
    def __init__(self):
        self.lock = asyncio.Lock()

    @contextlib.asynccontextmanager
    async def run(self):
        from playwright.async_api import async_playwright
        async with async_playwright() as pw, contextlib.AsyncExitStack() as stack:
            server = stack.enter_context(ThreadingHTTPServer(("127.0.0.1",0),Site))
            self.base = "http://127.0.0.1:%s/" % server.server_port
            threading.Thread(target=server.serve_forever,daemon=True).start()
            stack.callback(server.shutdown)
            browser = await pw.chromium.launch(channel=os.getenv("SADO_BROWSER") or None, headless=True)
            self.context = await browser.new_context(accept_downloads=True)
            try:
                yield self
            finally:
                await browser.close()

    @contextlib.asynccontextmanager
    async def page(self):
        try:
            await asyncio.wait_for(self.lock.acquire(), timeout=20)
        except TimeoutError as exc:
            raise HTTPException(503,"Model band, qayta urinib ko‘ring.") from exc
        try:
            page = await self.context.new_page()
            try:
                await page.goto(self.base, wait_until="domcontentloaded")
                await page.wait_for_function("() => document.querySelector('#voice').options.length>0")
                yield page
            finally:
                await page.close()
        finally:
            self.lock.release()

    async def action(self,p,button):
        await p.click("#"+button)
        await p.wait_for_function("id => !document.getElementById(id).disabled",arg=button,timeout=900000)

    async def speak(self,text,lang,voice="default",ref=None,style="natural"):
        if not text.strip() or lang not in LANG or len(text)>12000:
            raise HTTPException(422,"Matn va tilni tekshiring.")
        if (ref or (voice!="default" and lang!="en")) and len(text)>240:
            raise HTTPException(422,"Tembrni moslash uchun 240 belgi chegarasi bor.")
        async with self.page() as p:
            await p.select_option("#lang",lang)
            if lang=="uz":
                await p.select_option("#delivery",style)
            preset = VOICES[lang] if voice=="default" else voice
            if lang=="en" and voice!="default":
                preset = "am_michael" if voice=="man" else "af_heart"
            await p.select_option("#voice","personal" if ref else preset)
            if ref:
                await p.set_input_files("#reference",ref)
                await p.check("#consent")
            await p.fill("#text",text)
            await self.action(p,"go")
            if not await p.locator("#out a").count():
                raise HTTPException(422,await p.inner_text("#status"))
            async with p.expect_download() as download:
                await p.click("#out a")
            path = await (await download.value).path()
            return path.read_bytes()

    async def hear(self,audio,lang,context="",region="general",model="ovoz"):
        async with self.page() as p:
            await p.select_option("#audioLang",lang)
            if lang=="uz":
                await p.select_option("#uzModel",model)
                await p.select_option("#region",region if region!="general" else "")
            if context and lang=="uz":
                await p.fill("#context",context)
            await p.set_input_files("#clip",audio)
            await self.action(p,"transcribe")
            text = await p.input_value("#script")
            if not text.strip():
                raise HTTPException(422,await p.inner_text("#progress"))
            async with p.expect_download() as download:
                await p.click("#subtitles")
            path = await (await download.value).path()
            return {"text":text,"srt":path.read_text()}

    async def translate(self,text,lang,target):
        async with self.page() as p:
            await p.select_option("#audioLang",lang)
            await p.select_option("#to",LANG[target])
            await p.fill("#script",text)
            await self.action(p,"translate")
            value = await p.input_value("#translated")
            if not value:
                raise HTTPException(422,await p.inner_text("#progress"))
            return value


async def uploaded(audio,mb):
    data = await audio.read(mb*1024*1024+1)
    if not data or len(data)>mb*1024*1024:
        raise HTTPException(413,f"1 baytdan {mb} MB gacha fayl tanlang.")
    return {"name":"recording.wav","buffer":data,"mimeType":audio.content_type or "audio/wav"}


def create_app(engine,key):
    if len(key)<24:
        raise ValueError("SADO_API_KEY kamida 24 belgi bo‘lishi kerak.")
    def authorize(authorization:str=Header(default="")):
        if not secrets.compare_digest(authorization.encode(),("Bearer "+key).encode()):
            raise HTTPException(401,"API kalitini tekshiring.")
    app=FastAPI(title="SadoAI",dependencies=[Depends(authorize)])

    @app.get("/health")
    async def health():
        return {"status":"ready","languages":list(LANG)}

    @app.post("/v1/speech")
    async def speech(payload:Text):
        wav=await engine.speak(payload.text,payload.lang,payload.voice,style=payload.style)
        return Response(wav,media_type="audio/wav")

    @app.post("/v1/clone")
    async def clone(text:str=Form(...,max_length=240),lang:Lang=Form("uz"),
                    consent:bool=Form(False),audio:UploadFile=File(...)):
        if not consent:
            raise HTTPException(422,"Ovoz egasining roziligi talab qilinadi.")
        wav=await engine.speak(text,lang,ref=await uploaded(audio,8))
        return Response(wav,media_type="audio/wav",headers={"X-Sado-Audio":"synthetic"})

    @app.post("/v1/transcribe")
    async def transcribe(audio:UploadFile=File(...),lang:Lang=Form("uz"),
                         context:str=Form("",max_length=160),region:Region=Form("general"),
                         model:Literal["ovoz","large","whisper"]=Form("ovoz")):
        if region!="general" and (lang!="uz" or model=="whisper"):
            raise HTTPException(422,"Sheva uchun Ovoz STT yoki GigaAM modelini tanlang.")
        return await engine.hear(await uploaded(audio,30),lang,context,region,model)

    @app.post("/v1/translate")
    async def translate(payload:Translation):
        return {"text":await engine.translate(payload.text,payload.lang,payload.target)}
    return app


HELP=("SadoAI · /uz matn, /ru текст, /en text — WAV. Tilni tanlash uchun /lang uz. "
      "Sheva uchun /region tashkent, fergana, khorezm yoki general. "
      "Ovozli xabar yuborsangiz matnga aylantiraman. Tarjima uchun /to en matn. "
      "Xabarlar Telegram va bot ishlayotgan kompyuter orqali o‘tadi. Maxfiy ma’lumot yubormang.")


class Bot:
    def __init__(self,engine,token,permitted):
        self.engine=engine
        self.base="https://api.telegram.org/bot"+token+"/"
        self.files="https://api.telegram.org/file/bot"+token+"/"
        self.permitted=permitted
        self.lang={}
        self.regions={}

    async def call(self,method,files=None,**data):
        response=await self.client.post(self.base+method,data=data,files=files)
        if response.status_code in (401,404):
            raise PermissionError("BotFather tokenini tekshiring.")
        if response.status_code==409:
            raise PermissionError("Bot boshqa ulanishda ishlayapti. Webhook yoki ikkinchi jarayonni tekshiring.")
        response.raise_for_status()
        value=response.json()
        if not value.get("ok"):
            raise ValueError("Telegram API")
        return value["result"]

    async def handle(self,message):
        chat=message.get("chat",{})
        cid=chat.get("id")
        if chat.get("type")!="private" or cid not in self.permitted:
            return
        async def reply(message):
            await self.call("sendMessage",chat_id=cid,text=message)
        lang=self.lang.get(cid,"uz")
        clip=message.get("voice") or message.get("audio")
        text=message.get("text","").strip()
        if clip:
            if clip.get("file_size",0)>10*1024*1024 or clip.get("duration",0)>180:
                return await reply("3 daqiqa va 10 MB gacha ovoz yuboring.")
            meta=await self.call("getFile",file_id=clip["file_id"])
            if meta.get("file_size",0)>10*1024*1024:
                return await reply("Fayl juda katta.")
            audio=await self.client.get(self.files+meta["file_path"])
            audio.raise_for_status()
            answer=await self.engine.hear({"name":"message.ogg","buffer":audio.content,
                "mimeType":clip.get("mime_type","audio/ogg")},lang,region=self.regions.get(cid,"general") if lang=="uz" else "general")
            for start in range(0,len(answer["text"]),3500):
                await reply(answer["text"][start:start+3500])
            return
        cmd,_,value=text.partition(" ")
        if cmd=="/region" and value in ("general","tashkent","fergana","khorezm"):
            self.lang[cid]="uz"
            self.regions[cid]=value
            return await reply("O‘zbekcha · "+value)
        if cmd=="/lang" and value in LANG:
            self.lang[cid]=value
            return await reply("Til · "+value)
        if cmd=="/to":
            target,_,content=value.partition(" ")
            if target not in LANG or target==lang or not 0<len(content)<=1200:
                return await reply(HELP)
            return await reply((await self.engine.translate(content,lang,target))[:3900])
        if cmd in ("/en","/uz","/ru"):
            lang=cmd[1:]
            text=value.strip()
        elif cmd.startswith("/"):
            return await reply(HELP)
        if not 0<len(text)<=1000:
            return await reply(HELP)
        wav=await self.engine.speak(text,lang)
        await self.call("sendDocument",chat_id=cid,files={"document":("sadoai.wav",wav,"audio/wav")})

    async def poll(self):
        offset=0
        async with httpx.AsyncClient(timeout=60) as self.client:
            await self.call("getMe")
            print("SadoAI Telegram bot ishga tushdi.",flush=True)
            while True:
                try:
                    updates=await self.call("getUpdates",offset=offset,timeout=30,allowed_updates='["message"]')
                    for update in updates:
                        offset=update["update_id"]+1
                        msg=update.get("message",{})
                        try:
                            await self.handle(msg)
                        except PermissionError:
                            raise
                        except Exception:
                            if msg.get("chat",{}).get("id") in self.permitted:
                                await self.call("sendMessage",chat_id=msg["chat"]["id"],text="Amal bajarilmadi. Qisqaroq namuna bilan qayta sinang.")
                except (httpx.HTTPError,ValueError):
                    await asyncio.sleep(5)


async def main():
    import uvicorn
    args=argparse.ArgumentParser()
    args.add_argument("--telegram",action="store_true")
    opts=args.parse_args()
    token=os.getenv("SADO_TELEGRAM_TOKEN","")
    allowed=os.getenv("SADO_TELEGRAM_USERS","")
    if opts.telegram:
        token=token or getpass.getpass("BotFather tokeni: ")
        allowed=allowed or input("Ruxsatli Telegram ID (vergul bilan): ")
        if not token or not allowed.strip():
            raise SystemExit("Token va foydalanuvchi ID kerak.")
    key=os.getenv("SADO_API_KEY")
    if not key and not opts.telegram:
        key=getpass.getpass("API uchun maxfiy kalit (24+ belgi): ")
    async with Engine().run() as engine:
        jobs=[]
        if key:
            app=create_app(engine,key)
            jobs.append(uvicorn.Server(uvicorn.Config(app,host="127.0.0.1",port=8914,access_log=False)).serve())
        if opts.telegram:
            jobs.append(Bot(engine,token,{int(x.strip()) for x in allowed.split(",")}).poll())
        tasks=[asyncio.create_task(job) for job in jobs]
        done,pending=await asyncio.wait(tasks,return_when=asyncio.FIRST_COMPLETED)
        for t in pending:t.cancel()
        for t in done:t.result()


if __name__=="__main__":
    try:asyncio.run(main())
    except httpx.HTTPError:
        raise SystemExit("Telegram bilan bog‘lanib bo‘lmadi. Tarmoq va bot sozlamalarini tekshiring.") from None
    except (KeyboardInterrupt,PermissionError) as exc:
        print(str(exc))

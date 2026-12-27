"""Offline service contracts and a real, opt-in loopback browser job."""
import asyncio
import os
from pathlib import Path
import secrets
import sys
import unittest
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from studio_service import Bot, create_app, Engine


class Service(unittest.TestCase):
    def test_private_bot(self):
        engine=AsyncMock()
        engine.speak.return_value=b"WAV"
        bot=Bot(engine,"test-only",{12})
        bot.call=AsyncMock()
        async def scenario():
            for cid,kind in [(11,"private"),(12,"group")]:
                await bot.handle({"chat":{"id":cid,"type":kind},"text":"Salom"})
            bot.call.assert_not_called()
            chat={"id":12,"type":"private"}
            await bot.handle({"chat":chat,"text":"/lang en"})
            await bot.handle({"chat":chat,"text":"Hello"})
            engine.speak.assert_awaited_once_with("Hello","en")
            self.assertEqual(bot.call.await_args.args[0],"sendDocument")
            engine.translate.return_value="Salom"
            await bot.handle({"chat":chat,"text":"/to uz Hello"})
            engine.translate.assert_awaited_once_with("Hello","en","uz")
            await bot.handle({"chat":chat,"text":"/uz Qalaysiz?"})
            engine.speak.assert_awaited_with("Qalaysiz?","uz")
            await bot.handle({"chat":chat,"text":"/region fergana"})
            self.assertEqual((bot.lang[12],bot.regions[12]),("uz","fergana"))
        asyncio.run(scenario())

    def test_service(self):
        engine=AsyncMock()
        engine.speak.return_value=b"RIFF"
        engine.hear.return_value={"text":"hello","srt":"1"}
        engine.translate.return_value="hello"
        key=secrets.token_urlsafe(36)
        with TestClient(create_app(engine,key)) as c:
            self.assertEqual(c.get("/health").status_code,401)
            c.headers.update({"Authorization":"Bearer "+key})
            self.assertEqual(c.get("/health").status_code,200)
            self.assertEqual(c.post("/v1/speech",json={"text":"Hello","lang":"en"}).content,b"RIFF")
            clip={"audio":("demo.wav",b"data","audio/wav")}
            self.assertEqual(c.post("/v1/clone",files=clip,data={"text":"Hello"}).status_code,422)
            self.assertEqual(c.post("/v1/clone",files=clip,data={"text":"Hello","consent":"true"}).content,b"RIFF")
            self.assertEqual(c.post("/v1/transcribe",files=clip).json()["text"],"hello")
            self.assertEqual(c.post("/v1/transcribe",files=clip,data={"region":"khorezm"}).status_code,200)
            self.assertEqual(engine.hear.await_args.args[3:],("khorezm","ovoz"))
            self.assertEqual(c.post("/v1/transcribe",files=clip,data={"region":"tashkent","model":"large"}).status_code,200)
            self.assertEqual(engine.hear.await_args.args[3:],("tashkent","large"))
            self.assertEqual(c.post("/v1/transcribe",files=clip,data={"region":"tashkent","lang":"en"}).status_code,422)
            self.assertEqual(c.post("/v1/speech",json={"text":"Salom","style":"calm"}).status_code,200)
            self.assertEqual(engine.speak.await_args.kwargs["style"],"calm")
            self.assertEqual(c.post("/v1/translate",json={"text":"Salom"}).json()["text"],"hello")

    @unittest.skipUnless(os.environ.get("SADO_MODELS")=="1","needs browser assets")
    def test_engine(self):
        async def verify():
            async with Engine().run() as engine:
                wav=await engine.speak("Salom, do‘stlar!","uz")
                self.assertEqual(wav[:4],b"RIFF")
                self.assertGreater(len(wav),1000)
                sample=Path(__file__).resolve().parents[1]/"webapp"/"en.wav"
                result=await engine.hear({"name":"english.wav","mimeType":"audio/wav","buffer":sample.read_bytes()},"en")
                self.assertIn("train",result["text"].lower())
                self.assertIn(" --> ",result["srt"])
                answer=await engine.translate("Bugun Toshkentda havo yaxshi.","uz","en")
                self.assertTrue(answer.strip())
        asyncio.run(verify())


if __name__=="__main__":
    unittest.main(verbosity=2)

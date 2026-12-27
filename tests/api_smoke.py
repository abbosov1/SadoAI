"""Run in a separate process. No model, live account or personal data needed."""
import asyncio
import io
from pathlib import Path
import secrets
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import soundfile as sf
from fastapi import HTTPException, UploadFile
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config

temp = tempfile.TemporaryDirectory()
config.DATA_DIR = Path(temp.name)
config.OUTPUT_DIR = config.DATA_DIR / "out"
config.OUTPUT_DIR.mkdir()
os.environ["SUPERADMIN_INITIAL_PASS"] = secrets.token_urlsafe(32)
os.environ["SUPERADMIN_EMAIL"] = "studio@example.invalid"

from server import api


def sample(seconds=1, level=.15):
    buffer = io.BytesIO()
    t = np.arange(24000 * seconds) / 24000
    sf.write(buffer, level * np.sin(2 * np.pi * 260 * t), 24000, format="WAV")
    buffer.seek(0)
    return UploadFile(file=buffer, filename="example.wav")


class StudioChecks(unittest.TestCase):
    def test_pages(self):
        with TestClient(api.app) as client:
            self.assertEqual(client.get("/studio").status_code, 200)
            self.assertEqual(client.get("/api/health").json()["status"], "ok")
            self.assertTrue(client.get("/api/voices").json()["voices"])
            result = client.post("/api/normalize", json={"text": "Salom, −4.5%!"})
            self.assertEqual(result.json()["detected_lang"], "uz")
            self.assertIn("butun", result.json()["normalized"])
            invalid = client.post("/api/normalize", json={"text":"hello","lang":"invalid"})
            self.assertEqual(invalid.status_code, 422)

    def test_clone_permissions(self):
        api.app.dependency_overrides[api.get_current_user] = lambda: {"role":"user","id":7}
        try:
            with TestClient(api.app) as client:
                for extra, code in (({},422),({"consent":"true","save_to_bank":"true"},403)):
                    result = client.post("/api/clone", data={"ref_text":"Salom","target_text":"Yangi",**extra},
                                         files={"audio":("speech.wav",b"invalid","audio/wav")})
                    self.assertEqual(result.status_code,code)
        finally:
            api.app.dependency_overrides.pop(api.get_current_user,None)

    def test_audio(self):
        wav, sr = asyncio.run(api._uploaded_audio(sample(), 2))
        self.assertEqual(sr, 24000)
        self.assertGreater(len(wav), 1000)
        for f in [sample(1,0), sample(2), UploadFile(file=io.BytesIO())]:
            with self.assertRaises(HTTPException) as raised:
                asyncio.run(api._uploaded_audio(f, 1))
            self.assertEqual(raised.exception.status_code, 422)
        with patch.object(api, "MAX_AUDIO_BYTES", 500), self.assertRaises(HTTPException) as raised:
            asyncio.run(api._uploaded_audio(sample(), 2))
        self.assertEqual(raised.exception.status_code, 413)
        self.assertFalse(list(api.UPLOAD_TMP_DIR.iterdir()))

    def test_separate_histories(self):
        owner = {"id": 41, "role":"user", "email":"a@example.invalid", "full_name":"A"}
        other = dict(owner, id=42)
        item = config.OUTPUT_DIR / "fixture.wav"
        item.write_bytes(sample().file.read())
        api.log_usage_event("tts", user=owner, output_filename=item.name)
        api._jobs["example"] = {"user_id":41, "status":"done"}
        self.assertEqual(api.get_job("example", owner)["status"], "done")
        self.assertEqual(api.list_history(owner)["items"][0]["filename"], item.name)
        self.assertEqual(api.list_history(other)["items"], [])
        for method, arg in [(api.get_job,"example"), (api.get_output_audio,item.name),
                            (api.delete_output_audio,item.name)]:
            with self.assertRaises(HTTPException) as ctx:
                method(arg, other)
            self.assertEqual(ctx.exception.status_code, 404)
        self.assertTrue(item.exists())
        self.assertEqual(api.delete_output_audio(item.name,owner)["deleted"], item.name)
        api._jobs.pop("example")

    def test_temporary_reference(self):
        for success in (False, True):
            ref = api.UPLOAD_TMP_DIR / "example.wav"
            ref.write_bytes(sample().file.read())
            api._jobs["test"] = {}
            with patch.object(api, "get_engine") as engine, patch.object(api, "log_usage_event"):
                if success:
                    engine.return_value.synthesize.return_value = (np.ones(100), 24000, Path("test.wav"))
                else:
                    engine.side_effect = RuntimeError("test")
                api._run_synthesis_job("test", {"text":"Salom","custom_ref_audio":str(ref)})
            self.assertFalse(ref.exists())
            self.assertEqual(api._jobs.pop("test")["status"], "done" if success else "error")


if __name__ == "__main__":
    unittest.main(verbosity=2)

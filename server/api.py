"""
FastAPI Backend for Text2Speech Studio & Admin Panel.
Provides async job-based synthesis, zero-shot voice cloning, voice bank CRUD,
browser-recorded dataset collection, fine-tuning job control, and system telemetry.
"""

import json
import os
import re
import sqlite3
from contextlib import closing
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import Cookie, Depends, FastAPI, File, Form, HTTPException, Request, Response as FastAPIResponse, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool
import numpy as np
import pandas as pd
import soundfile as sf

# Project root
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from config import (
    CHECKPOINTS_DIR,
    DATA_DIR,
    DEFAULT_NFE_STEP,
    DEFAULT_SPEED,
    DEVICE,
    OUTPUT_DIR,
    SAMPLE_RATE,
    VOICES_DIR,
)
from data_prep.audio_processor import load_and_preprocess_audio, save_audio
from normalizer.trilingual import LanguageCode, detect_language, normalize_text
from voices.voice_manager import VoiceManager, VoiceProfile
from server.auth import (
    COOKIE_NAME,
    DB_PATH,
    SESSION_TTL_SEC,
    add_admin_account,
    authenticate_user,
    build_google_oauth_url,
    create_oauth_state,
    create_session_token,
    delete_account,
    exchange_google_oauth_code,
    get_admin_site_config,
    get_admin_telemetry,
    get_current_user,
    get_public_site_config,
    list_all_users,
    list_all_users_with_stats,
    log_usage_event,
    register_standard_user,
    require_admin,
    update_account_by_admin,
    update_site_config,
    verify_google_id_token,
    verify_oauth_state,
)

WEB_DIR = BASE_DIR / "web"
UPLOAD_TMP_DIR = DATA_DIR / "uploads_tmp"
CUSTOM_DATASET_AUDIO_DIR = DATA_DIR / "custom_recordings"
TRAIN_LOG_FILE = BASE_DIR / "outputs" / "train_job.log"

for d in (WEB_DIR, UPLOAD_TMP_DIR, CUSTOM_DATASET_AUDIO_DIR):
    d.mkdir(parents=True, exist_ok=True)


app = FastAPI(title="SadoAI Studio — Executive Neural Voice Platform", version="3.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")

# Global state
_engine_lock = threading.Lock()
_engine = None
_active_model_path: str = "auto-trilingual"
_model_status: str = "idle"  # idle | loading | ready | error
_model_error: str = ""

_jobs_lock = threading.Lock()
_synth_exec_lock = threading.Lock()
_jobs: Dict[str, dict] = {}
_job_cancel_events: Dict[str, threading.Event] = {}

_train_lock = threading.Lock()
_train_proc: Optional[subprocess.Popen] = None
_train_meta: dict = {"status": "idle", "output_dir": "", "started_at": None, "exit_code": None}


def get_voice_manager() -> VoiceManager:
    return VoiceManager()


def get_engine(force_reload: bool = False):
    global _engine, _model_status, _model_error
    with _engine_lock:
        if _engine is not None and not force_reload:
            return _engine
        _model_status = "loading"
        _model_error = ""
        try:
            from inference.synthesizer import Text2SpeechEngine

            model_arg = _active_model_path if (_active_model_path != "auto-trilingual" and Path(_active_model_path).exists()) else None
            _engine = Text2SpeechEngine(model_name_or_path=model_arg)
            _model_status = "ready"
            return _engine
        except Exception as exc:
            _model_status = "error"
            _model_error = str(exc)
            raise


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_]+", "_", value.strip().lower()).strip("_")
    return slug or f"voice_{int(time.time())}"


def _audio_duration_safe(path: str | Path) -> float:
    try:
        info = sf.info(str(path))
        return round(float(info.duration), 2)
    except Exception:
        return 0.0


def _read_ram_stats() -> dict:
    try:
        meminfo = {}
        with open("/proc/meminfo", "r", encoding="utf-8") as f:
            for line in f:
                parts = line.split(":")
                if len(parts) == 2:
                    meminfo[parts[0].strip()] = int(parts[1].strip().split()[0])
        total_gb = meminfo.get("MemTotal", 0) / (1024 * 1024)
        avail_gb = meminfo.get("MemAvailable", 0) / (1024 * 1024)
        return {
            "total_gb": round(total_gb, 1),
            "used_gb": round(max(0.0, total_gb - avail_gb), 1),
        }
    except Exception:
        return {"total_gb": 0.0, "used_gb": 0.0}


# ---------------------- Pydantic Schemas ---------------------- #
class NormalizeRequest(BaseModel):
    text: str = Field(max_length=20_000)
    lang: LanguageCode = "auto"


class SynthesizeRequest(BaseModel):
    text: str
    voice_id: str = "nilufar_uz"
    lang: LanguageCode = "auto"
    speed: float = Field(default=DEFAULT_SPEED, ge=0.25, le=4, allow_inf_nan=False)
    nfe_step: int = Field(default=DEFAULT_NFE_STEP, ge=1, le=128)
    seed: Optional[int] = 42
    engine: str = "omnivoice"


class VoiceUpdateRequest(BaseModel):
    name: str
    gender: str
    native_lang: str
    description: str = ""
    ref_text: str
    tags: List[str] = []


class SwitchModelRequest(BaseModel):
    model_path: str


class TrainStartRequest(BaseModel):
    manifest_path: str
    base_checkpoint: str = str(CHECKPOINTS_DIR / "uz_f5_model.safetensors")
    output_dir: str = str(CHECKPOINTS_DIR / f"custom_ft_{int(time.time())}")
    epochs: int = 10
    batch_size: int = 1
    grad_accum: int = 8
    lr: float = 2e-5


class LoginRequest(BaseModel):
    email: str
    password: str


class RegisterRequest(BaseModel):
    email: str
    full_name: str
    password: str


class AddAdminRequest(BaseModel):
    email: str
    full_name: str = ""
    password: str = ""
    role: str = "admin"


class AdminUpdateUserRequest(BaseModel):
    full_name: Optional[str] = None
    role: Optional[str] = None
    is_blocked: Optional[bool] = None
    new_password: Optional[str] = None


class GoogleTokenRequest(BaseModel):
    credential: str


class SiteConfigUpdateRequest(BaseModel):
    settings: Dict[str, Any]


# ---------------------- Public Site Config & Auth Endpoints ---------------------- #
@app.get("/api/site-config")
def api_public_site_config():
    return {"config": get_public_site_config()}


@app.post("/api/auth/login")
def api_login(req: LoginRequest, response: FastAPIResponse):
    user = authenticate_user(req.email, req.password)
    if not user:
        raise HTTPException(status_code=401, detail="Email yoki parol noto'g'ri")
    token = create_session_token(user["id"], user["email"], user["role"])
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=SESSION_TTL_SEC,
    )
    return {"user": user, "token": token}


@app.post("/api/auth/register")
def api_register(req: RegisterRequest, response: FastAPIResponse):
    user = register_standard_user(req.email, req.full_name, req.password)
    token = create_session_token(user["id"], user["email"], user["role"])
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=SESSION_TTL_SEC,
    )
    return {"user": user, "token": token}


@app.post("/api/auth/google/token")
def api_google_token_login(req: GoogleTokenRequest, response: FastAPIResponse):
    user = verify_google_id_token(req.credential)
    token = create_session_token(user["id"], user["email"], user["role"])
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=SESSION_TTL_SEC,
    )
    return {"user": user, "token": token}


@app.get("/api/auth/google/start")
def api_google_oauth_start(request: Request):
    redirect_uri = str(request.url_for("api_google_oauth_callback"))
    state = create_oauth_state()
    auth_url = build_google_oauth_url(redirect_uri=redirect_uri, state=state)
    resp = RedirectResponse(url=auth_url, status_code=302)
    resp.set_cookie("sado_oauth_state", state, httponly=True, samesite="lax", max_age=600)
    return resp


@app.get("/api/auth/google/callback")
def api_google_oauth_callback(
    request: Request,
    code: Optional[str] = None,
    state: Optional[str] = None,
    error: Optional[str] = None,
    sado_oauth_state: Optional[str] = Cookie(default=None),
):
    if error:
        return RedirectResponse(url=f"/?oauth_error={error}", status_code=302)
    if not code or not state or state != sado_oauth_state or not verify_oauth_state(state):
        return RedirectResponse(url="/?oauth_error=invalid_state", status_code=302)
    redirect_uri = str(request.url_for("api_google_oauth_callback"))
    try:
        user = exchange_google_oauth_code(code=code, redirect_uri=redirect_uri)
    except HTTPException as exc:
        return RedirectResponse(url=f"/?oauth_error={exc.detail}", status_code=302)

    token = create_session_token(user["id"], user["email"], user["role"])
    resp = RedirectResponse(url=f"/studio?oauth_success=1#tok={token}", status_code=302)
    resp.delete_cookie("sado_oauth_state")
    resp.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=SESSION_TTL_SEC,
    )
    return resp


@app.post("/api/auth/logout")
def api_logout(response: FastAPIResponse):
    response.delete_cookie(COOKIE_NAME)
    return {"status": "logged_out"}


@app.get("/api/auth/me")
def api_me(user: dict = Depends(get_current_user)):
    return {"user": user}


# ---------------------- SPA History Routes & Logo Endpoints ---------------------- #
@app.get("/", response_class=HTMLResponse)
@app.get("/login", response_class=HTMLResponse)
@app.get("/register", response_class=HTMLResponse)
@app.get("/studio", response_class=HTMLResponse)
@app.get("/voices", response_class=HTMLResponse)
@app.get("/clone", response_class=HTMLResponse)
@app.get("/history", response_class=HTMLResponse)
@app.get("/admin", response_class=HTMLResponse)
@app.get("/admin/{subpath:path}", response_class=HTMLResponse)
def serve_spa(subpath: Optional[str] = None):
    index_file = WEB_DIR / "index.html"
    if not index_file.exists():
        return HTMLResponse("<h1>web/index.html not found</h1>", status_code=404)
    return HTMLResponse(index_file.read_text(encoding="utf-8"))


@app.get("/logo.svg")
@app.get("/favicon.ico")
def serve_logo():
    logo_file = WEB_DIR / "logo.svg"
    if logo_file.exists():
        return FileResponse(logo_file, media_type="image/svg+xml")
    return Response(status_code=204)


@app.get("/api/health")
def health():
    gpu_name = None
    cuda_ok = False
    try:
        import torch
        cuda_ok = torch.cuda.is_available()
        if cuda_ok:
            gpu_name = torch.cuda.get_device_name(0)
    except Exception:
        pass

    return {
        "status": "ok",
        "device": DEVICE,
        "cuda_available": cuda_ok,
        "gpu_name": gpu_name,
        "model_status": _model_status,
        "model_error": _model_error,
        "active_model": "OmniVoice + Kokoro-ONNX + Chatterbox-UZ + F5-TTS" if _active_model_path == "auto-trilingual" else Path(_active_model_path).name,
        "active_model_path": _active_model_path,
        "ram": _read_ram_stats(),
        "cpu_count": os.cpu_count() or 1,
    }


@app.post("/api/normalize")
def api_normalize(req: NormalizeRequest):
    if not req.text.strip():
        return {"normalized": "", "detected_lang": req.lang if req.lang != "auto" else "uz"}
    norm, lang = normalize_text(req.text, lang=req.lang)
    return {"normalized": norm, "detected_lang": lang}


@app.get("/api/voices")
def list_voices(gender: Optional[str] = None, lang: Optional[str] = None):
    vm = get_voice_manager()
    voices = vm.list_voices(gender=gender, lang=lang)
    items = []
    for v in voices:
        d = v.to_dict()
        d["duration"] = _audio_duration_safe(v.audio_path)
        d["sample_url"] = f"/api/voices/{v.id}/sample?t={int(Path(v.audio_path).stat().st_mtime) if Path(v.audio_path).exists() else 0}"
        d["exists"] = Path(v.audio_path).exists()
        items.append(d)
    return {"voices": items}


@app.get("/api/voices/{voice_id}/sample")
def get_voice_sample(voice_id: str):
    vm = get_voice_manager()
    v = vm.get_voice(voice_id)
    if not v or not Path(v.audio_path).exists():
        raise HTTPException(status_code=404, detail="Voice sample not found")
    return FileResponse(v.audio_path, media_type="audio/wav", filename=f"{voice_id}.wav")


def _run_synthesis_job(job_id: str, payload: dict):
    cancel_ev = _job_cancel_events.get(job_id)

    def _on_progress(chunk_idx: int, total_chunks: int, stage: str):
        with _jobs_lock:
            if job_id in _jobs:
                _jobs[job_id]["stage"] = stage
                _jobs[job_id]["chunk_idx"] = chunk_idx
                _jobs[job_id]["total_chunks"] = total_chunks

    with _jobs_lock:
        _jobs[job_id]["status"] = "queued"
        _jobs[job_id]["stage"] = "Navbatda kutilmoqda..."
    try:
        with _synth_exec_lock:
            if cancel_ev is not None and cancel_ev.is_set():
                raise RuntimeError("Sintez bekor qilindi")
            with _jobs_lock:
                _jobs[job_id]["status"] = "running"
                _jobs[job_id]["started_at"] = time.time()
                _jobs[job_id]["stage"] = "Model tayyorlanmoqda..."
            eng = get_engine()
            t0 = time.perf_counter()
            wav, sr, out_path = eng.synthesize(
                text=payload["text"],
                output_file=OUTPUT_DIR / f"sado_{uuid.uuid4().hex}.wav",
                voice_id=payload.get("voice_id", "nilufar_uz"),
                custom_ref_audio=payload.get("custom_ref_audio"),
                custom_ref_text=payload.get("custom_ref_text"),
                lang=payload.get("lang", "auto"),
                speed=float(payload.get("speed", DEFAULT_SPEED)),
                nfe_step=int(payload.get("nfe_step", DEFAULT_NFE_STEP)),
                seed=payload.get("seed", 42),
                engine=payload.get("engine", "omnivoice"),
                progress_callback=_on_progress,
                cancel_event=cancel_ev,
            )
            elapsed = round(time.perf_counter() - t0, 2)
            dur = round(len(wav) / sr, 2)
            norm_text, detected_lang = normalize_text(payload["text"], lang=payload.get("lang", "auto"))

        ev_type = "clone" if payload.get("custom_ref_audio") else "tts"
        vm_local = get_voice_manager()
        v_obj = vm_local.get_voice(payload.get("voice_id", ""))
        log_usage_event(
            event_type=ev_type,
            user=payload.get("_user"),
            voice_id="zero_shot_clone" if ev_type == "clone" else payload.get("voice_id", ""),
            voice_name=payload.get("_clone_label", "Zero-Shot Klon") if ev_type == "clone" else (v_obj.name if v_obj else payload.get("voice_id", "")),
            lang=detected_lang,
            chars_count=len(payload.get("text", "")),
            audio_duration_sec=dur,
            elapsed_sec=elapsed,
            output_filename=out_path.name,
            status="ok",
        )
        with _jobs_lock:
            _jobs[job_id].update({
                "status": "done",
                "stage": "Tayyor!",
                "finished_at": time.time(),
                "elapsed_sec": elapsed,
                "duration_sec": dur,
                "sample_rate": sr,
                "detected_lang": detected_lang,
                "normalized_text": norm_text,
                "filename": out_path.name,
                "audio_url": f"/api/outputs/{out_path.name}",
            })
    except Exception as exc:
        with _jobs_lock:
            _jobs[job_id].update({
                "status": "error",
                "finished_at": time.time(),
                "error": str(exc),
            })
    finally:
        _job_cancel_events.pop(job_id, None)
        if payload.get("custom_ref_audio"):
            Path(payload["custom_ref_audio"]).unlink(missing_ok=True)


def _cancel_older_user_jobs(user_id: int):
    with _jobs_lock:
        for old_id, job in _jobs.items():
            if job.get("user_id") == user_id and job.get("status") in ("queued", "running"):
                ev = _job_cancel_events.get(old_id)
                if ev is not None:
                    ev.set()


@app.post("/api/synthesize")
def start_synthesize(req: SynthesizeRequest, user: dict = Depends(get_current_user)):
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Matn bo'sh bo'lmasligi kerak")
    cfg = get_public_site_config()
    max_chars = int(cfg.get("max_text_chars", 2500))
    if len(req.text) > max_chars and user["role"] == "user":
        raise HTTPException(
            status_code=400,
            detail=f"Matn uzunligi ruxsat etilgan maksimal {max_chars} belgidan oshdi",
        )

    _cancel_older_user_jobs(user["id"])
    job_id = uuid.uuid4().hex[:12]
    _job_cancel_events[job_id] = threading.Event()
    with _jobs_lock:
        _jobs[job_id] = {
            "job_id": job_id,
            "type": "tts",
            "status": "queued",
            "stage": "Navbatga qo'yildi...",
            "created_at": time.time(),
            "voice_id": req.voice_id,
            "text": req.text,
            "user_id": user["id"],
        }
    job_payload = req.model_dump()
    job_payload["_user"] = user
    threading.Thread(
        target=_run_synthesis_job,
        args=(job_id, job_payload),
        daemon=True,
    ).start()
    return {"job_id": job_id}


MAX_AUDIO_BYTES = 40 * 1024 * 1024


async def _uploaded_audio(audio: UploadFile, seconds: int):
    """Decode a bounded upload outside the event loop and discard its scratch file."""
    suffix = Path(audio.filename or "").suffix.lower()
    if not re.fullmatch(r"\.[a-z0-9]{1,8}", suffix):
        suffix = ".audio"
    tmp = UPLOAD_TMP_DIR / f"upload_{uuid.uuid4().hex}{suffix}"
    try:
        total = 0
        with tmp.open("xb") as stream:
            while chunk := await audio.read(1024 * 1024):
                total += len(chunk)
                if total > MAX_AUDIO_BYTES:
                    raise HTTPException(status_code=413, detail="Audio 40 MB dan oshmasligi kerak")
                stream.write(chunk)
        if not total:
            raise HTTPException(status_code=422, detail="Audio bo‘sh")
        try:
            wav, sr = await run_in_threadpool(
                load_and_preprocess_audio, tmp, target_sr=SAMPLE_RATE, trim_silence=True,
                max_seconds=seconds,
            )
        except Exception as exc:
            raise HTTPException(status_code=422, detail=f"{seconds} soniyagacha o‘qiladigan audio kiriting") from exc
        if not len(wav) or not np.isfinite(wav).all() or np.max(np.abs(wav)) < 0.001:
            raise HTTPException(status_code=422, detail="Yozuvda ovoz topilmadi")
        return wav, sr
    finally:
        tmp.unlink(missing_ok=True)


@app.post("/api/clone")
async def start_clone(
    audio: UploadFile = File(...),
    ref_text: str = Form(...),
    target_text: str = Form(...),
    lang: LanguageCode = Form("auto"),
    speed: float = Form(DEFAULT_SPEED, ge=0.25, le=4),
    nfe_step: int = Form(DEFAULT_NFE_STEP, ge=1, le=128),
    engine: str = Form("omnivoice"),
    consent: bool = Form(False),
    save_to_bank: bool = Form(False),
    new_voice_name: str = Form(""),
    new_voice_gender: str = Form("female"),
    new_voice_lang: str = Form("uz"),
    user: dict = Depends(get_current_user),
):
    if not consent:
        raise HTTPException(status_code=422,detail="Ovoz egasining roziligini tasdiqlang.")
    if save_to_bank and not _staff(user):
        raise HTTPException(status_code=403,detail="Umumiy ovoz kutubxonasini administrator boshqaradi.")
    if not ref_text.strip() or not target_text.strip():
        raise HTTPException(status_code=400, detail="Namuna transkripti va yangi matn kiritilishi shart")
    cfg = get_public_site_config()
    if not cfg.get("allow_user_cloning", True) and user["role"] == "user":
        raise HTTPException(status_code=403, detail="Ovoz klonlash funksiyasi hozircha faqat administratorlar uchun ochiq")

    limit = int(cfg.get("max_text_chars", 2500))
    if user["role"] == "user" and max(len(ref_text), len(target_text)) > limit:
        raise HTTPException(status_code=400, detail=f"Matn hajmi {limit} belgidan oshdi")
    wav, sr = await _uploaded_audio(audio, 30)

    if save_to_bank and new_voice_name.strip():
        gender_dir = "female" if new_voice_gender.lower() == "female" else "male"
        vid = _slugify(f"{new_voice_name}_{new_voice_lang}")
        dest_wav = VOICES_DIR / gender_dir / f"{vid}.wav"
        save_audio(wav, dest_wav, sample_rate=SAMPLE_RATE)
        vm = get_voice_manager()
        vm.register_voice(
            VoiceProfile(
                id=vid,
                name=new_voice_name.strip(),
                gender=gender_dir,
                native_lang=new_voice_lang.lower(),
                description="Foydalanuvchi tomonidan klonlab saqlangan real ovoz.",
                audio_path=str(dest_wav),
                ref_text=ref_text.strip(),
                tags=["custom", "cloned", gender_dir, new_voice_lang.lower()],
            )
        )

    clean_ref_path = UPLOAD_TMP_DIR / f"clean_{uuid.uuid4().hex}.wav"
    job_id = uuid.uuid4().hex[:12]
    try:
        save_audio(wav, clean_ref_path, sample_rate=SAMPLE_RATE)
        _cancel_older_user_jobs(user["id"])
        _job_cancel_events[job_id] = threading.Event()
        with _jobs_lock:
            _jobs[job_id] = {
                "job_id": job_id,
                "type": "clone",
                "status": "queued",
                "stage": "Navbatga qo'yildi...",
                "created_at": time.time(),
                "voice_id": "custom_clone",
                "text": target_text,
                "user_id": user["id"],
            }
        threading.Thread(
            target=_run_synthesis_job,
            args=(
                job_id,
                {
                    "text": target_text,
                    "custom_ref_audio": str(clean_ref_path),
                    "custom_ref_text": ref_text.strip(),
                    "lang": lang,
                    "speed": speed,
                    "nfe_step": nfe_step,
                    "engine": engine,
                    "_user": user,
                    "_clone_label": new_voice_name.strip() or "Zero-Shot Klon",
                },
            ),
            daemon=True,
        ).start()
    except Exception:
        clean_ref_path.unlink(missing_ok=True)
        with _jobs_lock:
            _jobs.pop(job_id, None)
            _job_cancel_events.pop(job_id, None)
        raise
    return {"job_id": job_id}


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str, user: dict = Depends(get_current_user)):
    with _jobs_lock:
        job = _jobs.get(job_id)
        if not job or (job.get("user_id") != user["id"] and not _staff(user)):
            raise HTTPException(status_code=404, detail="Job not found")
        resp = dict(job)
    if resp["status"] in ("queued", "running"):
        base_t = resp.get("started_at") or resp["created_at"]
        resp["elapsed_sec"] = round(time.time() - base_t, 1)
    return resp


def _staff(user: dict) -> bool:
    return user["role"] in ("admin", "superadmin")


def _visible_outputs(user: dict, filename: Optional[str] = None):
    # New output names are unique. For legacy collisions only use the final event.
    if _staff(user):
        return None
    where = "AND output_filename = ?" if filename is not None else ""
    args = (filename,) if filename is not None else ()
    with closing(sqlite3.connect(str(DB_PATH))) as conn:
        rows = conn.execute(
            f"""SELECT e.output_filename
                FROM usage_events e JOIN (
                    SELECT max(id) AS latest FROM usage_events
                    WHERE output_filename != '' AND status = 'ok' {where}
                    GROUP BY output_filename
                ) t ON e.id = t.latest WHERE e.user_id = ?""",
            (*args, user["id"]),
        )
        return {row[0] for row in rows}


def _output_path(filename: str, user: dict) -> Path:
    target = OUTPUT_DIR / filename
    if (filename != Path(filename).name or target.suffix.lower() != ".wav"
            or target.is_symlink() or not target.is_file()
            or (not _staff(user) and filename not in _visible_outputs(user, filename))):
        raise HTTPException(status_code=404, detail="Audio file not found")
    return target


@app.get("/api/history")
def list_history(user: dict = Depends(get_current_user)):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    visible = _visible_outputs(user)
    files = (p for p in OUTPUT_DIR.glob("*.wav") if (visible is None or p.name in visible)
             and not p.is_symlink() and p.is_file())
    wavs = sorted(files, key=lambda p: p.stat().st_mtime, reverse=True)
    items = []
    for p in wavs[:60]:
        st = p.stat()
        items.append({
            "filename": p.name,
            "size_kb": round(st.st_size / 1024, 1),
            "duration": _audio_duration_safe(p),
            "created_at": int(st.st_mtime),
            "audio_url": f"/api/outputs/{p.name}",
        })
    return {"items": items}


@app.get("/api/outputs/{filename}")
def get_output_audio(filename: str, user: dict = Depends(get_current_user)):
    target = _output_path(filename, user)
    safe_name = target.name
    return FileResponse(target, media_type="audio/wav", filename=safe_name)


@app.delete("/api/outputs/{filename}")
def delete_output_audio(filename: str, user: dict = Depends(get_current_user)):
    target = _output_path(filename, user)
    safe_name = target.name
    target.unlink()
    return {"deleted": safe_name}


# ---------------------- Admin Panel Endpoints ---------------------- #
@app.get("/api/admin/overview")
def admin_overview(days: int = 14, admin: dict = Depends(require_admin)):
    vm = get_voice_manager()
    all_voices = list(vm.voices.values())
    voices_dict = {v.id: v.to_dict() for v in all_voices}
    female_count = sum(1 for v in all_voices if v.gender == "female")
    male_count = sum(1 for v in all_voices if v.gender == "male")
    lang_counts = {
        "uz": sum(1 for v in all_voices if v.native_lang == "uz"),
        "ru": sum(1 for v in all_voices if v.native_lang == "ru"),
        "en": sum(1 for v in all_voices if v.native_lang == "en"),
    }
    outputs = list(OUTPUT_DIR.glob("*.wav"))
    manifests = list(DATA_DIR.glob("*.csv"))
    ckpts = [
        p for p in CHECKPOINTS_DIR.rglob("*.safetensors")
        if p.relative_to(CHECKPOINTS_DIR).parts[0] not in ("chatterbox_uz", "ru_f5", "en_f5")
    ]
    telemetry = get_admin_telemetry(voices_map=voices_dict, days=max(7, min(60, days)))
    vram_used, vram_total = 0.0, 0.0
    try:
        import torch
        if torch.cuda.is_available():
            free_b, total_b = torch.cuda.mem_get_info(0)
            vram_total = round(total_b / (1024**3), 2)
            vram_used = round((total_b - free_b) / (1024**3), 2)
    except Exception:
        pass

    return {
        "voices_total": len(all_voices),
        "voices_female": female_count,
        "voices_male": male_count,
        "lang_counts": lang_counts,
        "outputs_count": len(outputs),
        "datasets_count": len(manifests),
        "checkpoints_count": len(ckpts) + 1,
        "users_count": telemetry["summary"]["total_users"],
        "admins_count": telemetry["summary"]["total_admins"],
        "vram": {"used_gb": vram_used, "total_gb": vram_total},
        "health": health(),
        "telemetry": telemetry,
    }


@app.get("/api/admin/site-config")
def api_admin_get_site_config(admin: dict = Depends(require_admin)):
    return {"settings": get_admin_site_config()}


@app.put("/api/admin/site-config")
def api_admin_put_site_config(req: SiteConfigUpdateRequest, admin: dict = Depends(require_admin)):
    updated = update_site_config(admin, req.settings)
    return {"config": updated, "settings": get_admin_site_config()}


@app.get("/api/admin/users")
def admin_list_users(admin: dict = Depends(require_admin)):
    enriched = list_all_users_with_stats(admin)
    return {"users": enriched, "current_role": admin["role"], "current_id": admin["id"]}


@app.post("/api/admin/users/add-admin")
def admin_add_admin(req: AddAdminRequest, admin: dict = Depends(require_admin)):
    created = add_admin_account(admin, req.email, req.full_name, req.password, role=req.role)
    return {"user": created}


@app.put("/api/admin/users/{user_id}")
def admin_edit_user(user_id: int, req: AdminUpdateUserRequest, admin: dict = Depends(require_admin)):
    updated = update_account_by_admin(
        actor=admin,
        target_user_id=user_id,
        full_name=req.full_name,
        role=req.role,
        is_blocked=req.is_blocked,
        new_password=req.new_password,
    )
    return {"user": updated}


@app.delete("/api/admin/users/{user_id}")
def admin_delete_user(user_id: int, admin: dict = Depends(require_admin)):
    deleted = delete_account(admin, user_id)
    return {"deleted": deleted}


@app.post("/api/admin/voices")
async def admin_create_voice(
    audio: UploadFile = File(...),
    voice_id: str = Form(""),
    name: str = Form(...),
    gender: str = Form("female"),
    native_lang: str = Form(""),
    lang: str = Form("uz"),
    description: str = Form(""),
    ref_text: str = Form(...),
    tags: str = Form("custom,real"),
    admin: dict = Depends(require_admin),
):
    resolved_lang = (native_lang or lang or "uz").strip().lower()
    if not name.strip() or not ref_text.strip():
        raise HTTPException(status_code=400, detail="Ovoz nomi va aniq transkripti kiritilishi shart")

    gender_norm = "female" if gender.lower() == "female" else "male"
    vid = _slugify(voice_id or f"{name}_{resolved_lang}")

    wav, sr = await _uploaded_audio(audio, 180)
    dest_path = VOICES_DIR / gender_norm / f"{vid}.wav"
    save_audio(wav, dest_path, sample_rate=SAMPLE_RATE)

    tag_list = [t.strip() for t in tags.split(",") if t.strip()]
    profile = VoiceProfile(
        id=vid,
        name=name.strip(),
        gender=gender_norm,
        native_lang=resolved_lang,
        description=description.strip() or "Admin panel orqali qo'shilgan real inson ovozi.",
        audio_path=str(dest_path),
        ref_text=ref_text.strip(),
        tags=tag_list,
    )
    vm = get_voice_manager()
    vm.register_voice(profile)
    # Sync with running engine's voice manager if loaded
    if _engine is not None:
        _engine.voice_manager.load_registry()

    return {"voice": profile.to_dict(), "duration": _audio_duration_safe(dest_path)}


@app.put("/api/admin/voices/{voice_id}")
def admin_update_voice(voice_id: str, req: VoiceUpdateRequest, admin: dict = Depends(require_admin)):
    vm = get_voice_manager()
    existing = vm.get_voice(voice_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Ovoz topilmadi")

    existing.name = req.name.strip()
    existing.gender = "female" if req.gender.lower() == "female" else "male"
    existing.native_lang = req.native_lang.lower()
    existing.description = req.description.strip()
    existing.ref_text = req.ref_text.strip()
    existing.tags = req.tags
    vm.register_voice(existing)
    if _engine is not None:
        _engine.voice_manager.load_registry()
    return {"voice": existing.to_dict()}


@app.delete("/api/admin/voices/{voice_id}")
def admin_delete_voice(voice_id: str, remove_file: bool = True, admin: dict = Depends(require_admin)):
    vm = get_voice_manager()
    ok = vm.delete_voice(voice_id, remove_file=remove_file)
    if not ok:
        raise HTTPException(status_code=404, detail="Ovoz topilmadi")
    if _engine is not None:
        _engine.voice_manager.load_registry()
    return {"deleted": voice_id}


@app.get("/api/admin/checkpoints")
def admin_list_checkpoints(admin: dict = Depends(require_admin)):
    ckpts = [{
        "name": "auto-trilingual (Chatterbox-UZ + F5-TTS-RU + F5-TTS-EN)",
        "path": "auto-trilingual",
        "size_mb": 5850.0,
        "active": _active_model_path == "auto-trilingual",
    }]
    for p in sorted(CHECKPOINTS_DIR.rglob("*.safetensors"), key=lambda x: x.stat().st_mtime, reverse=True):
        rel = p.relative_to(CHECKPOINTS_DIR)
        # Skip internal component weights for multi-file specialist engines
        if rel.parts[0] in ("chatterbox_uz", "ru_f5", "en_f5"):
            continue
        st = p.stat()
        ckpts.append({
            "name": str(rel),
            "path": str(p),
            "size_mb": round(st.st_size / (1024 * 1024), 1),
            "active": str(p) == str(_active_model_path),
        })
    return {"checkpoints": ckpts, "active_model_path": _active_model_path}


@app.post("/api/admin/model/switch")
def admin_switch_model(req: SwitchModelRequest, admin: dict = Depends(require_admin)):
    global _active_model_path
    if req.model_path == "auto-trilingual":
        _active_model_path = "auto-trilingual"
    else:
        target = Path(req.model_path)
        if not target.exists():
            raise HTTPException(status_code=404, detail="Checkpoint topilmadi")
        _active_model_path = str(target.resolve())
    threading.Thread(target=get_engine, kwargs={"force_reload": True}, daemon=True).start()
    return {"status": "reloading", "active_model_path": _active_model_path}


@app.get("/api/admin/datasets")
def admin_list_datasets(admin: dict = Depends(require_admin)):
    datasets = []
    for p in sorted(DATA_DIR.glob("*.csv")):
        try:
            df = pd.read_csv(p)
            total_sec = float(df["duration"].sum()) if "duration" in df.columns else 0.0
            speakers = int(df["speaker"].nunique()) if "speaker" in df.columns else 0
            samples = df.tail(8).to_dict(orient="records")
            datasets.append({
                "name": p.name,
                "path": str(p),
                "rows": len(df),
                "speakers": speakers,
                "total_minutes": round(total_sec / 60.0, 2),
                "recent": samples,
            })
        except Exception as exc:
            datasets.append({"name": p.name, "path": str(p), "rows": 0, "error": str(exc)})
    return {"datasets": datasets}


@app.post("/api/admin/datasets/add-sample")
async def admin_add_dataset_sample(
    audio: UploadFile = File(...),
    speaker: str = Form(...),
    text: str = Form(...),
    manifest_name: str = Form("custom_user_voices.csv"),
    lang: str = Form("auto"),
    admin: dict = Depends(require_admin),
):
    if not speaker.strip() or not text.strip():
        raise HTTPException(status_code=400, detail="Diktor nomi va matn kiritilishi shart")

    speaker_slug = _slugify(speaker)
    speaker_dir = CUSTOM_DATASET_AUDIO_DIR / speaker_slug
    speaker_dir.mkdir(parents=True, exist_ok=True)

    wav, sr = await _uploaded_audio(audio, 180)
    out_wav = speaker_dir / f"{speaker_slug}_{int(time.time())}_{uuid.uuid4().hex[:4]}.wav"
    save_audio(wav, out_wav, sample_rate=SAMPLE_RATE)
    dur = round(len(wav) / sr, 3)

    norm_text, detected_lang = normalize_text(text.strip(), lang=lang)
    csv_name = manifest_name.strip()
    if not csv_name.endswith(".csv"):
        csv_name += ".csv"
    csv_path = DATA_DIR / Path(csv_name).name

    new_row = {
        "audio_path": str(out_wav.resolve()),
        "speaker": speaker_slug,
        "text": norm_text,
        "duration": dur,
    }
    if csv_path.exists():
        df = pd.read_csv(csv_path)
        df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
    else:
        df = pd.DataFrame([new_row])
    df.to_csv(csv_path, index=False)

    return {
        "manifest": str(csv_path),
        "total_rows": len(df),
        "sample": new_row,
        "detected_lang": detected_lang,
    }


@app.post("/api/admin/train/start")
def admin_start_training(req: TrainStartRequest, admin: dict = Depends(require_admin)):
    global _train_proc, _train_meta
    with _train_lock:
        if _train_proc is not None and _train_proc.poll() is None:
            raise HTTPException(status_code=409, detail="Fine-tuning jarayoni allaqachon ishlamoqda")
        manifest = Path(req.manifest_path)
        if not manifest.exists():
            raise HTTPException(status_code=404, detail="Manifest fayli topilmadi")

        TRAIN_LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        log_fh = open(TRAIN_LOG_FILE, "w", encoding="utf-8")
        cmd = [
            sys.executable,
            str(BASE_DIR / "training" / "train.py"),
            "--manifest", str(manifest),
            "--vocab", str(CHECKPOINTS_DIR / "vocab.txt"),
            "--base-ckpt", req.base_checkpoint,
            "--output-dir", req.output_dir,
            "--epochs", str(req.epochs),
            "--batch-size", str(req.batch_size),
            "--grad-accum", str(req.grad_accum),
            "--lr", str(req.lr),
        ]
        _train_proc = subprocess.Popen(cmd, stdout=log_fh, stderr=subprocess.STDOUT, cwd=str(BASE_DIR))
        _train_meta = {
            "status": "running",
            "output_dir": req.output_dir,
            "started_at": time.time(),
            "exit_code": None,
            "pid": _train_proc.pid,
        }
    return _train_meta


@app.post("/api/admin/train/stop")
def admin_stop_training(admin: dict = Depends(require_admin)):
    global _train_proc, _train_meta
    with _train_lock:
        if _train_proc is not None and _train_proc.poll() is None:
            _train_proc.terminate()
            _train_meta["status"] = "stopped"
        return _train_meta


@app.get("/api/admin/train/status")
def admin_train_status(admin: dict = Depends(require_admin)):
    with _train_lock:
        if _train_proc is not None:
            rc = _train_proc.poll()
            if rc is not None and _train_meta.get("status") == "running":
                _train_meta["exit_code"] = rc
                _train_meta["status"] = "finished" if rc == 0 else "failed"
        meta = dict(_train_meta)

    logs = ""
    if TRAIN_LOG_FILE.exists():
        lines = TRAIN_LOG_FILE.read_text(encoding="utf-8", errors="replace").splitlines()
        logs = "\n".join(lines[-80:])
    meta["logs"] = logs
    return meta

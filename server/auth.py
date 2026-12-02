"""
Authentication, Google OAuth 2.0, RBAC, Usage Telemetry, and Site CMS for SadoAI.
Supports:
- Email/Password login & registration (`HttpOnly` cookie + Bearer token)
- Official Google OAuth 2.0 (Google Identity Services ID-token + Authorization Code redirect flow)
- Seeded Superadmin (`muhammadjon5183@gmail.com`)
- Strict Admin hierarchy: added Admins (`role='admin'`) CANNOT delete, block, or modify
  other Admins or the Superadmin — only Superadmin controls Admins.
- Real-time SQLite usage telemetry (`usage_events`) & dynamic Site Settings CMS (`site_settings`).
"""

import base64
import datetime
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import Cookie, Header, HTTPException, Query

from config import BASE_DIR, DATA_DIR


def _load_dotenv_if_present():
    env_file = BASE_DIR / ".env"
    if not env_file.exists():
        return
    for raw_line in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


_load_dotenv_if_present()

DB_PATH = DATA_DIR / "platform.db"
SECRET_FILE = DATA_DIR / ".auth_secret"

SUPERADMIN_EMAIL = os.environ.get("SUPERADMIN_EMAIL", "muhammadjon5183@gmail.com")
SUPERADMIN_INITIAL_PASS = os.environ.get("SUPERADMIN_PASSWORD", "abbosov0605")
SUPERADMIN_NAME = "Muhammadjon Abbosov"

SESSION_TTL_SEC = 60 * 60 * 24 * 14  # 14 days
COOKIE_NAME = "auravoice_session"

DEFAULT_SITE_SETTINGS: Dict[str, str] = {
    "site_name": "SadoAI",
    "site_tagline": "Executive Neural Voice Studio",
    "announcement_banner": "",
    "auth_title": "SadoAI",
    "auth_subtitle": "O'zbek, Rus va Ingliz tillarida jonli va tabiiy neyron ovoz studiyasi",
    "studio_title": "Neyron Nutq Studiyasi",
    "studio_subtitle": "O'zbek, Rus va Ingliz tillarida tartib sonli sanalar, tabiiy nafas va studiya diktorlari",
    "studio_placeholder": "Gapirishi kerak bo'lgan matnni kiriting... Masalan: 2026-yil 31-avgustda yangi loyiha ishga tushdi.",
    "clone_title": "Zero-Shot Ovoz Klonlash",
    "clone_subtitle": "5–10 soniyalik ovoz namunasidan inson tembrini saqlagan holda yangi nutq yarating",
    "sample_uz": "Assalomu alaykum! 2026-yil 31-avgustda SadoAI sun'iy intellekt platformasi yangi bosqichga ko'tarildi.",
    "sample_ru": "Привет! В 2026 году нейронные модели SadoAI синтезируют русскую речь естественно и выразительно.",
    "sample_en": "Welcome to SadoAI Studio. Every breath, pause, and inflection sounds effortlessly human.",
    "allow_registration": "true",
    "allow_user_cloning": "true",
    "max_text_chars": "2500",
    "default_speed": "1.0",
    "default_nfe_step": "24",
    "google_oauth_enabled": "true",
    "google_client_id": os.environ.get("GOOGLE_CLIENT_ID", ""),
    "google_client_secret": os.environ.get("GOOGLE_CLIENT_SECRET", ""),
}

SECRET_SETTING_KEYS = {"google_client_secret"}

_db_lock = threading.Lock()
_last_seen_mem: Dict[int, int] = {}


def _get_secret() -> bytes:
    SECRET_FILE.parent.mkdir(parents=True, exist_ok=True)
    if SECRET_FILE.exists():
        return SECRET_FILE.read_text(encoding="utf-8").strip().encode("utf-8")
    secret = secrets.token_hex(32)
    SECRET_FILE.write_text(secret, encoding="utf-8")
    try:
        SECRET_FILE.chmod(0o600)
    except OSError:
        pass
    return secret.encode("utf-8")


_SIGNING_KEY = _get_secret()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000)
    return f"{salt.hex()}:{dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    if not stored_hash or ":" not in stored_hash:
        return False
    try:
        salt_hex, dk_hex = stored_hash.split(":", 1)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(dk_hex)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def create_session_token(user_id: int, email: str, role: str) -> str:
    payload = {
        "uid": user_id,
        "email": email,
        "role": role,
        "exp": int(time.time()) + SESSION_TTL_SEC,
    }
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig = hmac.new(_SIGNING_KEY, b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def decode_session_token(token: str) -> Optional[dict]:
    if not token or "." not in token:
        return None
    try:
        b64, sig = token.rsplit(".", 1)
        expected_sig = hmac.new(_SIGNING_KEY, b64.encode("ascii"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected_sig):
            return None
        padded = b64 + "=" * (-len(b64) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def create_oauth_state() -> str:
    payload = {"nonce": secrets.token_hex(12), "exp": int(time.time()) + 600}
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig = hmac.new(_SIGNING_KEY, b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def verify_oauth_state(state: str) -> bool:
    decoded = decode_session_token(state)
    return decoded is not None and "nonce" in decoded


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    now = int(time.time())
    with _db_lock:
        conn = _connect()
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    email TEXT UNIQUE NOT NULL,
                    full_name TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'user',
                    created_by TEXT DEFAULT '',
                    created_at INTEGER NOT NULL,
                    auth_provider TEXT NOT NULL DEFAULT 'local',
                    google_sub TEXT DEFAULT '',
                    avatar_url TEXT DEFAULT '',
                    is_blocked INTEGER NOT NULL DEFAULT 0,
                    last_login_at INTEGER DEFAULT 0,
                    last_seen_at INTEGER DEFAULT 0,
                    login_count INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            # Safe migrations for pre-existing platform.db
            existing_cols = {
                r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()
            }
            migrations = [
                ("auth_provider", "TEXT NOT NULL DEFAULT 'local'"),
                ("google_sub", "TEXT DEFAULT ''"),
                ("avatar_url", "TEXT DEFAULT ''"),
                ("is_blocked", "INTEGER NOT NULL DEFAULT 0"),
                ("last_login_at", "INTEGER DEFAULT 0"),
                ("last_seen_at", "INTEGER DEFAULT 0"),
                ("login_count", "INTEGER NOT NULL DEFAULT 0"),
            ]
            for col_name, col_def in migrations:
                if col_name not in existing_cols:
                    conn.execute(f"ALTER TABLE users ADD COLUMN {col_name} {col_def}")

            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS usage_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    user_email TEXT DEFAULT '',
                    user_name TEXT DEFAULT '',
                    event_type TEXT NOT NULL,
                    voice_id TEXT DEFAULT '',
                    voice_name TEXT DEFAULT '',
                    lang TEXT DEFAULT '',
                    chars_count INTEGER DEFAULT 0,
                    audio_duration_sec REAL DEFAULT 0.0,
                    elapsed_sec REAL DEFAULT 0.0,
                    output_filename TEXT DEFAULT '',
                    status TEXT DEFAULT 'ok',
                    created_at INTEGER NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_events_created ON usage_events(created_at)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_events_user ON usage_events(user_id)"
            )

            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS site_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at INTEGER NOT NULL,
                    updated_by TEXT DEFAULT ''
                )
                """
            )

            for k, v in DEFAULT_SITE_SETTINGS.items():
                conn.execute(
                    "INSERT OR IGNORE INTO site_settings (key, value, updated_at, updated_by) VALUES (?, ?, ?, 'system')",
                    (k, v, now),
                )
            # Sync .env Google OAuth credentials if DB rows are still blank
            for env_key, db_key in (("GOOGLE_CLIENT_ID", "google_client_id"), ("GOOGLE_CLIENT_SECRET", "google_client_secret")):
                env_val = os.environ.get(env_key, "").strip()
                if env_val:
                    conn.execute(
                        "UPDATE site_settings SET value = ?, updated_at = ? WHERE key = ? AND (value IS NULL OR value = '')",
                        (env_val, now, db_key),
                    )
            # Upgrade legacy brand name if still default AuraVoice
            conn.execute(
                "UPDATE site_settings SET value = 'SadoAI' WHERE key IN ('site_name', 'auth_title') AND value LIKE '%AuraVoice%'"
            )

            # Ensure seeded Superadmin exists
            row = conn.execute(
                "SELECT id, role FROM users WHERE LOWER(email) = LOWER(?)",
                (SUPERADMIN_EMAIL,),
            ).fetchone()
            if row is None:
                conn.execute(
                    """
                    INSERT INTO users (
                        email, full_name, password_hash, role, created_by, created_at,
                        auth_provider, is_blocked
                    ) VALUES (?, ?, ?, 'superadmin', 'system', ?, 'local', 0)
                    """,
                    (
                        SUPERADMIN_EMAIL.lower(),
                        SUPERADMIN_NAME,
                        hash_password(SUPERADMIN_INITIAL_PASS),
                        now,
                    ),
                )
            elif row["role"] != "superadmin":
                conn.execute(
                    "UPDATE users SET role = 'superadmin', is_blocked = 0 WHERE id = ?",
                    (row["id"],),
                )
            conn.commit()
        finally:
            conn.close()


def _row_to_public(row: sqlite3.Row) -> dict:
    keys = row.keys()
    return {
        "id": row["id"],
        "email": row["email"],
        "full_name": row["full_name"],
        "role": row["role"],
        "created_by": row["created_by"],
        "created_at": row["created_at"],
        "auth_provider": row["auth_provider"] if "auth_provider" in keys else "local",
        "avatar_url": row["avatar_url"] if "avatar_url" in keys else "",
        "is_blocked": bool(row["is_blocked"]) if "is_blocked" in keys else False,
        "last_login_at": row["last_login_at"] if "last_login_at" in keys else 0,
        "last_seen_at": row["last_seen_at"] if "last_seen_at" in keys else 0,
        "login_count": row["login_count"] if "login_count" in keys else 0,
    }


# ---------------------- Site Settings CMS ---------------------- #
def get_raw_site_settings() -> Dict[str, str]:
    with _db_lock:
        conn = _connect()
        try:
            rows = conn.execute("SELECT key, value FROM site_settings").fetchall()
            merged = dict(DEFAULT_SITE_SETTINGS)
            for r in rows:
                merged[r["key"]] = r["value"]
            if os.environ.get("GOOGLE_CLIENT_ID") and not merged.get("google_client_id"):
                merged["google_client_id"] = os.environ["GOOGLE_CLIENT_ID"]
            if os.environ.get("GOOGLE_CLIENT_SECRET") and not merged.get("google_client_secret"):
                merged["google_client_secret"] = os.environ["GOOGLE_CLIENT_SECRET"]
            return merged
        finally:
            conn.close()


def get_public_site_config() -> Dict[str, Any]:
    raw = get_raw_site_settings()
    pub: Dict[str, Any] = {}
    for k, v in raw.items():
        if k in SECRET_SETTING_KEYS:
            continue
        if k in ("allow_registration", "allow_user_cloning", "google_oauth_enabled"):
            pub[k] = str(v).lower() in ("1", "true", "yes", "on")
        elif k in ("max_text_chars", "default_nfe_step"):
            try:
                pub[k] = int(float(v))
            except ValueError:
                pub[k] = int(DEFAULT_SITE_SETTINGS[k])
        elif k == "default_speed":
            try:
                pub[k] = float(v)
            except ValueError:
                pub[k] = 1.0
        else:
            pub[k] = v
    pub["google_configured"] = bool(raw.get("google_client_id", "").strip()) and pub.get(
        "google_oauth_enabled", True
    )
    return pub


def get_admin_site_config() -> Dict[str, Any]:
    raw = get_raw_site_settings()
    out = dict(raw)
    sec = out.get("google_client_secret", "")
    out["google_client_secret_set"] = bool(sec)
    out["google_client_secret"] = ("••••••••" + sec[-4:]) if len(sec) > 4 else ("" if not sec else "••••")
    return out


def update_site_config(actor: dict, updates: Dict[str, Any]) -> Dict[str, Any]:
    if actor["role"] not in ("admin", "superadmin"):
        raise HTTPException(status_code=403, detail="Faqat admin sozlamalarni o'zgartira oladi")
    now = int(time.time())
    with _db_lock:
        conn = _connect()
        try:
            for k, val in updates.items():
                if k not in DEFAULT_SITE_SETTINGS:
                    continue
                if k == "google_client_secret":
                    sval = str(val).strip()
                    # Ignore masked placeholder if unchanged
                    if not sval or sval.startswith("••••"):
                        if sval == "":
                            conn.execute(
                                "INSERT OR REPLACE INTO site_settings (key, value, updated_at, updated_by) VALUES (?, '', ?, ?)",
                                (k, now, actor["email"]),
                            )
                        continue
                sval = str(val) if not isinstance(val, bool) else ("true" if val else "false")
                conn.execute(
                    "INSERT OR REPLACE INTO site_settings (key, value, updated_at, updated_by) VALUES (?, ?, ?, ?)",
                    (k, sval.strip() if k.startswith("google_") else sval, now, actor["email"]),
                )
            conn.commit()
        finally:
            conn.close()
    return get_public_site_config()


# ---------------------- Telemetry Event Logging ---------------------- #
def log_usage_event(
    event_type: str,
    user: Optional[dict] = None,
    voice_id: str = "",
    voice_name: str = "",
    lang: str = "",
    chars_count: int = 0,
    audio_duration_sec: float = 0.0,
    elapsed_sec: float = 0.0,
    output_filename: str = "",
    status: str = "ok",
):
    now = int(time.time())
    uid = user["id"] if user else None
    uemail = user["email"] if user else ""
    uname = user["full_name"] if user else ""
    with _db_lock:
        conn = _connect()
        try:
            conn.execute(
                """
                INSERT INTO usage_events (
                    user_id, user_email, user_name, event_type,
                    voice_id, voice_name, lang, chars_count,
                    audio_duration_sec, elapsed_sec, output_filename, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    uid,
                    uemail,
                    uname,
                    event_type,
                    voice_id,
                    voice_name,
                    lang,
                    int(chars_count),
                    round(float(audio_duration_sec), 2),
                    round(float(elapsed_sec), 2),
                    output_filename,
                    status,
                    now,
                ),
            )
            if uid:
                conn.execute("UPDATE users SET last_seen_at = ? WHERE id = ?", (now, uid))
                _last_seen_mem[uid] = now
            conn.commit()
        finally:
            conn.close()


# ---------------------- Local & Google Authentication ---------------------- #
def authenticate_user(email: str, password: str) -> Optional[dict]:
    email_norm = email.strip().lower()
    now = int(time.time())
    with _db_lock:
        conn = _connect()
        try:
            row = conn.execute(
                "SELECT * FROM users WHERE LOWER(email) = ?", (email_norm,)
            ).fetchone()
            if not row or not verify_password(password, row["password_hash"]):
                return None
            if row["is_blocked"]:
                raise HTTPException(
                    status_code=403,
                    detail="Sizning hisobingiz administrator tomonidan vaqtincha cheklangan",
                )
            conn.execute(
                "UPDATE users SET last_login_at = ?, last_seen_at = ?, login_count = COALESCE(login_count, 0) + 1 WHERE id = ?",
                (now, now, row["id"]),
            )
            conn.commit()
            updated = conn.execute("SELECT * FROM users WHERE id = ?", (row["id"],)).fetchone()
            pub = _row_to_public(updated)
        finally:
            conn.close()
    log_usage_event("login", user=pub)
    return pub


def register_standard_user(email: str, full_name: str, password: str) -> dict:
    cfg = get_public_site_config()
    if not cfg.get("allow_registration", True):
        raise HTTPException(
            status_code=403,
            detail="Hozirda yangi foydalanuvchilarni ro'yxatdan o'tkazish vaqtincha yopilgan",
        )
    email_norm = email.strip().lower()
    if "@" not in email_norm or len(password) < 6:
        raise HTTPException(
            status_code=400, detail="To'g'ri email va kamida 6 belgili parol kiriting"
        )
    now = int(time.time())
    with _db_lock:
        conn = _connect()
        try:
            existing = conn.execute(
                "SELECT id FROM users WHERE LOWER(email) = ?", (email_norm,)
            ).fetchone()
            if existing:
                raise HTTPException(
                    status_code=409, detail="Bu email allaqachon ro'yxatdan o'tgan"
                )
            cur = conn.execute(
                """
                INSERT INTO users (
                    email, full_name, password_hash, role, created_by, created_at,
                    auth_provider, is_blocked, last_login_at, last_seen_at, login_count
                ) VALUES (?, ?, ?, 'user', 'self', ?, 'local', 0, ?, ?, 1)
                """,
                (
                    email_norm,
                    full_name.strip() or email_norm.split("@")[0],
                    hash_password(password),
                    now,
                    now,
                    now,
                ),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
            pub = _row_to_public(row)
        finally:
            conn.close()
    log_usage_event("register", user=pub)
    return pub


def authenticate_or_create_google_user(
    email: str, full_name: str, google_sub: str, avatar_url: str = ""
) -> dict:
    email_norm = email.strip().lower()
    now = int(time.time())
    cfg = get_public_site_config()

    with _db_lock:
        conn = _connect()
        try:
            row = conn.execute(
                "SELECT * FROM users WHERE LOWER(email) = ?", (email_norm,)
            ).fetchone()
            is_new = False
            if row:
                if row["is_blocked"]:
                    raise HTTPException(
                        status_code=403,
                        detail="Sizning hisobingiz administrator tomonidan cheklangan",
                    )
                prev_prov = row["auth_provider"] or "local"
                new_prov = "google" if prev_prov == "google" else "local+google"
                new_role = "superadmin" if email_norm == SUPERADMIN_EMAIL.lower() else row["role"]
                conn.execute(
                    """
                    UPDATE users
                    SET google_sub = ?, avatar_url = COALESCE(NULLIF(?, ''), avatar_url),
                        auth_provider = ?, role = ?, last_login_at = ?, last_seen_at = ?,
                        login_count = COALESCE(login_count, 0) + 1
                    WHERE id = ?
                    """,
                    (google_sub, avatar_url, new_prov, new_role, now, now, row["id"]),
                )
                uid = row["id"]
            else:
                if not cfg.get("allow_registration", True) and email_norm != SUPERADMIN_EMAIL.lower():
                    raise HTTPException(
                        status_code=403,
                        detail="Yangi ro'yxatdan o'tish vaqtincha yopilgan",
                    )
                role = "superadmin" if email_norm == SUPERADMIN_EMAIL.lower() else "user"
                random_pw = hash_password(secrets.token_urlsafe(24))
                cur = conn.execute(
                    """
                    INSERT INTO users (
                        email, full_name, password_hash, role, created_by, created_at,
                        auth_provider, google_sub, avatar_url, is_blocked,
                        last_login_at, last_seen_at, login_count
                    ) VALUES (?, ?, ?, ?, 'google_oauth', ?, 'google', ?, ?, 0, ?, ?, 1)
                    """,
                    (
                        email_norm,
                        full_name.strip() or email_norm.split("@")[0],
                        random_pw,
                        role,
                        now,
                        google_sub,
                        avatar_url,
                        now,
                        now,
                    ),
                )
                uid = cur.lastrowid
                is_new = True
            conn.commit()
            updated = conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
            pub = _row_to_public(updated)
        finally:
            conn.close()

    if is_new:
        log_usage_event("register", user=pub)
    log_usage_event("google_login", user=pub)
    return pub


def verify_google_id_token(credential: str) -> dict:
    raw_cfg = get_raw_site_settings()
    client_id = raw_cfg.get("google_client_id", "").strip()
    if not client_id:
        raise HTTPException(
            status_code=400,
            detail="Google Client ID hali sozlanmagan (Admin Panel -> Sayt Boshqaruvi bo'limiga kiriting)",
        )
    url = "https://oauth2.googleapis.com/tokeninfo?" + urllib.parse.urlencode(
        {"id_token": credential}
    )
    try:
        with urllib.request.urlopen(url, timeout=10) as resp:
            info = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise HTTPException(status_code=401, detail="Google token tasdiqlanmadi") from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502, detail=f"Google serveriga ulanishda xatolik: {exc}"
        ) from exc

    if info.get("aud") != client_id:
        raise HTTPException(status_code=401, detail="Google Client ID mos kelmadi (aud mismatch)")
    if str(info.get("email_verified", "")).lower() != "true":
        raise HTTPException(status_code=401, detail="Google email tasdiqlanmagan")

    return authenticate_or_create_google_user(
        email=info["email"],
        full_name=info.get("name") or info["email"].split("@")[0],
        google_sub=info.get("sub", ""),
        avatar_url=info.get("picture", ""),
    )


def build_google_oauth_url(redirect_uri: str, state: str) -> str:
    raw_cfg = get_raw_site_settings()
    client_id = raw_cfg.get("google_client_id", "").strip()
    if not client_id:
        raise HTTPException(
            status_code=400,
            detail="Google Client ID kiritilmagan. Admin Panel -> Sayt Boshqaruvida Google OAuth Client ID kiriting.",
        )
    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "prompt": "select_account",
    }
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode(params)


def exchange_google_oauth_code(code: str, redirect_uri: str) -> dict:
    raw_cfg = get_raw_site_settings()
    client_id = raw_cfg.get("google_client_id", "").strip()
    client_secret = raw_cfg.get("google_client_secret", "").strip()
    if not client_id or not client_secret:
        raise HTTPException(
            status_code=400,
            detail="Google OAuth Redirect uchun Client ID va Client Secret sozlangan bo'lishi kerak",
        )
    token_data = urllib.parse.urlencode(
        {
            "code": code,
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        "https://oauth2.googleapis.com/token",
        data=token_data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            tok = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=401, detail=f"Google OAuth code xatosi: {exc}") from exc

    access_token = tok.get("access_token")
    if not access_token:
        raise HTTPException(status_code=401, detail="Google access_token olinmadi")

    ureq = urllib.request.Request(
        "https://www.googleapis.com/oauth2/v3/userinfo",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    try:
        with urllib.request.urlopen(ureq, timeout=10) as resp:
            uinfo = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=401, detail=f"Google profil olinmadi: {exc}") from exc

    if not uinfo.get("email"):
        raise HTTPException(status_code=400, detail="Google hisobidan email qaytmadi")

    return authenticate_or_create_google_user(
        email=uinfo["email"],
        full_name=uinfo.get("name") or uinfo["email"].split("@")[0],
        google_sub=uinfo.get("sub", ""),
        avatar_url=uinfo.get("picture", ""),
    )


# ---------------------- User Management & Hierarchy ---------------------- #
def get_user_by_id(user_id: int) -> Optional[dict]:
    with _db_lock:
        conn = _connect()
        try:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            return _row_to_public(row) if row else None
        finally:
            conn.close()


def _touch_user_seen(user_id: int):
    now = int(time.time())
    last = _last_seen_mem.get(user_id, 0)
    if now - last < 30:
        return
    _last_seen_mem[user_id] = now
    with _db_lock:
        conn = _connect()
        try:
            conn.execute("UPDATE users SET last_seen_at = ? WHERE id = ?", (now, user_id))
            conn.commit()
        finally:
            conn.close()


def list_all_users_with_stats(actor: Optional[dict] = None) -> List[dict]:
    now = int(time.time())
    with _db_lock:
        conn = _connect()
        try:
            rows = conn.execute(
                """
                SELECT * FROM users
                ORDER BY CASE role WHEN 'superadmin' THEN 0 WHEN 'admin' THEN 1 ELSE 2 END,
                         created_at DESC
                """
            ).fetchall()

            stat_rows = conn.execute(
                """
                SELECT
                    user_id,
                    SUM(CASE WHEN event_type = 'tts' THEN 1 ELSE 0 END) AS tts_count,
                    SUM(CASE WHEN event_type = 'clone' THEN 1 ELSE 0 END) AS clone_count,
                    SUM(CASE WHEN event_type IN ('tts', 'clone') THEN chars_count ELSE 0 END) AS total_chars,
                    SUM(CASE WHEN event_type IN ('tts', 'clone') THEN audio_duration_sec ELSE 0 END) AS total_audio_sec,
                    MAX(created_at) AS last_event_at
                FROM usage_events
                WHERE user_id IS NOT NULL
                GROUP BY user_id
                """
            ).fetchall()
            stats_by_uid = {r["user_id"]: dict(r) for r in stat_rows}
        finally:
            conn.close()

    result = []
    actor_role = actor["role"] if actor else "user"
    actor_id = actor["id"] if actor else -1

    for r in rows:
        u = _row_to_public(r)
        st = stats_by_uid.get(u["id"], {})
        tts_c = int(st.get("tts_count") or 0)
        clone_c = int(st.get("clone_count") or 0)
        u["tts_count"] = tts_c
        u["clone_count"] = clone_c
        u["total_generations"] = tts_c + clone_c
        u["total_chars"] = int(st.get("total_chars") or 0)
        u["total_audio_sec"] = round(float(st.get("total_audio_sec") or 0.0), 1)
        u["last_event_at"] = int(st.get("last_event_at") or 0)
        u["is_online"] = bool(u["last_seen_at"] and (now - u["last_seen_at"] <= 900))

        can_manage = (
            u["id"] != actor_id
            and u["role"] != "superadmin"
            and (actor_role == "superadmin" or u["role"] == "user")
        )
        u["can_delete"] = can_manage
        u["can_manage"] = can_manage
        result.append(u)
    return result


def list_all_users() -> List[dict]:
    return list_all_users_with_stats(None)


def add_admin_account(actor: dict, email: str, full_name: str, password: str, role: str = "admin") -> dict:
    """Allows superadmin or admin to create a new account (`role='admin'` or `role='user'`)."""
    if actor["role"] not in ("admin", "superadmin"):
        raise HTTPException(status_code=403, detail="Faqat adminlar foydalanuvchi qo'sha oladi")
    target_role = "admin" if role == "admin" else "user"
    email_norm = email.strip().lower()
    if "@" not in email_norm:
        raise HTTPException(status_code=400, detail="Email manzili noto'g'ri")

    now = int(time.time())
    with _db_lock:
        conn = _connect()
        try:
            existing = conn.execute(
                "SELECT * FROM users WHERE LOWER(email) = ?", (email_norm,)
            ).fetchone()
            if existing:
                if existing["role"] == "superadmin":
                    raise HTTPException(
                        status_code=403, detail="Superadmin rolini o'zgartirib bo'lmaydi"
                    )
                if existing["role"] == "admin" and actor["role"] != "superadmin":
                    raise HTTPException(
                        status_code=409, detail="Bu foydalanuvchi allaqachon admin"
                    )
                conn.execute(
                    "UPDATE users SET role = ?, created_by = ? WHERE id = ?",
                    (target_role, actor["email"], existing["id"]),
                )
                conn.commit()
                updated = conn.execute(
                    "SELECT * FROM users WHERE id = ?", (existing["id"],)
                ).fetchone()
                return _row_to_public(updated)

            if len(password) < 6:
                raise HTTPException(
                    status_code=400, detail="Parol kamida 6 ta belgi bo'lishi kerak"
                )
            cur = conn.execute(
                """
                INSERT INTO users (
                    email, full_name, password_hash, role, created_by, created_at,
                    auth_provider, is_blocked
                ) VALUES (?, ?, ?, ?, ?, ?, 'local', 0)
                """,
                (
                    email_norm,
                    full_name.strip() or email_norm.split("@")[0],
                    hash_password(password),
                    target_role,
                    actor["email"],
                    now,
                ),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
            return _row_to_public(row)
        finally:
            conn.close()


def update_account_by_admin(
    actor: dict,
    target_user_id: int,
    full_name: Optional[str] = None,
    role: Optional[str] = None,
    is_blocked: Optional[bool] = None,
    new_password: Optional[str] = None,
) -> dict:
    """
    Admin user management respecting strict hierarchy:
    - Superadmin cannot be blocked, demoted, or edited by others.
    - Regular Admins CANNOT block, demote, or edit other Admins or Superadmin.
    """
    if actor["role"] not in ("admin", "superadmin"):
        raise HTTPException(status_code=403, detail="Ruxsat yo'q")

    with _db_lock:
        conn = _connect()
        try:
            target = conn.execute(
                "SELECT * FROM users WHERE id = ?", (target_user_id,)
            ).fetchone()
            if not target:
                raise HTTPException(status_code=404, detail="Foydalanuvchi topilmadi")

            if target["role"] == "superadmin" and actor["id"] != target["id"]:
                raise HTTPException(
                    status_code=403, detail="Superadmin hisobini o'zgartirish taqiqlangan"
                )
            if target["role"] == "admin" and actor["role"] != "superadmin" and actor["id"] != target["id"]:
                raise HTTPException(
                    status_code=403,
                    detail="Siz boshqa adminlarni boshqara olmaysiz — faqat Superadmin boshqara oladi!",
                )

            if is_blocked is not None:
                if target["id"] == actor["id"] or target["role"] == "superadmin":
                    raise HTTPException(status_code=400, detail="Bu hisobni bloklab bo'lmaydi")
                conn.execute(
                    "UPDATE users SET is_blocked = ? WHERE id = ?",
                    (1 if is_blocked else 0, target_user_id),
                )

            if role is not None and role in ("user", "admin"):
                if target["role"] == "superadmin":
                    raise HTTPException(status_code=403, detail="Superadmin rolini o'zgartirib bo'lmaydi")
                if target["role"] == "admin" and role == "user" and actor["role"] != "superadmin":
                    raise HTTPException(
                        status_code=403,
                        detail="Faqat Superadmin adminlik huquqini bekor qila oladi",
                    )
                conn.execute("UPDATE users SET role = ? WHERE id = ?", (role, target_user_id))

            if full_name is not None and full_name.strip():
                conn.execute(
                    "UPDATE users SET full_name = ? WHERE id = ?",
                    (full_name.strip(), target_user_id),
                )

            if new_password is not None and new_password != "":
                if len(new_password) < 6:
                    raise HTTPException(
                        status_code=400, detail="Yangi parol kamida 6 ta belgidan iborat bo'lsin"
                    )
                conn.execute(
                    "UPDATE users SET password_hash = ? WHERE id = ?",
                    (hash_password(new_password), target_user_id),
                )

            conn.commit()
            updated = conn.execute(
                "SELECT * FROM users WHERE id = ?", (target_user_id,)
            ).fetchone()
            return _row_to_public(updated)
        finally:
            conn.close()


def delete_account(actor: dict, target_user_id: int) -> dict:
    if actor["role"] not in ("admin", "superadmin"):
        raise HTTPException(status_code=403, detail="Ruxsat yo'q")
    if actor["id"] == target_user_id:
        raise HTTPException(status_code=400, detail="O'z hisobingizni o'chira olmaysiz")

    with _db_lock:
        conn = _connect()
        try:
            target = conn.execute(
                "SELECT * FROM users WHERE id = ?", (target_user_id,)
            ).fetchone()
            if not target:
                raise HTTPException(status_code=404, detail="Foydalanuvchi topilmadi")
            if target["role"] == "superadmin":
                raise HTTPException(
                    status_code=403, detail="Superadmin hisobini o'chirish mutlaqo taqiqlangan!"
                )
            if target["role"] == "admin" and actor["role"] != "superadmin":
                raise HTTPException(
                    status_code=403,
                    detail="Siz boshqa adminlarni o'chira olmaysiz — faqat Superadmin o'chira oladi!",
                )
            conn.execute("DELETE FROM users WHERE id = ?", (target_user_id,))
            conn.commit()
            return _row_to_public(target)
        finally:
            conn.close()


# ---------------------- Rich Real Telemetry Aggregation ---------------------- #
def get_admin_telemetry(voices_map: Optional[Dict[str, dict]] = None, days: int = 14) -> Dict[str, Any]:
    now = int(time.time())
    voices_map = voices_map or {}
    users = list_all_users_with_stats(None)

    cutoff_ts = now - days * 86400
    with _db_lock:
        conn = _connect()
        try:
            totals = conn.execute(
                """
                SELECT
                    SUM(CASE WHEN event_type = 'tts' THEN 1 ELSE 0 END) AS total_tts,
                    SUM(CASE WHEN event_type = 'clone' THEN 1 ELSE 0 END) AS total_clones,
                    SUM(CASE WHEN event_type IN ('login', 'google_login') THEN 1 ELSE 0 END) AS total_logins,
                    SUM(CASE WHEN event_type IN ('tts', 'clone') THEN chars_count ELSE 0 END) AS total_chars,
                    SUM(CASE WHEN event_type IN ('tts', 'clone') THEN audio_duration_sec ELSE 0 END) AS total_audio_sec
                FROM usage_events
                """
            ).fetchone()

            lang_rows = conn.execute(
                """
                SELECT lang, COUNT(*) AS cnt, SUM(chars_count) AS chars, SUM(audio_duration_sec) AS sec
                FROM usage_events
                WHERE event_type IN ('tts', 'clone') AND lang != ''
                GROUP BY lang
                """
            ).fetchall()

            voice_rows = conn.execute(
                """
                SELECT voice_id, MAX(voice_name) AS vname, MAX(lang) AS vlang,
                       COUNT(*) AS uses_count, SUM(chars_count) AS total_chars,
                       SUM(audio_duration_sec) AS total_sec
                FROM usage_events
                WHERE event_type IN ('tts', 'clone') AND voice_id != ''
                GROUP BY voice_id
                ORDER BY uses_count DESC
                """
            ).fetchall()

            raw_recent_days = conn.execute(
                """
                SELECT event_type, chars_count, created_at
                FROM usage_events
                WHERE created_at >= ?
                """,
                (cutoff_ts,),
            ).fetchall()

            recent_feed = conn.execute(
                """
                SELECT id, user_id, user_email, user_name, event_type, voice_id, voice_name,
                       lang, chars_count, audio_duration_sec, elapsed_sec, output_filename,
                       status, created_at
                FROM usage_events
                ORDER BY id DESC
                LIMIT 60
                """
            ).fetchall()
        finally:
            conn.close()

    # Build exact 14-day calendar timeline in local time
    day_buckets: Dict[str, Dict[str, Any]] = {}
    today = datetime.date.today()
    month_names = ["Yan", "Fev", "Mar", "Apr", "May", "Iyun", "Iyul", "Avg", "Sen", "Okt", "Noy", "Dek"]
    for i in range(days - 1, -1, -1):
        d = today - datetime.timedelta(days=i)
        key = d.isoformat()
        day_buckets[key] = {
            "date": key,
            "label": f"{d.day:02d} {month_names[d.month - 1]}",
            "tts": 0,
            "clone": 0,
            "logins": 0,
            "chars": 0,
        }

    for ev in raw_recent_days:
        d_key = datetime.date.fromtimestamp(ev["created_at"]).isoformat()
        if d_key not in day_buckets:
            continue
        et = ev["event_type"]
        if et == "tts":
            day_buckets[d_key]["tts"] += 1
            day_buckets[d_key]["chars"] += int(ev["chars_count"] or 0)
        elif et == "clone":
            day_buckets[d_key]["clone"] += 1
            day_buckets[d_key]["chars"] += int(ev["chars_count"] or 0)
        elif et in ("login", "google_login"):
            day_buckets[d_key]["logins"] += 1

    # Merge voice usage with full registered Voice Bank so real 0s also appear cleanly
    voice_usage_map = {r["voice_id"]: dict(r) for r in voice_rows}
    all_voice_stats = []
    seen_vids = set()
    for vid, vmeta in voices_map.items():
        seen_vids.add(vid)
        vr = voice_usage_map.get(vid, {})
        all_voice_stats.append(
            {
                "voice_id": vid,
                "name": vmeta.get("name", vid),
                "lang": vmeta.get("native_lang", vr.get("vlang") or "uz"),
                "gender": vmeta.get("gender", "female"),
                "uses_count": int(vr.get("uses_count") or 0),
                "total_chars": int(vr.get("total_chars") or 0),
                "total_sec": round(float(vr.get("total_sec") or 0.0), 1),
            }
        )
    for vid, vr in voice_usage_map.items():
        if vid not in seen_vids:
            all_voice_stats.append(
                {
                    "voice_id": vid,
                    "name": vr.get("vname") or vid,
                    "lang": vr.get("vlang") or "uz",
                    "gender": "female",
                    "uses_count": int(vr.get("uses_count") or 0),
                    "total_chars": int(vr.get("total_chars") or 0),
                    "total_sec": round(float(vr.get("total_sec") or 0.0), 1),
                }
            )
    all_voice_stats.sort(key=lambda x: (-x["uses_count"], -x["total_chars"], x["name"]))

    lang_gen_counts = {"uz": 0, "ru": 0, "en": 0}
    for lr in lang_rows:
        lg = (lr["lang"] or "").lower()
        if lg in lang_gen_counts:
            lang_gen_counts[lg] = int(lr["cnt"] or 0)

    total_tts = int((totals["total_tts"] if totals else 0) or 0)
    total_clones = int((totals["total_clones"] if totals else 0) or 0)
    total_logins = int((totals["total_logins"] if totals else 0) or 0)
    total_chars = int((totals["total_chars"] if totals else 0) or 0)
    total_audio_sec = round(float((totals["total_audio_sec"] if totals else 0.0) or 0.0), 1)

    active_now = sum(1 for u in users if u["last_seen_at"] and (now - u["last_seen_at"] <= 900))
    active_24h = sum(1 for u in users if u["last_seen_at"] and (now - u["last_seen_at"] <= 86400))
    active_7d = sum(1 for u in users if u["last_seen_at"] and (now - u["last_seen_at"] <= 7 * 86400))

    top_users = sorted(
        users,
        key=lambda u: (-u["total_generations"], -u["login_count"], -(u["last_seen_at"] or 0)),
    )[:10]

    return {
        "summary": {
            "total_users": len(users),
            "total_admins": sum(1 for u in users if u["role"] in ("admin", "superadmin")),
            "blocked_users": sum(1 for u in users if u["is_blocked"]),
            "google_users": sum(1 for u in users if "google" in (u["auth_provider"] or "")),
            "active_now": active_now,
            "active_24h": active_24h,
            "active_7d": active_7d,
            "total_tts": total_tts,
            "total_clones": total_clones,
            "total_generations": total_tts + total_clones,
            "total_logins": total_logins,
            "total_chars": total_chars,
            "total_audio_sec": total_audio_sec,
        },
        "daily_series": list(day_buckets.values()),
        "feature_usage": [
            {"key": "tts", "label": "Nutq Sintezi (TTS)", "count": total_tts},
            {"key": "clone", "label": "Ovoz Klonlash", "count": total_clones},
        ],
        "lang_generations": lang_gen_counts,
        "voice_usage": all_voice_stats,
        "top_users": top_users,
        "recent_events": [dict(r) for r in recent_feed],
    }


# ---------------------- FastAPI Dependencies ---------------------- #
def _extract_token(
    authorization: Optional[str], session_cookie: Optional[str], query_token: Optional[str] = None
) -> Optional[str]:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization.split(" ", 1)[1].strip()
    if session_cookie:
        return session_cookie.strip()
    if query_token:
        return query_token.strip()
    return None


def get_current_user(
    authorization: Optional[str] = Header(default=None),
    auravoice_session: Optional[str] = Cookie(default=None),
    token: Optional[str] = Query(default=None),
) -> dict:
    tok = _extract_token(authorization, auravoice_session, token)
    payload = decode_session_token(tok) if tok else None
    if not payload:
        raise HTTPException(status_code=401, detail="Tizimga kirish talab qilinadi")
    user = get_user_by_id(int(payload["uid"]))
    if not user:
        raise HTTPException(status_code=401, detail="Sessiya yaroqsiz, qayta kiring")
    if user.get("is_blocked"):
        raise HTTPException(
            status_code=403, detail="Sizning hisobingiz administrator tomonidan bloklangan"
        )
    _touch_user_seen(user["id"])
    return user


def require_admin(
    authorization: Optional[str] = Header(default=None),
    auravoice_session: Optional[str] = Cookie(default=None),
    token: Optional[str] = Query(default=None),
) -> dict:
    user = get_current_user(authorization, auravoice_session, token)
    if user["role"] not in ("admin", "superadmin"):
        raise HTTPException(status_code=403, detail="Admin huquqi talab qilinadi")
    return user


# Initialize database, tables, settings & superadmin on import
init_db()

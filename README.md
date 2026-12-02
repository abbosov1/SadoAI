---
title: SadoAI
emoji: 🎙️
colorFrom: green
colorTo: yellow
sdk: docker
app_port: 7860
pinned: false
---

<p align="center">
  <img src="./web/logo-wordmark.svg" alt="SadoAI Logo" width="420" />
</p>

# 🎙️ SadoAI — O'zbek, Rus va Ingliz Tillari Uchun Ultra-Realistik AI Ovoz Platformasi

**SadoAI** — **F5-TTS (Flow Matching Diffusion Transformer)** hamda **Chatterbox Multilingual** modellariga asoslangan, **O'zbek**, **Rus** va **Ingliz** tillarida yuqori sifatli nutq sintezi (TTS), **Zero-Shot ovoz klonlash**, **Liquid Glass** zamonaviy veb-studiya va to'liq **RBAC Admin Panel / CMS** tizimini birlashtirgan platforma.

---

## 🌟 Asosiy Imkoniyatlar

- **Uch Tilli Nutq Sintezi (UZ / RU / EN)**:
  - **O'zbek tili**: Lotin va Kirill yozuvlarini avtomatik aniqlash, `o'`, `g'`, tutuq belgilari va sonlarni to'liq normalizatsiya qilish.
  - **Rus tili**: `ruaccent` urg'u qo'yish va tabiiy adabiy intonatsiya.
  - **Ingliz tili**: Sof va xalqaro talaffuz.
- **12+ Tayyor Ovozlar Kutubxonasi (Voice Library)**: 6 ayol va 6 erkak professional ovoz namunalari (`voices/`).
- **Zero-Shot Ovoz Klonlash**: 3–10 soniyalik audio namunadan yangi diktor ovozini bir zumda klonlash va saqlash.
- **Executive Liquid Glass UI & SPA Routing**:
  - Real URL routing (`/studio`, `/voices`, `/clone`, `/history`, `/admin`, `/admin/users`, `/admin/cms`, `/admin/voices`, `/admin/training`).
  - Mobile, Tablet va Desktop uchun to'liq moslashuvchan dizayn (Liquid Glass Hamburger Drawer + iOS Bottom Navigation).
- **Google OAuth 2.0 + RBAC Admin Panel + Site Control CMS**:
  - Google orqali kirish (One Tap & OAuth Redirect).
  - Real-time SQLite telemetriya, foydalanuvchilar faolligi, grafiklar va ro'yxatlar.
  - SuperAdmin va Admin rollari bilan xavfsiz boshqaruv hamda sayt matnlari/sozlamalarini CMS orqali jonli o'zgartirish.

---

## 🚀 Mahalliy (Local) Ishga Tushirish

```bash
git clone https://github.com/abbosov1/SadoAI.git
cd SadoAI

python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# .env faylini sozlash (Google OAuth uchun ixtiyoriy)
cp .env.example .env

# Veb-platformani ishga tushirish
python web_ui.py
```

Brauzerda oching: `http://localhost:7860`

---

## 🤗 HuggingFace Spaces'ga Joylash (Docker SDK)

Ushbu repository HuggingFace Spaces **Docker SDK** (`app_port: 7860`) uchun to'liq tayyorlangan (`Dockerfile` va `README.md` YAML konfiguratsiyasi kiritilgan):

1. HuggingFace'da yangi **Space** yarating (**SDK: Docker** tanlang, GPU yoki CPU).
2. Repository'ni Space'ga bog'lang yoki push qiling:
   ```bash
   git remote add hf https://huggingface.co/spaces/<HF_USERNAME>/SadoAI
   git push hf main
   ```
3. Space **Settings → Variables and secrets** bo'limida quyidagi secretlarni qo'shing (ixtiyoriy, Google OAuth va SuperAdmin uchun):
   - `GOOGLE_CLIENT_ID`
   - `GOOGLE_CLIENT_SECRET`
   - `SUPERADMIN_EMAIL`
   - `SUPERADMIN_INITIAL_PASS`
4. Google Cloud Console'da Space manzilini qo'shing:
   - **Authorized JavaScript origin:** `https://<HF_USERNAME>-sadoai.hf.space`
   - **Authorized redirect URI:** `https://<HF_USERNAME>-sadoai.hf.space/api/auth/google/callback`

---

## 📁 Loyiha Tuzilishi

```text
SadoAI/
├── Dockerfile                # HuggingFace Spaces & Docker deployment
├── requirements.txt          # Python kutubxonalari
├── .env.example              # Muhit o'zgaruvchilari shabloni
├── web_ui.py                 # FastAPI + Uvicorn launcher (port 7860)
├── config.py                 # Model va audio sozlamalari
├── server/
│   ├── api.py                # REST API + SPA HTML5 History routing
│   ├── auth.py               # JWT/HMAC Auth, Google OAuth, SQLite RBAC & Analytics
│   └── jobs.py               # Async sintez va o'qitish vazifalari
├── web/
│   ├── index.html            # SPA asosiy sahifa
│   ├── styles.css            # Warm Obsidian + Liquid Glass dizayn tizimi
│   ├── app.js                # SPA Router, Audio Studio, Charts & Admin CMS
│   ├── logo.svg              # Standalone SadoAI SVG ikonka
│   └── logo-wordmark.svg     # SadoAI gorizontal vektor logotipi
├── normalizer/               # UZ / RU / EN matn normalizatori
├── voices/                   # 12 ta tayyor ovoz namunalari + registry.json
├── inference/                # F5-TTS / Chatterbox sintezator va CLI
├── training/                 # Fine-tuning skriptlari (FP16 + EMA)
└── tests/                    # Avtomatik unit testlar
```

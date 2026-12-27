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

**SadoAI** — **OmniVoice (`k2-fsa/OmniVoice`)**, **Kokoro-82M ONNX**, **Chatterbox Uzbek** hamda **F5-TTS** modellarini birlashtirgan, **O'zbek**, **Rus** va **Ingliz** tillarida tezkor nutq sintezi (TTS), **Zero-Shot ovoz klonlash**, **Liquid Glass** zamonaviy veb-studiya va to'liq **RBAC Admin Panel / CMS** tizimi.

---

## O‘zbekcha nutq studiyasi · Ubuntu

[Onlayn demo](https://huggingface.co/spaces/abbosov/sadoai) · [Sinovlar va cheklovlar](PROJECT-NOTES.md) · [API va Telegram](SERVICE.md)

Kompyuterda loyiha papkasidan ishga tushiring. Python 3.12, `venv` va `curl` tavsiya etiladi. Dastlabki o‘rnatish va model yuklash uchun internet va bir necha GB bo‘sh joy kerak.

```bash
bash start-local.sh
```

Sahifa avtomatik ochiladi. Manzil `http://127.0.0.1:8913/`. Dastur alohida muhit yaratadi. NVIDIA aniqlansa PyTorch CUDA 12.8 paketlarini tanlaydi. Drayverni o‘zgartirmaydi. CUDA ishlamasa yoki bo‘sh GPU xotirasi 3000 MiB dan kam bo‘lsa, avtomatik rejim CPU’dan foydalanadi. GPU xotirasi hisoblash paytida tugasa, amal CPU’da qayta boshlanadi. Xotirani tejash uchun bir paytda bitta katta mahalliy model ishlaydi.

- **Ovoz** uchun Nilufar yoki Jasur, 24 kHz [OmniVoice](https://huggingface.co/k2-fsa/OmniVoice) tanlang. 32 qadam bilan boshlang. 40 qadam ko‘proq vaqt talab qiladi. Model og‘irliklari CC BY-NC, faqat notijoriy foydalanish uchun. Matnni yaratishdan oldin talaffuzni tekshirish mumkin.
- **Nutq** uchun mahalliy [Whisper Turbo Uzbek](https://huggingface.co/qirol4006/Whisper-3-turbo-uzbek) yoki Xorazm tanlanganda [Xorazm Turbo](https://huggingface.co/ruzikajon/xorazm-whisper-turbo) ishlaydi. Toshkent va Farg‘ona uchun Turbo umumiy modeldan foydalanadi. Ovoz STT va GigaAM brauzerda sheva hamda atamalarni inobatga oladi. Bir xil audioni boshqa model bilan solishtirish mumkin.
- **Qo‘shimcha buyruqlar**. `bash start-local.sh --device cpu` GPU’siz ishlaydi. `bash start-local.sh --prepare` mahalliy modellar va veb-manifest fayllarini oldindan yuklab, dasturdan chiqadi. Brauzerning boshqa modellari birinchi foydalanishda internet so‘rashi mumkin. `Ctrl+C` serverni to‘xtatadi.

### Qurilmani tekshirish

`bash start-local.sh --check` buyrug‘i saytni ochmasdan ikkala Turbo modelida ochiq namunani taniydi va Nilufar ovozida sinov jumlasini yaratadi. Birinchi safar modellar yuklanadi. Har bir satrda ishlagan qurilma, audio uzunligi, hisoblash vaqti va RTF ko‘rsatiladi. Masalan, RTF 0,5 bo‘lsa, 4 soniya audio uchun 2 soniya hisoblash ketgan. Oddiy yuklash vaqti hisobga olinmaydi. CUDA ishlatilsa, PyTorch ajratgan eng yuqori GPU xotirasi MiB da chiqadi. Bu butun qurilmaning sarfi emas. GPU xotirasi tugasa, protsessorga o‘tish alohida ko‘rsatiladi. Mikrofonga ruxsat va shaxsiy fayl kerak emas.

[Hududlar bo‘yicha sinov natijalari](PROJECT-NOTES.md) · [Qayta o‘lchash tartibi](WEB.md#regional-uzbekvoice-checks)

## Brauzerda ishga tushirish

**27-dekabr.** [Hujjat, jonli diktovka va tembr tanlash](WEB.md) brauzerda ishlaydi. [Mahalliy API va Telegram bot](SERVICE.md) uchun alohida jarayon kerak.

[Statik demo](https://abbosov-sadoai.static.hf.space/) uchun `python serve_web.py` buyrug‘ini bajaring. [WEB.md](WEB.md) da Chrome bilan tekshirish tartibi bor. Bu versiya foydalanuvchining qurilmasida hisoblaydi. Quyidagi Studio, hisoblar, serverdagi klonlash va administrator paneli alohida Python serverini talab qiladi. Statik Space’ga Docker loyihasini to‘liq yubormang.

## 🌟 Asosiy Imkoniyatlar

- **Ko'p-Modelli AI Sintez (Multi-Engine)**:
  - **⚡ OmniVoice (Default — UZ / RU / EN)**: 600+ tilni qo'llab-quvvatlaydigan tezkor diffusion model va Zero-Shot ovoz klonlash.
  - **🚀 Kokoro-82M ONNX (EN — Ultra-Tez)**: Ingliz tili uchun soniyadan kam vaqtda ishlovchi yengil ONNX model.
  - **🎙️ SadoAI Pro (Chatterbox-UZ + F5-TTS RU/EN + RUAccent)**: O'zbek va Rus tillari uchun maxsus ixtisoslashgan studiya modellari.
- **6 Ta Saralangan Studiya Ovozi (Voice Library)**: Har bir til uchun 1 ayol + 1 erkak diktor (`Nilufar`, `Jasur`, `Tatiana`, `Dmitry`, `Emma`, `David`).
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

## 2026-12-26 · Nutqni tanish, ovoz yaratish va subtitrni tuzatish

Brauzerda ovoz, transkripsiya va tarjima alohida ishchi oqimda bajariladi. Bekor qilish ishlayotgan modelni to‘xtatadi. O‘zbekcha Whisper til kodi tuzatildi. Stereo kanallari teskari fazada bo‘lsa kuchliroq kanal ishlatiladi. Sukunat va buzilgan yozuv model yuklanishidan oldin tekshiriladi. O‘zbekcha sana va kasrlar, ruscha foizlar talaffuzi yaxshilandi. Inglizcha va ruscha tanish uchun Tiny yoki Base tanlash mumkin.

Masalan, o‘zbekcha namunani matnga aylantiring. “Subtitr matnini tuzatish” bo‘limida joy nomini tahrirlang. Asl va tuzatilgan SRT fayllari bir xil vaqt belgilarini saqlaydi. To‘g‘ri matnga `Toshkentdan Samarqandga soat sakkizda jo‘naymiz.` kiriting. WER asl javobni baholaydi. Har bir tanish uchun oxirgi hisob til, model, sharoit va tenglashtirish bo‘yicha guruhlanadi. Tinglash baholari va WER alohida CSV fayllarga saqlanadi. Hisobotlar audio yoki matn saqlamaydi.

Lokal Studio serverida sonlar, aralash yozuv va qisqartmalar tekshiriladi. Oddiy hisobga tegishli ishlar va WAV fayllari foydalanuvchi bo‘yicha ajratildi. Administratorlar umumiy tarixni ko‘ra oladi. Eski egasiz fayllar oddiy hisobda ko‘rinmaydi. Audio hajmi 40 MB, klon namunasi 30 s, boshqa yuklamalar 180 s bilan cheklangan. Ish tugashi yoki xato berishidan so‘ng vaqtinchalik yozuv o‘chiriladi.

Tekshirish uchun `python -m unittest discover -s tests -v`, `node --test test_*.mjs` va [WEB.md](WEB.md) dagi brauzer hamda API sinovlarini bajaring. Tarmoq va model xotirasi zarur. “Samarqand” nomi ikkala tilda ham xato chiqishi mumkin. Tayyor namunalar va sun’iy shovqin mustaqil sheva sinovi o‘rnini bosa olmaydi. Tinglash baholarini odam beradi. Model qayta o‘qitilmadi.

## 2026-12-26 · Fon shovqinini ixtiyoriy kamaytirish

Bir xil yozuvni yuklab, avval filtrsiz, keyin “Bir maromdagi fon shovqinini kamaytirish” bilan matnga aylantiring. Asl fayl, davomiylik va vaqtlar saqlanadi. Filtr bilan olingan natijalar WER hisobotida alohida guruhga tushadi.

20 dB sun’iy shovqin qo‘shilgan ruscha namunada filtr bilan xato 5/7 dan 3/7 ga tushdi, lekin model 8 o‘rniga 18 deb yozdi. Filtrli va filtrsiz inglizcha natija 0/8, o‘zbekcha natija 1/5 bo‘ldi. Har bir tilga bittadan jumla ishlatildi. Raqam, vaqt va joy nomlarini audio bilan solishtiring. [Sinov jurnali](https://github.com/abbosov1/SadoAI/actions/runs/51928079444).

Tekshirish uchun `node --test test_audio.mjs` va WEB.md dagi Chrome sinovini bajaring. Filtr nutqni ham susaytirishi mumkin, shu sababli u sukut bo‘yicha o‘chiq.

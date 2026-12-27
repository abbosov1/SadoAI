# SadoAI mahalliy API va Telegram

Python 3.12, curl va Chromium ishlaydigan kompyuter kerak. Brauzer dvigateli modellarni birinchi marta internetdan oladi. Alohida virtual muhit ishlating.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-service.txt
python -m playwright install --with-deps chromium
python serve_web.py --prepare
python tests/service_smoke.py
python studio_service.py
```

Terminalda kamida 24 belgili tasodifiy maxfiy kalit kiriting. Kalitni kod, blog yoki xabarga joylamang. Boshqa terminalda shu kalit bilan tekshiring.

```bash
read -rsp "SadoAI key " KEY
curl --fail -H "Authorization: Bearer $KEY" http://127.0.0.1:8914/health
curl --fail -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' \
  -d '{"text":"Bugun Toshkentda havo yaxshi.","lang":"uz","voice":"default","style":"natural"}' \
  http://127.0.0.1:8914/v1/speech -o ovoz.wav
curl --fail -H "Authorization: Bearer $KEY" -F audio=@ovoz.wav -F lang=uz -F model=ovoz -F region=tashkent \
  http://127.0.0.1:8914/v1/transcribe
unset KEY
```

| POST | Kirish | Natija |
| --- | --- | --- |
| `/v1/speech` | JSON `text`, `lang` (uz/ru/en), `voice` (default/man/woman), o‘zbekchada `style` (natural/calm/story/news/original) | WAV |
| `/v1/transcribe` | form `audio` (30 MB), `lang`, ixtiyoriy `context` (160 belgi), `model` (ovoz/large/whisper), `region` (general/tashkent/fergana/khorezm) | JSON `text`, `srt` |
| `/v1/translate` | JSON `text` (1200 belgi), `lang`, `target` | JSON `text` |
| `/v1/clone` | form `text` (240 belgi), `audio` (3–12 s, 8 MB), `lang`, `consent=true` | Sun’iy WAV |

Faqat o‘zingiz yoki egasi ruxsat bergan ovozdan foydalaning. Sun’iy ovozni asl yozuv deb tarqatmang. `SADO_API_KEY` bilan kalitni muhit orqali berish ham mumkin. Xizmat faqat 127.0.0.1 da bitta topshiriqni bajaradi. Navbat 20 soniyadan oshsa 503 qaytaradi. Model hajmi, media kodeklari, cheklovlar va litsenziyalar [brauzer demosidagi](WEB.md) bilan bir xil. Ochiq internetga bevosita chiqarmang.

`model=large` GigaAM 600M ni tanlaydi. Sheva yordamchilari faqat o‘zbekcha Ovoz STT va GigaAM bilan ishlaydi. Bu API brauzer modellaridan foydalanadi. CUDA studiyasi alohida `bash start-local.sh` bilan ochiladi.

## Telegram

`python studio_service.py --telegram` buyrug‘idan keyin BotFather tokeni va kirishi mumkin bo‘lgan foydalanuvchilarning raqamli Telegram ID larini vergul bilan ajratib kiriting. Doimiy serverda maxfiy o‘zgaruvchilar `SADO_TELEGRAM_TOKEN` va `SADO_TELEGRAM_USERS` ishlaydi. `SADO_API_KEY` ham berilsa, ikkala xizmat birga ishga tushadi. Bitta polling jarayoni yetarli. Statik Space Python xizmatlarini ishga tushirmaydi.

Shaxsiy chatda `/lang uz` yuboring. `/region tashkent`, `/region fergana` yoki `/region khorezm` o‘zbekcha tanishni shu suhbatga moslaydi. `/region general` yordamchini o‘chiradi. 3 daqiqa va 10 MB gacha ovozli xabar matnga aylanadi. `/uz Salom`, `/ru Привет` va `/en Hello` WAV qaytaradi. `/to en Bugun havo yaxshi` tarjima qiladi. Xabarlar Telegram va bot serveri orqali o‘tadi. Bot ovoz klonlamaydi. `Ctrl+C` bilan to‘xtating. Haqiqiy token kerak bo‘lmagan testlar Telegram javobini taqlid qiladi.

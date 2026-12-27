# Loyiha yangiliklari

## 2026-12-27 · Hujjat, jonli nutq va ovoz tembri

[Demo](https://abbosov-sadoai.static.hf.space/) da matnli PDF, DOCX, TXT, MD yoki SRT ni oching. “Bugun Toshkentdan Samarqandga boramiz” jumlasini odatiy ovoz bilan, keyin erkak yoki ayol tembri bilan tinglang. OpenVoice V2 o‘z ovozingizdan 3–12 soniyalik ruxsatli namuna qabul qiladi. Muvaffaqiyatli sintezdan keyin namuna va rozilik maydoni tozalanadi. Tembr almashish 240 belgigacha. Tarjimani oddiy ovozda tinglashda eski 220 belgi chegarasi olib tashlandi. Natija sun’iy va talaffuz xato bo‘lishi mumkin.

Mikrofonda mahalliy diktovka bo‘laklab ishlaydi. Ismlar qatoriga “Toshkent, Samarqandga” yozib o‘zbekcha namunani qayta sinang. Xorazm variantida “Galdim!” uchun “Keldim!” taklifini tekshiring. Uch hudud bo‘yicha tahrir qoidalari va lug‘at yangi sheva modeli o‘rnini bosmaydi. WER dastlabki natijadan hisoblanadi. Audio va videoda 30 daqiqa yoki 250 MB gacha, xotirasi kam qurilmalarda qisqaroq fayl ishlating.

`node --test test_*.mjs` va [Chrome sinovi](WEB.md) hujjat, rozilik, audio va subtitrlarni tekshiradi. [API va Telegram](SERVICE.md) uchun `python tests/service_smoke.py` ni bajaring. Telegram server va alohida token talab qiladi. Serverda ham rozilik majburiy, umumiy ovoz kutubxonasiga faqat administrator qo‘sha oladi.

## 2026-12-26 · Fon shovqinini ixtiyoriy kamaytirish

Bir xil yozuvni yuklab, avval filtrsiz, keyin “Bir maromdagi fon shovqinini kamaytirish” bilan matnga aylantiring. Asl fayl, davomiylik va vaqtlar saqlanadi. Filtr bilan olingan natijalar WER hisobotida alohida guruhga tushadi.

20 dB sun’iy shovqin qo‘shilgan ruscha namunada filtr bilan xato 5/7 dan 3/7 ga tushdi, lekin model 8 o‘rniga 18 deb yozdi. Filtrli va filtrsiz inglizcha natija 0/8, o‘zbekcha natija 1/5 bo‘ldi. Har bir tilga bittadan jumla ishlatildi. Raqam, vaqt va joy nomlarini audio bilan solishtiring. [Sinov jurnali](https://github.com/abbosov1/SadoAI/actions/runs/51928079444).

Tekshirish uchun `node --test test_audio.mjs` va WEB.md dagi Chrome sinovini bajaring. Filtr nutqni ham susaytirishi mumkin, shu sababli u sukut bo‘yicha o‘chiq.

## 2026-12-26 · Nutqni tanish, ovoz yaratish va subtitrni tuzatish

Brauzerda ovoz, transkripsiya va tarjima alohida ishchi oqimda bajariladi. Bekor qilish ishlayotgan modelni to‘xtatadi. O‘zbekcha Whisper til kodi tuzatildi. Stereo kanallari teskari fazada bo‘lsa kuchliroq kanal ishlatiladi. Sukunat va buzilgan yozuv model yuklanishidan oldin tekshiriladi. O‘zbekcha sana va kasrlar, ruscha foizlar talaffuzi yaxshilandi. Inglizcha va ruscha tanish uchun Tiny yoki Base tanlash mumkin.

Masalan, o‘zbekcha namunani matnga aylantiring. “Subtitr matnini tuzatish” bo‘limida joy nomini tahrirlang. Asl va tuzatilgan SRT fayllari bir xil vaqt belgilarini saqlaydi. To‘g‘ri matnga `Toshkentdan Samarqandga soat sakkizda jo‘naymiz.` kiriting. WER asl javobni baholaydi. Har bir tanish uchun oxirgi hisob til, model, sharoit va tenglashtirish bo‘yicha guruhlanadi. Tinglash baholari va WER alohida CSV fayllarga saqlanadi. Hisobotlar audio yoki matn saqlamaydi.

Lokal Studio serverida sonlar, aralash yozuv va qisqartmalar tekshiriladi. Oddiy hisobga tegishli ishlar va WAV fayllari foydalanuvchi bo‘yicha ajratildi. Administratorlar umumiy tarixni ko‘ra oladi. Eski egasiz fayllar oddiy hisobda ko‘rinmaydi. Audio hajmi 40 MB, klon namunasi 30 s, boshqa yuklamalar 180 s bilan cheklangan. Ish tugashi yoki xato berishidan so‘ng vaqtinchalik yozuv o‘chiriladi.

Tekshirish uchun `python -m unittest discover -s tests -v`, `node --test test_*.mjs` va [WEB.md](WEB.md) dagi brauzer hamda API sinovlarini bajaring. Tarmoq va model xotirasi zarur. “Samarqand” nomi ikkala tilda ham xato chiqishi mumkin. Tayyor namunalar va sun’iy shovqin mustaqil sheva sinovi o‘rnini bosa olmaydi. Tinglash baholarini odam beradi. Model qayta o‘qitilmadi.

## 2026-12-26 · WER bo‘yicha xatolarni ajratish

“Aniqlikni tekshirish” bo‘limida to‘g‘ri matnga `o‘t`, natijaga `ot` kiriting. WER hisobida tushib qolgan, ortiqcha va almashtirilgan so‘zlar alohida sanaladi. Tenglashtirish yoqilganda so‘z ichidagi turli apostroflar bir xil hisoblanadi, apostrofning tushib qolishi esa xato. Bo‘sh natija 100% xato beradi.

Tekshirish uchun `node --test test_quality.mjs` buyrug‘ini bajaring. Hisob joriy matnga tegishli. Modelni baholash uchun natijani tahrirlashdan oldin tekshiring. Vaznlar o‘zgarmadi.

## 2026-12-22 · Amaliy sinov

Transkripsiya ostida to‘g‘ri matnni kiriting. So‘z bo‘yicha xatoni (WER) tahrirdan oldin hisoblang. Tinish belgilarini tenglashtirishni o‘chirib, natijani solishtiring.

Brauzerda 320, 390 va 1 300 px kengliklarda sinov o‘tdi. Model qayta o‘qitilmadi.

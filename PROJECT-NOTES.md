# Loyiha yangiliklari

## 2027-01-02 · Audio manbasi va mikrofon ishlovi

Asl natija va oldingi solishtirma natija uchun alohida manba/ishlov yozuvi qo‘shildi. Yuklangan audio, ichki namuna, mikrofon yozuvi, mahalliy jonli mikrofon va brauzer diktovkasi farqlanadi. Mikrofon yo‘llarida faqat brauzer yo‘lga bildirilgan `noiseSuppression` va `echoCancellation` qiymatlari olinadi (yoqilgan/o‘chirilgan/noma’lum); boshqa sozlama yoki qurilma identifikatori saqlanmaydi. Ilova filtri holati tanish boshlanishida qayd qilinadi. Brauzer bildirgan holat qurilma/OS ishlovini tasdiqlamaydi; faylning boshlang‘ich ishlovi noma’lum. Filtrni o‘chirish xom mikrofon signali degani emas. WER CSV, modellar, tanish, subtitrlar va mikrofon so‘rov sozlamalari o‘zgarmadi. Sun’iy yo‘llar bilan nazorat sinovlari bor; fizik mikrofon, model aniqligi va shovqin kamaytirish samarasi ushbu o‘zgarish bilan o‘lchanmagan.

## 2027-01-01 · Xorazm lug‘ati bilan ixtiyoriy matn tahriri sinovi

Kurbanova, Lola; Sharipov, Maksud; Kuriyozov, Elmurod (2026), [A Morphologically Annotated Lexical Dataset of Khorezm Dialect–Standard Uzbek Word Correspondences](https://data.mendeley.com/datasets/6vyt9krx4k/3), Mendeley Data, V3, 8-iyul 2026, DOI `10.17632/6vyt9krx4k.3`, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Rasmiy CSV (`Lexical Dataset of Khorezm Dialect-POS.csv`, 107 936 bayt, SHA-256 `31b736b2e1c34afecd4b82e9064667f23dd6fffa23d72ef0d59363f8e90f1fcc`) bir marta yuklandi: 11 ustun, 1 445 ta qator va takrorlanmagan ID. Bu audio emas; `Khorezm-inf` va `Uzbek-inf` ustunlaridagi shakllardan kichik diagnostika tanlandi, to‘liq jadval yoki o‘zgartirilgan dataset repoga qo‘shilmadi.

[Manba](https://github.com/abbosov1/SadoAI/blob/6774415b8eba44e873a95227b4cfc54e1c6a2741/webapp/words.mjs): `suggestions()` va `installGlossary()` funksiyalari Node.js’da o‘sha Git blob (`5c357ef768f773fa5208786a85c9d0a8a2e9ac44`, mustaqil qayta hisoblangan) bilan ishlatildi. O‘zbek tili va Xorazm hududi tanlandi, shaxsiy lug‘at va ismlar qatori bo‘sh. Natijani ko‘rishdan oldin qatorlar belgilandi: fonetik/fe’l 291, 292, 304, 293; kelishik/ko‘plik 2, 6, 9, 303; egalik 8, 11, 13, 266. Qatorlar bir-biriga bog‘liq grammatik belgilarni ham o‘z ichiga oladi; 304 va 293 bir ildizga aloqador, 291 va 292 mavjud qoidalarga yaqin. Shu sababdan bu tanlama mustaqil, ko‘r usuldagi benchmark emas.

| Tanlangan guruh | Lug‘atdagi shaklga mos taklif | Taklif yo‘q | O‘zgargan, mos kelmagan taklif |
| --- | ---: | ---: | ---: |
| Fonetik/fe’l | 2/4 | 2 | 0 |
| Kelishik/ko‘plik | 0/4 | 4 | 0 |
| Egalik | 0/4 | 4 | 0 |
| Jami | 2/12 | 10 | 0 |

Moslik apostrofning turli yozuvlarini tenglashtirib hisoblandi; shakl to‘liq lug‘atdagi muqobilga mos bo‘lsa mos taklif deb olindi. Masalan, 291 va 292 qatorlarda `Galding` va `Goʻrdim` uchun mos taklif chiqdi. Taklif bermaslik xato tahrir emas. Adabiy shakllardan olingan 6 nazorat (291, 292, 304, 303, 8, 11) o‘zgarmadi. 18/18 holatda sun’iy DOM elementlari bilan haqiqiy ko‘rib chiqish tugmasi funksiyasi tahrirlanadigan matnni qabul qilishdan oldin o‘zgartirmadi; taklif ko‘rinishi va qabul tugmasi holati kutilgandek bo‘ldi, hudud o‘chirilganda ham matn aynan saqlandi. To‘liq brauzer, asl audio yoki WER eksporti ushbu sinovda ishlatilmadi.

Bu faqat alohida so‘z shakllari, gap ichidagi ma’no yoki morfologiya mustaqil ona tilida so‘zlovchi mutaxassis tomonidan tasdiqlanmagan. Ikki taklifning mosligi yangi ASR aniqligi yoki sheva WER ko‘rsatkichi emas. Keyingi sinov uchun Xorazm shevasini biluvchi inson tekshirgan kontekstli gaplar, to‘g‘ri shakl va tahrir qilinmasligi kerak bo‘lgan holatlar oldindan belgilansin. Asl transkripsiya so‘zlovchining aynan aytgan so‘zlari sifatida saqlansin; adabiy muqobillar faqat alohida ixtiyoriy taklif bo‘lsin. Shu kichik tanlama asosida yangi qoidalar avtomatik qo‘shilmadi; model, vazn, dastur va demo o‘zgarmadi.

## 2027-01-01 · Ikki CTC modelining juft yozuvlardagi farqi

[2026-12-27 sinovining arxiv jurnali](https://github.com/abbosov1/SadoAI/actions/runs/52066316925): [Ovoz STT ishi](https://github.com/abbosov1/SadoAI/actions/runs/52066316925/job/160990616395) va [GigaAM ishi](https://github.com/abbosov1/SadoAI/actions/runs/52066316925/job/160990616682). Ikkalasi ham o‘sha `058e8f4157b8289ce09c504aa186a88575b8bec3` commitidan ishlagan. [Arxivdagi benchmark kodi](https://github.com/abbosov1/SadoAI/blob/058e8f4157b8289ce09c504aa186a88575b8bec3/tests/uz_benchmark.py) bir xil o‘zgarmas dataset reviziyalaridan (podcast `a397215c80771174cdc63ef83dce79bf8d6c06fd`, FLEURS `70bb2e84b976b7e960aa89f1c648e09c59f894dd`) fayl tartibida dastlabki oltita 2–25 soniyali yaroqli namunani tanlaydi. Jurnallardagi tartib va har bir reference so‘z soni ikki ishda mos; audio identifikatorlari yoki hashlar loglanmagani uchun har bir fayl baytlarini mustaqil tasdiqlab bo‘lmaydi.

| Neytral sozlama | Reference so‘zlari (6 yozuv tartibida) | Ovoz STT 220M xatolari | GigaAM 600M xatolari | GigaAM: kam / ko‘p / teng xatoli yozuvlar |
| --- | --- | --- | --- | --- |
| Toshkent podkasti | 27, 35, 30, 35, 35, 51 | 10, 4, 11, 9, 1, 13 | 10, 5, 10, 4, 4, 14 | 2 / 3 / 1 |
| FLEURS | 16, 8, 19, 20, 28, 19 | 0, 0, 0, 9, 6, 0 | 0, 0, 0, 7, 6, 0 | 1 / 0 / 5 |

Avvalgi jami WER saqlanadi: podkast 48/213 = 22,54% va 47/213 = 22,07%; FLEURS 15/110 = 13,64% va 13/110 = 11,82%. Kattaroq model podkastda jami bir xatoga yaxshiroq bo‘lsa-da, oltita yozuvdan uchtasida xatolari ko‘paygan. Faqat arxiv natijasiga keyin qilingan sezgirlik hisobi: to‘rtinchi yozuv (logdagi nol asosli 3-indeks, 35 so‘z) olib tashlansa, Ovoz STT 39/178, GigaAM 43/178 xato beradi. Bu yangi sinov yoki namuna tanlash uchun tavsiya emas; kichik tanlama tartibining bitta yozuvga bog‘liqligini ko‘rsatadi. Bir xil tahrir soni matnlar bir xil degani emas.

Shu ikki alohida CI ishida benchmark `elapsed` yig‘indisi, avval demo ishlanganidan keyin, neytral podkast uchun Ovoz STT 20 804 ms va GigaAM 50 915 ms (taxminan 2,45 baravar), FLEURS uchun 14 712 ms va 36 854 ms (taxminan 2,51 baravar) bo‘lgan. Bu `transcribeFile` chaqiruvining o‘lchovi; ishlarning qurilmalari tengligi, har bir audio davomiyligi hamda cold/warm yuklanish ulushi logda nazorat qilinmagan. Shu sabab RTF, GPU tezligi yoki foydalanuvchi qurilmasidagi ustunlik deb talqin qilinmaydi.

Yangi model yoki standart model tanlovi o‘zgartirilmagan. Podkast referencelari avtomatik; tanlanma model va sozlama ishlab chiqishda ishlatilgan, mustaqil so‘zlovchilar to‘plami yoki barcha shevalar sinovi emas. Keyingi alohida sinovdan oldin ruxsatli, yangi so‘zlovchi va yozuvlar ro‘yxati, audio hashlarini xususiy manifestda saqlash, mustaqil inson referencelari, bir xil normalizatsiya, bir xil qurilma va cold/warm vaqt protokoli belgilansin. Har bir yozuv va har bir model uchun bir xil sharoitda bir marta tanish: WER bilan birga xato kamaygan/ko‘paygan yozuvlar soni, davomiylik va vaqtni alohida hisoblash kerak. Bu faqat avvalgi jurnallarni tekshirish va qayta hisoblash; yangi audio yuklanmadi, inferensiya, og‘irlik, kod yoki demo o‘zgarmadi. Mahalliy HTML nashri kutilmoqda.

## 2027-01-01 · WER hisobida baholangan tanish urinishlari

Guruh hisobotidagi `ta audio` yozuvi `ta baholangan tanish urinishi` deb aniqlashtirildi. Bir audioni qayta tanib baholash yangi urinish qo‘shadi; shu natijani qayta baholash oldingi bahoni almashtiradi. Eski CSV ustuni `clips` nomi va qiymatlari moslik uchun saqlandi: bu noyob audio fayllar soni emas, baholangan tanish urinishlari soni. WER formulasi va guruhlash o‘zgarmadi.

Sun’iy ikki so‘zli misol: birinchi yozuv to‘qqiz marta xatosiz, ikkinchi yozuv bir marta ikki xato bilan baholansa, 10 urinishdagi 20 so‘z va ikki xato 10% WER beradi; bu ikki noyob yozuvni bittadan baholashdagi 50% bilan bir xil emas. Avvalgi aniq manba funksiyalari bilan bu hisob takrorlandi. `node --test test_empty_wer.mjs` va `python tests/browser_smoke.py` regressiyalari bir xil yozuv, qayta baholash, ikki model, sharoit, bo‘sh natija, bekor qilingan va qo‘lda kiritilgan matn holatlarini tekshiradi. Sun’iy WAV va boshqarilgan worker javoblari hisobning tekshiruvi, yangi model aniqligi yoki sheva sinovi emas.

## 2026-12-28 · DOCX matnida so‘z chegaralarini saqlash

Word hujjatlaridagi matn o‘qish vositasida bevosita matn run ichidagi tab (`w:tab`), satr uzilishi (`w:br`) va qaytish (`w:cr`) bo‘sh joyga aylantiriladi. Masalan, `Narx` + tab + `500` + satr uzilishi + `dollar` + qaytish + `Jami` avval `Narx500dollarJami` chiqarsa, yangi ajratishda `Narx 500 dollar Jami` chiqadi. Oddiy formatlash tufayli bo‘lingan `Tosh` va `kent` bir so‘zligicha qoladi; paragraf va tab-stop sozlamalari ham tekshirildi. Haqiqiy generatsiya qilingan DOCX paketlari bilan Node orqali (XML DOM mos adapteri bilan) eski ajratish 3/4, yangi ajratish 4/4 aniq mos keldi. `python tests/browser_smoke.py` ichiga to‘rtta brauzer regressiyasi qo‘shildi; bu o‘zgarish model vaznlarini yoki TTS/ASR aniqligini o‘zgartirmaydi.

## 2026-12-27 · Farg‘ona va Xorazmdan o‘qib berilgan matnlar

[UzbekVoice sinovida](https://github.com/abbosov1/SadoAI/actions/runs/52072411071) har hududdan 12 xil ishtirokchining bittadan yozuvi olindi. [Manba](https://huggingface.co/datasets/DavronSherbaev/uzbekvoice-filtered) bo‘yicha hudud gapiruvchiga tegishli. Yozuvlarda adabiy matn o‘qiladi. Bu kichik tanlama erkin suhbatdagi sheva shakllarini, bir hududning barcha vakillarini yoki yangi so‘zlarni tanish darajasini o‘lchamaydi. Ma’lumotlar modellarning o‘qitish to‘plamiga kirgan-kirmagani noma’lum.

| Model | Farg‘ona, 80 so‘z | Xorazm, 70 so‘z |
| --- | ---: | ---: |
| Ovoz STT 220M | 4 xato · 5,00% | 2 xato · 2,86% |
| GigaAM 600M | 2 xato · 2,50% | 2 xato · 2,86% |
| Umumiy Whisper Turbo | 15 xato · 18,75% | 7 xato · 10,00% |
| Xorazm Whisper Turbo | sinovga kiritilmadi | 29 xato · 41,43% |

Brauzerdagi ikkala model bilan ham hudud tanlanganda va umumiy rejimda jami so‘z xatolari soni bir xil chiqdi. Mahalliy sahifada adabiy matn va erkin sheva uchun tanlov tushuntirildi. Xatolar tahrirgacha bo‘lgan natijadan hisoblandi. [Sinovni takrorlash](WEB.md#regional-uzbekvoice-checks) uchun GitHub Actions ichidan “Regional Uzbek speech”ni ishga tushiring. Yozuv va gapiruvchining identifikatori hisobotga kirmaydi.

`bash start-local.sh --check` ikki tanish modeli va Nilufar ovozini tekshiradi. Har bir satrda hisoblashni bajargan qurilma, audio va hisoblash davomiyligi, RTF va CUDA ishlaganda PyTorch ajratgan maksimal GPU xotirasi chiqadi. [Avtomatik tekshiruv](https://github.com/abbosov1/SadoAI/actions/runs/52072547217) CPU’da bajarildi. Sinov serverida 3,69 soniyali namuna uchun umumiy Turbo 17,27 soniya, Xorazm Turbo 17,11 soniya sarfladi. OmniVoice 2,16 soniyalik ovozni 104 soniyada yaratdi. Bu bir martalik CPU o‘lchovi. GPU tezligi va xotirasi har bir qurilmada alohida o‘lchanadi. Bu buyruq qurilma sinovi, sheva bahosi esa yuqoridagi alohida tajribadan olingan.

## 2026-12-27 · O‘zbekcha talaffuz, shevalar va mahalliy studiya

[Demoda](https://huggingface.co/spaces/abbosov/sadoai) “Bugun soat 14:05 da uchrashamiz. Jami 15 kg olma oldim.” matnini avval “Tabiiy”, keyin “Oldingi ovoz” bilan tinglang. Talaffuz oynasida soat, sana, o‘lchov va qisqartmalarni tekshiring. Ovoz TTS uchun to‘rtta uslub pauza, tezlik va ohangni boshqaradi. Jumlalar balandligi nutq bor qismlarga qarab tekislanadi. Uchta qisqa matnni Ovoz STT bilan qayta tanishda oldingi ovozda 2/27, tabiiy uslubda 0/27 so‘z xatosi chiqdi. Bu natija tinglovchining tabiiylik bahosini bermaydi. [Ovoz sinovi](https://github.com/abbosov1/SadoAI/actions/runs/52065329438).

O‘zbekcha namunani Ovoz STT bilan tanib, “GigaAM bilan solishtirish” tugmasini bosing. “Samarqandga” ikkala modelda ham to‘g‘ri chiqdi. Ovoz STT 20 dB sun’iy shovqinda ham 0/5 xato qildi. Katta ekranli, brauzeri kamida 8 GB xotira va 6 mantiqiy yadro ko‘rsatgan qurilmada trafikni tejash o‘chiq bo‘lsa avval GigaAM taklif qilinadi. Boshqa qurilmalarda yengil Ovoz STT tanlanadi. Yuklash tanish boshlanganda amalga oshadi. Ikkala modelda ham Toshkent, Farg‘ona yoki Xorazm so‘zlari yaqin variantlar orasida tanlashga yordam berishi mumkin. Yozuvni tahrirlab, yangi so‘zlarni shu sahifadagi atamalarga ixtiyoriy qo‘shish mumkin. Xato hisobi asl transkripsiyani ishlatadi.

[Sinov tartibi](WEB.md) bo‘yicha oltitadan yozuv, bir xil audio va imlo qoidalari bilan o‘lchandi. Jadvaldagi sonlar so‘z xatolari sonini bildiradi. Pastroq qiymat yaxshiroq.

| Brauzer modeli | Toshkent podkasti, 213 so‘z | Shu podkast, Toshkent sozlamasi | FLEURS, 110 so‘z |
| --- | ---: | ---: | ---: |
| Ovoz STT 220M | 48 | 48 | 15 |
| GigaAM 600M | 47 | 47 | 13 |
| Whisper Small, avvalgi model | 175 | — | 48 |

[Avvalgi model bilan juft sinov](https://github.com/abbosov1/SadoAI/actions/runs/52064314156) ham ayni manbalar va tanlash tartibidan foydalandi. GigaAM bilan FLEURS dagi so‘z xatosi 43,64% dan 11,82% ga, Toshkent podkastida esa avtomatik matnga nisbatan 82,16% dan 22,07% ga tushdi.

[Toshkent podkasti](https://huggingface.co/datasets/islomov/podcasts_tashkent_dialect_youtube_uzbek_speech_dataset) uchun matn avtomatik tayyorlangan. [FLEURS](https://huggingface.co/datasets/google/fleurs) o‘zbekcha sinov bo‘limidan olindi. [Ilk tekshiruvda](https://github.com/abbosov1/SadoAI/actions/runs/52065939298) Toshkent sozlamasi Ovoz STT xatosini 48 dan 49 ga oshirdi. Hududiy so‘zlarga berilgan vazn pasaytirildi, foydalanuvchi kiritgan atamalar kuchliroq ta’sir qiladi. [Takroriy sinov](https://github.com/abbosov1/SadoAI/actions/runs/52066316925). Kichik tanlama sozlashda ham ishlatilgan. Natijalar barcha shevalarga tatbiq qilinmaydi. Farg‘ona va Xorazm bo‘yicha yetarli tekshirilgan audio yo‘q.

Ubuntu’da `bash start-local.sh` buyrug‘ini bajaring. Nilufar yoki Jasur bilan 32 qadamni, nutqda mahalliy Whisper Turbo bilan “Xorazm”ni sinang. Mahalliy rejimda faqat Xorazm uchun alohida sheva modeli bor. Toshkent va Farg‘ona uchun umumiy Turbo yoki brauzerdagi ikki model ishlaydi. [CPU’da haqiqiy modellar tekshirildi](https://github.com/abbosov1/SadoAI/actions/runs/52065870676). OmniVoice 24 kHz WAV yaratdi. Umumiy Turbo namuna manzilini xato yozdi. [Mahalliy interfeys sinovi](https://github.com/abbosov1/SadoAI/actions/runs/52065870671) sun’iy GPU xotira xatosidan so‘ng CPU’da qayta ishlashni ham qamraydi. Haqiqiy CUDA qurilmasida tezlik o‘lchanmagan. OmniVoice og‘irliklari faqat notijoriy foydalanish uchun.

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

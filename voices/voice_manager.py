"""
Voice Bank Manager for Text2Speech.
Manages multi-speaker voice profiles (female and male) across Uzbek, Russian, and English.
Allows registration, listing, filtering, and easy selection of voice prompts.
"""

import json
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass, asdict

from config import VOICES_DIR


@dataclass
class VoiceProfile:
    id: str
    name: str
    gender: str                 # "female" or "male"
    native_lang: str            # "uz", "ru", "en"
    description: str
    audio_path: str             # Relative or absolute path to reference WAV
    ref_text: str               # Exact transcription of reference audio
    tags: List[str]

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "VoiceProfile":
        return cls(**data)


class VoiceManager:
    def __init__(self, registry_file: Optional[Path] = None):
        self.registry_file = registry_file or (VOICES_DIR / "registry.json")
        self.voices: Dict[str, VoiceProfile] = {}
        self.load_registry()

    def load_registry(self):
        """Loads voice registry from JSON file or initializes defaults if not present."""
        if self.registry_file.exists():
            try:
                with open(self.registry_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.voices = {k: VoiceProfile.from_dict(v) for k, v in data.items()}
                return
            except Exception as e:
                print(f"[VoiceManager] Warning reading registry: {e}. Reinitializing defaults.")

        self._init_default_voices()
        self.save_registry()

    def _init_default_voices(self):
        """Initializes default pre-configured voices (6 female, 6 male)."""
        defaults = [
            # FEMALE VOICES (Uzbek, Russian, English)
            VoiceProfile(
                id="nilufar_uz",
                name="Nilufar (O'zbek ayol - Mayin va ravon)",
                gender="female",
                native_lang="uz",
                description="Muloyim, samimiy va juda ravon talaffuz qiluvchi ayol ovozi. Ertaklar va audiokitoblar uchun ideal.",
                audio_path=str(VOICES_DIR / "female" / "nilufar.wav"),
                ref_text="Har bir inson o'z hayotida yaxshilik va go'zallik sari intilishi kerak.",
                tags=["uzbek", "female", "soft", "narration", "audiobook"]
            ),
            VoiceProfile(
                id="sevara_uz",
                name="Sevara (O'zbek ayol - Yorqin va professional)",
                gender="female",
                native_lang="uz",
                description="Aniq intonatsiyali, jozibali va professional yangiliklar hamda biznes uslubidagi ovoz.",
                audio_path=str(VOICES_DIR / "female" / "sevara.wav"),
                ref_text="Bugungi kunda sun'iy intellekt va axborot texnologiyalari jadal sur'atlar bilan rivojlanmoqda.",
                tags=["uzbek", "female", "professional", "clear", "business"]
            ),
            VoiceProfile(
                id="madina_uz",
                name="Madina (O'zbek ayol - Do'stona va dinamik)",
                gender="female",
                native_lang="uz",
                description="Ijobiy, quvnoq va zamonaviy podkast hamda suhbat uslubidagi ayol ovozi.",
                audio_path=str(VOICES_DIR / "female" / "madina.wav"),
                ref_text="Assalomu alaykum, aziz do'stlar, barchangizga xayrli va barakali kun tilayman.",
                tags=["uzbek", "female", "friendly", "podcast", "conversational"]
            ),
            VoiceProfile(
                id="tatiana_ru",
                name="Tatiana (Rus ayol - Adabiy va chuqur)",
                gender="female",
                native_lang="ru",
                description="Классический профессиональный дикторский женский голос для озвучивания литературы и статей.",
                audio_path=str(VOICES_DIR / "female" / "tatiana.wav"),
                ref_text="Искусство и технологии объединяются для создания новых возможностей.",
                tags=["russian", "female", "narrative", "expressive"]
            ),
            VoiceProfile(
                id="elena_ru",
                name="Elena (Rus ayol - Mayin va samimiy)",
                gender="female",
                native_lang="ru",
                description="Теплый, спокойный и доверительный женский тембр.",
                audio_path=str(VOICES_DIR / "female" / "elena.wav"),
                ref_text="Каждый новый день приносит нам интересные открытия и вдохновение.",
                tags=["russian", "female", "warm", "assistant"]
            ),
            VoiceProfile(
                id="emma_en",
                name="Emma (Ingliz ayol - Xalqaro va toza)",
                gender="female",
                native_lang="en",
                description="Clear, articulate, native modern English female voice for global presentations.",
                audio_path=str(VOICES_DIR / "female" / "emma.wav"),
                ref_text="Artificial intelligence is transforming how we communicate and understand each other across languages.",
                tags=["english", "female", "clear", "global", "modern"]
            ),

            # MALE VOICES (Uzbek, Russian, English)
            VoiceProfile(
                id="jasur_uz",
                name="Jasur (O'zbek erkak - Chuqur bas va ishonchli)",
                gender="male",
                native_lang="uz",
                description="Vazmin, nufuzli, radio va rasmiy diktorlar uslubidagi bariton/bas ovoz.",
                audio_path=str(VOICES_DIR / "male" / "jasur.wav"),
                ref_text="Vatanimiz kelajagi yoshlarning bilim va intilishiga bog'liqdir.",
                tags=["uzbek", "male", "deep", "baritone", "formal", "news"]
            ),
            VoiceProfile(
                id="anvar_uz",
                name="Anvar (O'zbek erkak - Do'stona va iliq)",
                gender="male",
                native_lang="uz",
                description="Suhbatdosh, samimiy va erkin podkast uslubidagi o'g'il bola ovozi.",
                audio_path=str(VOICES_DIR / "male" / "anvar.wav"),
                ref_text="Keling, bugungi mavzumizni diqqat bilan tahlil qilib chiqamiz.",
                tags=["uzbek", "male", "warm", "conversational", "friendly"]
            ),
            VoiceProfile(
                id="temur_uz",
                name="Temur (O'zbek erkak - G'ayratli va yosh)",
                gender="male",
                native_lang="uz",
                description="Energiyaga to'la, tez va zamonaviy video-roliklar hamda ijtimoiy tarmoqlar uchun ovoz.",
                audio_path=str(VOICES_DIR / "male" / "temur.wav"),
                ref_text="Eng so'nggi yangiliklar va foydali ma'lumotlar bilan sizni tanishtirib boramiz.",
                tags=["uzbek", "male", "energetic", "young", "youtube"]
            ),
            VoiceProfile(
                id="dmitry_ru",
                name="Dmitry (Rus erkak - Chuqur va ta'sirchan)",
                gender="male",
                native_lang="ru",
                description="Глубокий, авторитетный мужской баритон для новостей, документальных фильмов и презентаций.",
                audio_path=str(VOICES_DIR / "male" / "dmitry.wav"),
                ref_text="Современные технологии искусственного интеллекта открывают грандиозные перспективы.",
                tags=["russian", "male", "deep", "authoritative", "documentary"]
            ),
            VoiceProfile(
                id="alexei_ru",
                name="Alexei (Rus erkak - Jonli va zamonaviy)",
                gender="male",
                native_lang="ru",
                description="Естественный, непринужденный разговорный голос для подкастов и диалогов.",
                audio_path=str(VOICES_DIR / "male" / "alexei.wav"),
                ref_text="Все детали проекта были успешно согласованы на сегодняшней встрече.",
                tags=["russian", "male", "conversational", "podcast"]
            ),
            VoiceProfile(
                id="david_en",
                name="David (Ingliz erkak - Xalqaro va jiddiy)",
                gender="male",
                native_lang="en",
                description="Deep, polished British/American executive narrator voice.",
                audio_path=str(VOICES_DIR / "male" / "david.wav"),
                ref_text="Welcome to the next generation of neural speech synthesis systems.",
                tags=["english", "male", "deep", "corporate", "executive"]
            )
        ]
        self.voices = {v.id: v for v in defaults}

    def save_registry(self):
        """Saves current voice profiles to JSON registry file."""
        self.registry_file.parent.mkdir(parents=True, exist_ok=True)
        with open(self.registry_file, "w", encoding="utf-8") as f:
            data = {k: v.to_dict() for k, v in self.voices.items()}
            json.dump(data, f, ensure_ascii=False, indent=2)

    def register_voice(self, profile: VoiceProfile):
        """Adds or updates a voice profile."""
        self.voices[profile.id] = profile
        self.save_registry()

    def delete_voice(self, voice_id: str, remove_file: bool = False) -> bool:
        """Removes a voice profile from registry and optionally deletes its audio file."""
        profile = self.voices.pop(voice_id, None)
        if profile is None:
            return False
        if remove_file:
            audio_p = Path(profile.audio_path)
            if audio_p.exists():
                audio_p.unlink(missing_ok=True)
        self.save_registry()
        return True

    def get_voice(self, voice_id: str) -> Optional[VoiceProfile]:
        return self.voices.get(voice_id)

    def list_voices(self, gender: Optional[str] = None, lang: Optional[str] = None) -> List[VoiceProfile]:
        res = list(self.voices.values())
        if gender:
            res = [v for v in res if v.gender == gender.lower()]
        if lang:
            res = [v for v in res if v.native_lang == lang.lower()]
        return res

    def get_female_voices(self) -> List[VoiceProfile]:
        return self.list_voices(gender="female")

    def get_male_voices(self) -> List[VoiceProfile]:
        return self.list_voices(gender="male")

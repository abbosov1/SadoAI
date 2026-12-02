"""
Voice Bank Manager for Text2Speech.
Manages multi-speaker voice profiles (female and male) across Uzbek, Russian, and English.
Allows registration, listing, filtering, and easy selection of voice prompts.
"""

import json
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass, asdict

from config import BASE_DIR, VOICES_DIR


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
                    voices = {}
                    for k, v in data.items():
                        prof = VoiceProfile.from_dict(v)
                        p = Path(prof.audio_path)
                        if not p.is_absolute():
                            prof.audio_path = str((BASE_DIR / p).resolve())
                        voices[k] = prof
                    self.voices = voices
                return
            except Exception as e:
                print(f"[VoiceManager] Warning reading registry: {e}. Reinitializing defaults.")

        self._init_default_voices()
        self.save_registry()

    def _init_default_voices(self):
        """Initializes curated default voices (1 female + 1 male per language: UZ, RU, EN)."""
        defaults = [
            VoiceProfile(
                id="nilufar_uz",
                name="Nilufar (O'zbek ayol - Adabiy audiokitob)",
                gender="female",
                native_lang="uz",
                description="Yumshoq, sokin va adabiy audiokitob diktori ovozi.",
                audio_path=str(VOICES_DIR / "female" / "nilufar.wav"),
                ref_text="Assalomu alaykum, aziz kitobxonlar. Bugun biz siz bilan inson qalbi va tafakkuri haqida suhbatlashamiz.",
                tags=["uzbek", "female", "soft", "audiobook", "literary"]
            ),
            VoiceProfile(
                id="jasur_uz",
                name="Jasur (O'zbek erkak - Adabiy diktor)",
                gender="male",
                native_lang="uz",
                description="Vazmin, yumshoq va ma'rifiy suhbat/diktor erkak ovozi.",
                audio_path=str(VOICES_DIR / "male" / "jasur.wav"),
                ref_text="yevrokomissiya vakillari ixtiyoriy yondashuv ish bermayotganini ta'kidlamoqda",
                tags=["uzbek", "male", "soft", "dictor", "literary"]
            ),
            VoiceProfile(
                id="tatiana_ru",
                name="Tatiana (Rus ayol - Adabiy diktor)",
                gender="female",
                native_lang="ru",
                description="Чистый, выразительный студийный женский голос для литературы и новостей.",
                audio_path=str(VOICES_DIR / "female" / "tatiana.wav"),
                ref_text="Некоторые пациенты могли заразиться в больнице, думает доктор Молл, и по крайней мере двое были работниками здравоохранения в больнице.",
                tags=["russian", "female", "studio", "narrative"]
            ),
            VoiceProfile(
                id="dmitry_ru",
                name="Dmitry (Rus erkak - Studiya baritoni)",
                gender="male",
                native_lang="ru",
                description="Четкий, выразительный студийный мужской баритон с ровной дикцией.",
                audio_path=str(VOICES_DIR / "male" / "dmitry.wav"),
                ref_text="Если вы посетите Арктику или Антарктику зимой, вы узнаете, что такое полярная ночь, когда солнце не поднимается над горизонтом.",
                tags=["russian", "male", "studio", "baritone"]
            ),
            VoiceProfile(
                id="emma_en",
                name="Emma (Ingliz ayol - Audiokitob diktori)",
                gender="female",
                native_lang="en",
                description="Warm, articulate LibriTTS-R studio audiobook female narrator.",
                audio_path=str(VOICES_DIR / "female" / "emma.wav"),
                ref_text="Already my slow steps had carried me Into the ancient wood so far, that I Could not perceive where I had entered it.",
                tags=["english", "female", "audiobook", "studio"]
            ),
            VoiceProfile(
                id="david_en",
                name="David (Ingliz erkak - Audiokitob diktori)",
                gender="male",
                native_lang="en",
                description="Rich, expressive LibriTTS-R studio audiobook male narrator.",
                audio_path=str(VOICES_DIR / "male" / "david.wav"),
                ref_text="\"There were a few matters I noticed in Hobart Town that did not quite please me-the frequent use of profane language for instance-but on the whole I was delighted with the scheme.",
                tags=["english", "male", "audiobook", "studio"]
            ),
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

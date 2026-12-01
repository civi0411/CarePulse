"""Composition root nội bộ cho capabilities/speech (không chứa logic phác đồ điều trị hay RAG riêng)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional

from capabilities.speech.adapters.extract.composite import RulesThenLlmExtractor
from capabilities.speech.adapters.extract.rules import RuleExtractor
from capabilities.speech.adapters.normalize.lexicon import DEFAULT_LEXICON, load_lexicon
from capabilities.speech.adapters.normalize.normalizer import RuleNormalizer
from capabilities.speech.application.cell_mapper import SpokenExtractor
from capabilities.speech.application.dictation_service import DictationService
from capabilities.speech.application.grounding_validator import DEFAULT_LOW_CONFIDENCE
from capabilities.speech.domain.draft import Transcript
from core.domain.ports import ISpeechIntakePort

PROVIDERS = ("openai", "local")
EXTRACTOR_MODES = ("llm", "rules+llm", "rules")


class ConfigError(ValueError):
    pass


def _flag(v: str | None, default: bool) -> bool:
    return default if v is None or v == "" else v.strip().lower() in ("1", "true", "yes", "on")


def _temperature(v: str | None) -> float | None:
    return None if v is not None and v.strip() == "" else float(v or "0")


@dataclass(frozen=True)
class Settings:
    provider: str = "local"
    extractor_mode: str = "rules"
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_asr_model: str = "whisper-1"
    openai_llm_model: str = "gpt-4.1"
    asr_model: str = ""
    asr_device: str = "cpu"
    asr_compute_type: str = "int8"
    asr_beam_size: int = 5
    asr_vad_filter: bool = True
    models_dir: str = "models"
    llm_base_url: str = ""
    llm_api_key: str = "local"
    llm_model: str = ""
    llm_allowed_hosts: tuple[str, ...] = ()
    free_asr_before_llm: bool = False
    llm_timeout_s: float = 60.0
    llm_temperature: float | None = 0.0
    llm_single_batch: bool | None = None
    lexicon_path: Path = DEFAULT_LEXICON
    low_confidence: float = DEFAULT_LOW_CONFIDENCE
    synthetic_only: bool = True

    @classmethod
    def from_env(cls) -> Settings:
        e = os.environ.get
        provider = e("V2T_PROVIDER", "local").strip().lower()
        single = e("LLM_SINGLE_BATCH")
        return cls(
            provider=provider,
            extractor_mode=e("EXTRACTOR_MODE", "rules").strip().lower(),
            openai_api_key=e("OPENAI_API_KEY", "").strip(),
            openai_base_url=e("OPENAI_BASE_URL", "https://api.openai.com/v1").strip(),
            openai_asr_model=e("OPENAI_ASR_MODEL", "whisper-1").strip(),
            openai_llm_model=e("OPENAI_LLM_MODEL", "gpt-4.1").strip(),
            asr_model=e("ASR_MODEL", "").strip(),
            asr_device=e("ASR_DEVICE", "cpu").strip(),
            asr_compute_type=e("ASR_COMPUTE_TYPE", "int8").strip(),
            asr_beam_size=int(e("ASR_BEAM_SIZE", "5")),
            asr_vad_filter=_flag(e("ASR_VAD_FILTER"), True),
            models_dir=e("V2T_MODELS_DIR", "models").strip(),
            llm_base_url=e("LLM_BASE_URL", "").strip(),
            llm_api_key=e("LLM_API_KEY", "local").strip(),
            llm_model=e("LLM_MODEL", "").strip(),
            llm_allowed_hosts=tuple(h.strip() for h in e("LLM_ALLOWED_HOSTS", "").split(",") if h.strip()),
            free_asr_before_llm=_flag(e("FREE_ASR_BEFORE_LLM"), False),
            llm_timeout_s=float(e("LLM_TIMEOUT_S", "60")),
            llm_temperature=_temperature(e("LLM_TEMPERATURE")),
            llm_single_batch=None if single is None or not single.strip() else _flag(single, True),
            lexicon_path=Path(e("ASR_LEXICON_PATH", "") or DEFAULT_LEXICON),
            low_confidence=float(e("ASR_LOW_CONFIDENCE", str(DEFAULT_LOW_CONFIDENCE))),
            synthetic_only=_flag(e("V2T_SYNTHETIC_ONLY"), True),
        )


def build_service(settings: Settings) -> DictationService:
    if settings.provider not in PROVIDERS:
        raise ConfigError(f"Unsupported V2T_PROVIDER={settings.provider!r}")
    if settings.extractor_mode not in EXTRACTOR_MODES:
        raise ConfigError(f"Unsupported EXTRACTOR_MODE={settings.extractor_mode!r}")

    lexicon = load_lexicon(settings.lexicon_path)
    normalizer = RuleNormalizer(lexicon=lexicon)
    stt = None
    chat = None

    if settings.provider == "openai" and settings.openai_api_key:
        from capabilities.speech.adapters.asr.openai_stt import OpenAiStt
        from capabilities.speech.adapters.extract.llm import OpenAICompatibleChat

        stt = OpenAiStt(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
            model=settings.openai_asr_model,
        )
        chat = OpenAICompatibleChat(
            base_url=settings.openai_base_url,
            api_key=settings.openai_api_key,
            model=settings.openai_llm_model,
            timeout_s=settings.llm_timeout_s,
            temperature=settings.llm_temperature,
            allow_cloud=settings.synthetic_only,
        )
    elif settings.provider == "local":
        if settings.asr_model:
            from capabilities.speech.adapters.asr.faster_whisper import FasterWhisperStt

            stt = FasterWhisperStt(
                model_size_or_path=settings.asr_model,
                device=settings.asr_device,
                compute_type=settings.asr_compute_type,
                beam_size=settings.asr_beam_size,
                vad_filter=settings.asr_vad_filter,
                download_root=settings.models_dir,
            )
        if settings.llm_base_url and settings.llm_model:
            from capabilities.speech.adapters.extract.llm import OpenAICompatibleChat

            chat = OpenAICompatibleChat(
                base_url=settings.llm_base_url,
                api_key=settings.llm_api_key,
                model=settings.llm_model,
                timeout_s=settings.llm_timeout_s,
                temperature=settings.llm_temperature,
                extra_allowed_hosts=settings.llm_allowed_hosts,
                allow_cloud=False,
            )

    rules = RuleExtractor()
    if settings.extractor_mode == "rules" or chat is None:
        extractor = rules
        spoken_extractor = None
    elif settings.extractor_mode == "llm":
        from capabilities.speech.adapters.extract.llm import LlmExtractor

        extractor = LlmExtractor(chat=chat)
        spoken_extractor = SpokenExtractor(chat=chat)
    else:
        from capabilities.speech.adapters.extract.llm import LlmExtractor

        extractor = RulesThenLlmExtractor(rules=rules, llm=LlmExtractor(chat=chat))
        spoken_extractor = SpokenExtractor(chat=chat)

    return DictationService(
        normalizer=normalizer,
        extractor=extractor,
        stt=stt,
        low_confidence=settings.low_confidence,
        spoken_extractor=spoken_extractor,
    )


def service_from_env() -> DictationService:
    return build_service(Settings.from_env())


class CarePulseSpeechAdapter(ISpeechIntakePort):
    """Adapter thực thi ISpeechIntakePort nối capabilities/speech vào CarePulse."""

    def __init__(self, service: Optional[DictationService] = None) -> None:
        self._service = service or service_from_env()

    def transcribe_audio(self, audio_path: Any, dictation_id: Optional[str] = None) -> Dict[str, Any]:
        return self._service.transcribe(Path(audio_path), dictation_id).model_dump()

    def build_intake_draft(self, transcript: Dict[str, Any], encounter_id: str) -> Dict[str, Any]:
        t = Transcript.model_validate(transcript)
        return self._service.run_transcript(t, encounter_id).model_dump()

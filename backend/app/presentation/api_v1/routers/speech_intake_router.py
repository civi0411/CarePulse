"""Router tiếp nhận giọng nói hợp nhất (Pha 1+2): thay thế hoàn toàn server cổng 8090 tách rời.

Mọi thao tác ghi/trích xuất đều bắt buộc HMAC token (`current_principal`), giới hạn file âm thanh <= 25 MB
có dọn tệp tạm trong `finally`, và ghi sự kiện kiểm toán không chứa PHI vào EventStore.
"""
from __future__ import annotations

import json
import os
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from backend.app.presentation.api_v1.auth import current_principal
from capabilities.speech.application.cell_mapper import (
    OutpatientExport,
    ReviewedVisit,
    extract_cells,
    grounded_spoken,
    reviewed_record,
    summary,
)
from capabilities.speech.container import Settings, build_service
from capabilities.speech.domain.catalog import field_specs, load_catalog
from capabilities.speech.domain.draft import FormDraft, Transcript
from capabilities.speech.domain.outpatient_catalog import catalog as outpatient_form_layout
from capabilities.speech.domain.result import DictationResult, FieldDecision
from core.agents.outpatient_planner import build_outpatient_suggestions
from core.domain.events import Actor, DomainEvent
from core.domain.ports import Principal, resolve_port

router = APIRouter(prefix="/api/v1/speech", tags=["8. Tiếp nhận Giọng nói (Speech Intake)"])

MAX_AUDIO_BYTES = 25 * 1024 * 1024  # 25 MB


@lru_cache(maxsize=1)
def _speech_runtime():
    settings = Settings.from_env()
    return settings, build_service(settings)


def _guard_case(case_id: str, settings: Settings) -> None:
    if settings.synthetic_only and not str(case_id).startswith("MOCK_"):
        raise HTTPException(
            status_code=403,
            detail="Chỉ dữ liệu mô phỏng (MOCK_*) trong chế độ synthetic_only.",
        )


class TranscriptDictationBody(BaseModel):
    case_id: str
    transcript: Transcript


class OutpatientDraftBody(BaseModel):
    draft: FormDraft
    transcript: Transcript


class SpeechExportBody(BaseModel):
    draft: FormDraft
    review: dict[str, Any]
    elapsed_s: float = 0.0


@router.get("/health")
def speech_health() -> dict[str, Any]:
    settings, service = _speech_runtime()
    catalog = load_catalog()
    return {
        "status": "ok",
        "asr": service.asr_ready,
        "extractor": getattr(service.extractor, "name", "rules"),
        "catalog": {"version": catalog.get("version", "1.0"), "fields": len(field_specs())},
        "synthetic_only": settings.synthetic_only,
        "cloud": settings.provider == "openai",
        "credentials": bool(settings.openai_api_key) if settings.provider == "openai" else True,
    }


@router.get("/catalog")
def speech_catalog() -> list[dict[str, Any]]:
    return [s.model_dump() for s in field_specs().values()]


_SAMPLES_PATH = Path(__file__).resolve().parents[5] / "data" / "patients" / "seeds" / "speech_intake_samples.json"


@lru_cache(maxsize=1)
def _load_speech_samples() -> list[dict[str, Any]]:
    if not _SAMPLES_PATH.exists():
        return []
    raw = json.loads(_SAMPLES_PATH.read_text(encoding="utf-8"))
    return raw if isinstance(raw, list) else []


@router.get("/samples")
def speech_samples() -> list[dict[str, Any]]:
    return _load_speech_samples()


@router.get("/outpatient/catalog")
def speech_outpatient_catalog() -> dict[str, Any]:
    return outpatient_form_layout()


@router.post("/transcriptions", response_model=Transcript)
async def transcribe_audio(
    audio: UploadFile = File(...),
    case_id: str = Form(...),
    dictation_id: str | None = Form(None),
    who: Principal = Depends(current_principal),
) -> Transcript:
    _ = who
    settings, service = _speech_runtime()
    _guard_case(case_id, settings)
    raw = await audio.read(MAX_AUDIO_BYTES + 1)
    if len(raw) > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=413, detail="Tệp âm thanh vượt quá giới hạn 25 MB.")
    suffix = Path(audio.filename or "audio.webm").suffix or ".webm"
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(raw)
            tmp_path = Path(tmp.name)
        return service.transcribe(tmp_path, dictation_id)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    finally:
        if tmp_path is not None and tmp_path.exists():
            os.unlink(tmp_path)


@router.post("/dictations/transcript", response_model=DictationResult)
def dictate_transcript(
    body: TranscriptDictationBody,
    who: Principal = Depends(current_principal),
) -> DictationResult:
    _ = who
    settings, service = _speech_runtime()
    _guard_case(body.case_id, settings)
    return service.run_transcript(body.transcript, body.case_id)


@router.post("/outpatient/drafts")
def outpatient_draft(
    body: OutpatientDraftBody,
    who: Principal = Depends(current_principal),
) -> dict[str, Any]:
    _ = who
    _, service = _speech_runtime()
    cells = extract_cells(body.transcript)
    spoken = service.spoken_extractor.extract(body.transcript) if service.spoken_extractor else []
    if spoken:
        cells.update(grounded_spoken(body.transcript, spoken))
    return {
        "candidates": {k: v.model_dump() for k, v in cells.items()},
        "summary": summary(body.draft, body.transcript, spoken),
    }


@router.post("/outpatient/suggestions")
def outpatient_suggestions(
    body: ReviewedVisit,
    who: Principal = Depends(current_principal),
) -> dict[str, Any]:
    """Sinh gợi ý an toàn từ chính lõi CarePulse (không dùng TreatmentRag tách rời)."""
    _ = who
    record = reviewed_record(body)
    return build_outpatient_suggestions(record, body.draft.case_id)


def _review_stats(decisions: list[FieldDecision], total_fields: int) -> dict[str, int]:
    accepted = sum(1 for d in decisions if d.action == "accept")
    edited = sum(1 for d in decisions if d.action == "edit")
    rejected = sum(1 for d in decisions if d.action == "reject")
    undecided = max(0, total_fields - len(decisions))
    return {"accepted": accepted, "edited": edited, "rejected": rejected, "undecided": undecided}


def _append_speech_event(event_type: str, case_id: str, who: Principal, payload: dict[str, Any]) -> None:
    event_store = resolve_port("event_store")
    event_store.append(
        DomainEvent(
            event_type=event_type,
            aggregate_id=f"encounter-{case_id}",
            aggregate_type="Encounter",
            actor=Actor(user_id=who.user_id, role=who.role),
            payload=payload,
        )
    )


@router.post("/exports")
def export_speech_form(
    body: SpeechExportBody,
    who: Principal = Depends(current_principal),
) -> dict[str, Any]:
    decisions = [FieldDecision.model_validate(d) for d in (body.review.get("decisions") or [])]
    _append_speech_event(
        "SPEECH_INTAKE_EXPORTED",
        body.draft.case_id,
        who,
        {"dictation_id": body.draft.dictation_id, "decision_count": len(decisions)},
    )
    return {
        "form": {
            "case_id": body.draft.case_id,
            "dictation_id": body.draft.dictation_id,
            "verified_by": who.user_id,
            "fields": {f.name: f.model_dump() for f in body.draft.fields},
            "decisions": [d.model_dump() for d in decisions],
            "elapsed_s": body.elapsed_s,
        },
        "stats": _review_stats(decisions, len(body.draft.fields)),
    }


@router.post("/outpatient/exports")
def export_outpatient_form(
    body: OutpatientExport,
    who: Principal = Depends(current_principal),
) -> dict[str, Any]:
    _append_speech_event(
        "SPEECH_OUTPATIENT_EXPORTED",
        body.draft.case_id,
        who,
        {"decision_count": len(body.review.decisions)},
    )
    return {
        "form": {
            "case_id": body.draft.case_id,
            "dictation_id": body.draft.dictation_id,
            "verified_by": who.user_id,
            "fields": {f.name: f.model_dump() for f in body.draft.fields},
            "decisions": [d.model_dump() for d in body.review.decisions],
            "outpatient": reviewed_record(body),
            "plan": body.plan.model_dump() if body.plan else None,
        },
        "stats": _review_stats(body.review.decisions, len(body.draft.fields)),
    }

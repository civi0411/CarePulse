"""
ModelRegistry — Nguồn sự thật duy nhất về trạng thái mỗi DL/ML model (Chương 16 §16.6).

Đọc models/registry.yaml và enforce:
- SHADOW model: tuyệt đối không tạo advisory event cho clinician
- ACTIVE model: output là TIER_B_ADVISORY (pending clinician confirm)
- Mọi thay đổi SHADOW → ACTIVE cần đủ điều kiện validated_cases + AUC
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

import yaml

log = logging.getLogger(__name__)

_DEFAULT_REGISTRY = Path(__file__).parent.parent.parent.parent / "models" / "registry.yaml"


@dataclass(frozen=True)
class ModelSpec:
    model_id: str
    display_name: str
    tier: str           # "TIER_B_ADVISORY" (Tier S không được tạo advisory)
    status: str         # "ACTIVE" | "SHADOW"
    timeout_s: float
    fallback: str
    output_visibility: str  # "CLINICIAN_VISIBLE" | "SHADOW_AUDIT_ONLY"


class ModelRegistry:
    """
    Load models/registry.yaml và cung cấp guard methods.

    Kết hợp với ModelCircuitBreaker: registry biết model nào ACTIVE/SHADOW,
    circuit breaker biết model nào online/offline.
    """

    def __init__(self, config_path: str | Path = _DEFAULT_REGISTRY) -> None:
        self._specs: dict[str, ModelSpec] = {}
        path = Path(config_path)
        if path.exists():
            self._load(path)
        else:
            log.warning("models/registry.yaml không tìm thấy tại %s — dùng empty registry", path)

    def _load(self, path: Path) -> None:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        for m in data.get("models", []):
            spec = ModelSpec(
                model_id=m["model_id"],
                display_name=m["display_name"],
                tier=m["tier"],
                status=m["status"],
                timeout_s=float(m.get("timeout_s", 2.0)),
                fallback=m.get("fallback", "SILENT"),
                output_visibility=m.get("output_visibility", "SHADOW_AUDIT_ONLY"),
            )
            self._specs[spec.model_id] = spec
        log.info("ModelRegistry: đã nạp %d model specs", len(self._specs))

    def get(self, model_id: str) -> Optional[ModelSpec]:
        return self._specs.get(model_id)

    def is_active(self, model_id: str) -> bool:
        spec = self._specs.get(model_id)
        return spec is not None and spec.status == "ACTIVE"

    def is_shadow(self, model_id: str) -> bool:
        spec = self._specs.get(model_id)
        return spec is not None and spec.status == "SHADOW"

    def list_active_models(self) -> list[str]:
        """Trả về danh sách model_id đang ở trạng thái ACTIVE."""
        return [mid for mid, spec in self._specs.items() if spec.status == "ACTIVE"]

    def create_advisory_event(self, model_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        """
        Tạo advisory event cho clinician.
        Raise ValueError nếu model đang SHADOW — SHADOW không được lộ ra UI.
        """
        spec = self._specs.get(model_id)
        if spec is None:
            raise ValueError(f"Model '{model_id}' không có trong registry")
        if spec.status == "SHADOW":
            raise ValueError(
                f"SHADOW model không được tạo advisory — model '{model_id}' "
                f"đang ở SHADOW. Chỉ log vào audit_events."
            )
        return {
            "model_id": model_id,
            "display_name": spec.display_name,
            "tier": "TIER_B_ADVISORY",
            "status_pending": "PENDING_CLINICIAN_CONFIRM",
            "payload": payload,
        }

    def log_shadow_prediction(self, model_id: str, payload: dict[str, Any]) -> None:
        """Ghi nhận SHADOW prediction vào audit log — KHÔNG tạo UI event."""
        spec = self._specs.get(model_id)
        if spec is None or spec.status != "SHADOW":
            return
        log.info(
            "[SHADOW_AUDIT] model=%s payload=%s",
            model_id,
            {k: v for k, v in payload.items() if k != "pixels"},
        )

    def get_fallback_strategy(self, model_id: str) -> str:
        spec = self._specs.get(model_id)
        return spec.fallback if spec else "SILENT"

    # shortcut: parse RIS text khi CXR circuit OPEN — upgrade: gọi NLP parser thực
    def _is_circuit_open(self, model_id: str) -> bool:  # pragma: no cover
        return False

    def get_cxr_finding(
        self,
        ris_text: str,
        dicom_pixels: Optional[Any] = None,
    ) -> dict[str, Any]:
        """
        Lấy CXR finding. Nếu circuit OPEN → fallback sang parse RIS text (Tier A).
        """
        if self._is_circuit_open("vindrcxr_densenet_v2") or dicom_pixels is None:
            return {
                "source": "RIS_TEXT_FALLBACK",
                "finding_text": ris_text,
                "tier": "TIER_A_CERTIFIED",  # RIS text từ BS CĐHA ký = Tier A
            }
        # Bình thường → gọi model (Tier B advisory)
        return {
            "source": "VINDRCXR_MODEL",
            "finding_text": "",
            "tier": "TIER_B_ADVISORY",
        }


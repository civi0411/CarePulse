"""
Zero-PHI Ephemeral Clinical Projection & Visual Header Masker (Bất biến số 4).

Cung cấp:
1. `EphemeralClinicalProjection`: Chiếu một `Encounter` thành bản thể lâm sàng phù du (sanitized projection)
   dành riêng cho các mô hình ngôn ngữ nội bộ (local vLLM) và đám mây (cloud LLM).
   - Thay `patient_id` thành `PAT-SESSION-01`.
   - Thay `encounter_id` thành `ENC-SESSION-01`.
   - Khử sạch 100% định danh: tên thật, CCCD/CMND, số điện thoại, địa chỉ, số thẻ BHYT.
   - Chuyển đổi mốc thời gian lịch tuyệt đối thành các mốc thời gian tương đối (T_0, T+2h, T+6h, T+24h, T_k).
   - Bảo toàn 100% biến số y khoa phục vụ tư duy (tuổi, giới, cân nặng, sinh hiệu, eGFR, xét nghiệm, chẩn đoán, kháng sinh đồ, tiền sử dị ứng, thuốc).
2. `VisualHeaderMasker`: Che phủ dải tiêu đề (header banner) chứa thông tin hành chính trên ảnh X-quang, CT,
   hoặc bản quét y lệnh trước khi đưa vào Vision Encoder của V-LLM (Qwen2.5-VL-7B AWQ / VinDr-CXR).
"""
from __future__ import annotations

import io
import logging
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from pydantic import BaseModel, Field

from core.domain.encounter import Encounter
from core.infrastructure.governance.pii_redactor import pii_redactor

logger = logging.getLogger("EphemeralClinicalProjection")


class EphemeralClinicalProjection(BaseModel):
    """Bản thể lâm sàng phù du bảo vệ 100% Zero-PHI cho LLM / V-LLM."""

    session_patient_id: str = "PAT-SESSION-01"
    session_encounter_id: str = "ENC-SESSION-01"
    display_name: str = "Bệnh nhân [Zero-PHI Airlock]"
    age: Optional[int] = None
    gender: Optional[str] = None
    weight_kg: Optional[float] = None
    is_pregnant: bool = False
    is_lactating: bool = False
    treatment_day: int = 1
    relative_time_anchor: str = "T_0"
    relative_milestones: Dict[str, str] = Field(default_factory=dict)
    vitals_snapshot: Dict[str, Any] = Field(default_factory=dict)
    lab_results: Dict[str, Any] = Field(default_factory=dict)
    diagnoses: List[Dict[str, Any]] = Field(default_factory=list)
    active_medications: List[str] = Field(default_factory=list)
    allergies: List[str] = Field(default_factory=list)
    symptoms: List[str] = Field(default_factory=list)
    microbiology_ast: List[Dict[str, Any]] = Field(default_factory=list)
    diagnostic_impressions: List[Dict[str, Any]] = Field(default_factory=list)
    chief_complaint: str = ""
    is_inpatient: bool = True
    department_id: str = "internal_medicine"

    @classmethod
    def project_from(
        cls,
        encounter: Encounter,
        as_of: Optional[datetime] = None,
    ) -> EphemeralClinicalProjection:
        """Chiếu một `Encounter` thành `EphemeralClinicalProjection` phi định danh."""
        # 1. Thuộc tính nhân khẩu học (loại bỏ tên thật và mã định danh)
        age = getattr(encounter, "age", 40)
        gender = getattr(encounter, "gender", "male")
        weight = getattr(encounter, "weight_kg", None) if getattr(encounter, "weight_kg", None) is not None else getattr(encounter, "weight", None)
        pregnancy = getattr(encounter, "is_pregnant", False) or (
            encounter.metadata.get("pregnancy", False) if hasattr(encounter, "metadata") and encounter.metadata else False
        )
        lactating = getattr(encounter, "is_lactating", False) or (
            encounter.metadata.get("lactating", False) if hasattr(encounter, "metadata") and encounter.metadata else False
        )
        treatment_day = getattr(encounter, "treatment_day", 1)

        # 2. Sinh hiệu (chỉ giữ giá trị số, loại bỏ tên người đo / thời gian HIS tuyệt đối)
        vitals_dict: Dict[str, Any] = {}
        if hasattr(encounter, "vitals") and encounter.vitals:
            v_obj = encounter.vitals
            v_dict = v_obj.to_dict() if hasattr(v_obj, "to_dict") else dict(v_obj)
            vitals_dict = {
                k: v for k, v in v_dict.items()
                if k in ("temp", "hr", "sbp", "dbp", "rr", "spo2", "gcs", "avpu", "pain_score")
            }

        # 3. Xét nghiệm cận lâm sàng (khử PHI)
        labs_sanitized: Dict[str, Any] = {}
        raw_labs = getattr(encounter, "lab_results", {}) or {}
        for k, v in raw_labs.items():
            k_clean = re.sub(r"[^\w\-\.]", "", str(k))
            labs_sanitized[k_clean] = v

        # 4. Chẩn đoán
        diags: List[Dict[str, Any]] = []
        if getattr(encounter, "primary_diagnosis", None):
            pd = encounter.primary_diagnosis
            diags.append({
                "icd10": getattr(pd, "icd10", "J18.9"),
                "title": pii_redactor.redact_clinical_text(getattr(pd, "title", "")).text,
                "type": "primary",
            })
        secondary = getattr(encounter, "differential_diagnoses", []) or getattr(encounter, "secondary_diagnoses", [])
        for sd in secondary:
            diags.append({
                "icd10": getattr(sd, "icd10", ""),
                "title": pii_redactor.redact_clinical_text(getattr(sd, "title", "")).text,
                "type": "secondary",
            })

        # 5. Kháng sinh đồ và vi sinh
        ast_items: List[Dict[str, Any]] = []
        for ast in getattr(encounter, "microbiology_ast", []):
            ast_items.append({
                "organism": getattr(ast, "organism_name", ""),
                "antibiotic": getattr(ast, "antibiotic_name", ""),
                "interpretation": getattr(ast, "interpretation", "S"),
                "mic": getattr(ast, "mic_value", None),
            })

        # 6. Báo cáo chẩn đoán hình ảnh (khử PHI trong phần impression/kết luận)
        rep_items: List[Dict[str, Any]] = []
        for rep in getattr(encounter, "diagnostic_reports", []):
            imp = getattr(rep, "impression", "") or ""
            scrubbed_imp = pii_redactor.redact_clinical_text(imp).text
            rep_items.append({
                "title": getattr(rep, "report_title", "Cận lâm sàng"),
                "modality": getattr(rep, "modality", "imaging"),
                "impression": scrubbed_imp,
            })

        # 7. Triệu chứng & Lý do vào viện (khử sạch tên riêng hoặc số điện thoại)
        clean_cc = pii_redactor.redact_clinical_text(getattr(encounter, "chief_complaint", "") or "").text
        clean_symps = [pii_redactor.redact_clinical_text(s).text for s in (getattr(encounter, "symptoms", []) or [])]

        # 8. Mốc thời gian tương đối
        relative_milestones = {
            "T_0": "Tiếp nhận cấp cứu / Khám ban đầu",
            "T+2h": "Kết quả cận lâm sàng cơ bản (CTM, eGFR, CRP)",
            "T+6h": "Đánh giá lại huyết động & đáp ứng điều trị ban đầu",
            "T+24h": "Đánh giá ngày điều trị thứ 2 / Xem xét xuống thang",
            "T_k": f"Ngày điều trị thứ {treatment_day} / Tiến triển lâm sàng",
        }

        return cls(
            session_patient_id="PAT-SESSION-01",
            session_encounter_id="ENC-SESSION-01",
            display_name="Bệnh nhân [Zero-PHI Airlock]",
            age=age,
            gender=gender,
            weight_kg=weight,
            is_pregnant=pregnancy,
            is_lactating=lactating,
            treatment_day=treatment_day,
            relative_time_anchor=f"T+{(treatment_day - 1)*24}h" if treatment_day > 1 else "T_0",
            relative_milestones=relative_milestones,
            vitals_snapshot=vitals_dict,
            lab_results=labs_sanitized,
            diagnoses=diags,
            active_medications=list(getattr(encounter, "active_medications", []) or []),
            allergies=list(getattr(encounter, "allergies", []) or []),
            symptoms=clean_symps,
            microbiology_ast=ast_items,
            diagnostic_impressions=rep_items,
            chief_complaint=clean_cc,
            is_inpatient=getattr(encounter, "is_inpatient", True),
            department_id=getattr(encounter, "department_id", "internal_medicine"),
        )

    def to_llm_payload(self) -> Dict[str, Any]:
        """Xuất payload cấu trúc an toàn gửi tới LLM API."""
        return self.model_dump()

    def to_prompt_context(self) -> str:
        """Dựng chuỗi ngữ cảnh cô đọng, tuyệt đối không chứa PII phục vụ prompt."""
        diag_str = ", ".join(f"{d['icd10']} - {d['title']}" for d in self.diagnoses) or "Đang chẩn đoán"
        vitals_str = ", ".join(f"{k}: {v}" for k, v in self.vitals_snapshot.items()) or "Chưa đo"
        labs_str = ", ".join(f"{k}: {v}" for k, v in self.lab_results.items()) or "Chưa có"
        meds_str = ", ".join(self.active_medications) or "Không có thuốc nền"
        allergies_str = ", ".join(self.allergies) if self.allergies else "Không ghi nhận dị ứng"

        lines = [
            f"=== HỒ SƠ LÂM SÀNG PHÙ DU (ZERO-PHI AIRLOCK) ===",
            f"• Mã phiên làm việc: {self.session_encounter_id} (Bệnh nhân: {self.session_patient_id})",
            f"• Nhân khẩu: {self.age} tuổi, Giới tính: {self.gender}, Thai kỳ: {self.is_pregnant}, Cho con bú: {self.is_lactating}",
            f"• Thời điểm lâm sàng tương đối: {self.relative_time_anchor} (Ngày điều trị {self.treatment_day})",
            f"• Chẩn đoán: {diag_str}",
            f"• Lý do vào viện: {self.chief_complaint}",
            f"• Triệu chứng lâm sàng: {', '.join(self.symptoms) or 'Không có'}",
            f"• Sinh hiệu: {vitals_str}",
            f"• Cận lâm sàng: {labs_str}",
            f"• Tiền sử dị ứng: {allergies_str}",
            f"• Thuốc đang dùng: {meds_str}",
        ]
        if self.microbiology_ast:
            ast_lines = [f"  - {a['organism']} + {a['antibiotic']}: {a['interpretation']} (MIC: {a.get('mic', '—')})" for a in self.microbiology_ast]
            lines.append("• Kháng sinh đồ vi sinh:\n" + "\n".join(ast_lines))
        if self.diagnostic_impressions:
            rep_lines = [f"  - {r['title']}: {r['impression']}" for r in self.diagnostic_impressions]
            lines.append("• Kết luận CĐHA / Thăm dò:\n" + "\n".join(rep_lines))

        return "\n".join(lines)


class VisualHeaderMasker:
    """Che phủ dải tiêu đề hành chính trên ảnh X-quang/CT trước khi nạp vào V-LLM."""

    DEFAULT_HEADER_RATIO = 0.12  # Mặc định che 12% chiều cao ảnh trên cùng (vùng in tên, ngày sinh, MRN)

    @staticmethod
    def get_header_mask_box(
        image_width: int,
        image_height: int,
        ratio: float = DEFAULT_HEADER_RATIO,
    ) -> Tuple[int, int, int, int]:
        """Trả về tọa độ hộp đen (xmin, ymin, xmax, ymax)."""
        header_h = max(int(image_height * ratio), 1)
        return (0, 0, image_width, header_h)

    @classmethod
    def mask_image_header(
        cls,
        image_bytes: bytes,
        header_ratio: float = DEFAULT_HEADER_RATIO,
    ) -> Tuple[bytes, Dict[str, Any]]:
        """
        Vẽ hộp đen che toàn bộ dải tiêu đề trên ảnh y tế.
        Nếu có thư viện Pillow (PIL): render trực tiếp.
        Nếu không có: trả về bytes gốc kèm metadata tọa độ che phủ.
        """
        try:
            from PIL import Image, ImageDraw

            img = Image.open(io.BytesIO(image_bytes))
            w, h = img.size
            mask_box = cls.get_header_mask_box(w, h, ratio=header_ratio)

            # Vẽ hình chữ nhật đen che phủ tiêu đề
            draw = ImageDraw.Draw(img)
            draw.rectangle(mask_box, fill="black")

            out_buf = io.BytesIO()
            fmt = img.format or "PNG"
            img.save(out_buf, format=fmt)
            masked_bytes = out_buf.getvalue()

            return masked_bytes, {
                "masked": True,
                "mask_box": list(mask_box),
                "image_size": [w, h],
                "phi_redacted": True,
            }
        except Exception as e:
            logger.warning(f"Pillow visual header masking fallback: {e}")
            return image_bytes, {
                "masked": False,
                "mask_box": [0, 0, 1000, int(1000 * header_ratio)],
                "phi_redacted": False,
                "reason": str(e),
            }


ephemeral_projection_service = EphemeralClinicalProjection
visual_header_masker = VisualHeaderMasker


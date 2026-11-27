"""6 Plugin Cận lâm sàng Đa phương thức (Multimodal Paraclinical Plugins) + Dispatcher.

Tổng hợp LIS, Chẩn đoán hình ảnh (PACS), Thăm dò chức năng/Nội soi, Vi sinh/PCR,
Giải phẫu bệnh và Dòng dữ liệu tại giường thành duy nhất một ParaclinicalContextPacket.
"""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from core.agents.turn.interpreters.base import PanelInterpretation
from core.domain.paraclinical import (
    LOINCCanonicalResolver,
    ParaclinicalContextPacket,
    ParaclinicalInputBundle,
)

logger = logging.getLogger(__name__)

_IMAGING_FINDINGS_PATH = (
    Path(__file__).resolve().parents[4] / "knowledge" / "shared_standards" / "imaging_findings.yaml"
)
_IMAGING_FIND_CACHE: Optional[Dict[str, Dict[str, Any]]] = None

_QUALITY_ORDER = {"GOOD": 0, "SUBOPTIMAL": 1, "ABSTAIN": 2}
_ANTICOAG_OR_BLEED_RISKS = ("warfarin", "rivaroxaban", "apixaban", "dabigatran", "heparin", "enoxaparin", "aspirin", "clopidogrel", "nsaid", "ibuprofen", "ketorolac")
_QT_PROLONGING_MEDS = ("amiodarone", "levofloxacin", "moxifloxacin", "azithromycin", "haloperidol", "ondansetron", "ciprofloxacin")


def _load_imaging_catalog() -> Dict[str, Dict[str, Any]]:
    global _IMAGING_FIND_CACHE
    if _IMAGING_FIND_CACHE is not None:
        return _IMAGING_FIND_CACHE
    catalog: Dict[str, Dict[str, Any]] = {}
    if _IMAGING_FINDINGS_PATH.exists():
        try:
            data = yaml.safe_load(_IMAGING_FINDINGS_PATH.read_text(encoding="utf-8")) or {}
            for item in data.get("findings") or []:
                code = str(item.get("code") or "").strip().upper()
                if code:
                    catalog[code] = item
        except Exception as exc:
            logger.warning("Không thể tải imaging_findings.yaml: %s", exc)
    _IMAGING_FIND_CACHE = catalog
    return catalog


def _extract_report_findings(reports: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Chuẩn hóa danh sách báo cáo có thể chứa JSON findings (`FIND_*`), `data_json`, hoặc `impression`."""
    catalog = _load_imaging_catalog()
    extracted: List[Dict[str, Any]] = []
    for rep in reports:
        if not isinstance(rep, dict):
            continue
        dj = rep.get("data_json") if isinstance(rep.get("data_json"), dict) else {}
        raw_codes: List[str] = []
        for field in ("finding_code", "code"):
            if rep.get(field):
                raw_codes.append(str(rep[field]))
            if dj.get(field):
                raw_codes.append(str(dj[field]))
        for field in ("findings", "coded_findings"):
            vals = rep.get(field) or dj.get(field) or []
            if isinstance(vals, list):
                for v in vals:
                    if isinstance(v, dict) and v.get("code"):
                        raw_codes.append(str(v["code"]))
                    elif isinstance(v, str):
                        raw_codes.append(v)

        seen_codes = set()
        for raw in raw_codes:
            code = raw.strip().upper()
            if not code or code in seen_codes:
                continue
            seen_codes.add(code)
            meta = catalog.get(code, {})
            extracted.append({
                "code": code,
                "modality": str(rep.get("modality") or meta.get("modality") or "unknown").lower(),
                "organ_system": meta.get("organ_system") or rep.get("organ_system") or "GENERAL",
                "severity": str(meta.get("severity") or rep.get("severity") or "moderate").lower(),
                "label_vi": meta.get("label_vi") or rep.get("title") or code,
                "triggers": list(meta.get("triggers") or []),
                "raw": {**dj, **rep},
            })

        # Nếu báo cáo chỉ có chỉ số định lượng (VD lvef, qtc_ms, fev1_fvc) mà không gắn code FIND_*
        if not raw_codes and (dj or rep.get("impression")):
            extracted.append({
                "code": str(rep.get("type") or rep.get("modality") or "UNSTRUCTURED_REPORT").upper(),
                "modality": str(rep.get("modality") or "unknown").lower(),
                "organ_system": rep.get("organ_system") or "GENERAL",
                "severity": str(rep.get("severity") or "moderate").lower(),
                "label_vi": str(rep.get("impression") or rep.get("title") or "Báo cáo cận lâm sàng"),
                "triggers": [],
                "raw": {**dj, **rep},
            })
    return extracted


class IParaclinicalPlugin(ABC):
    """Hợp đồng Plugin Cận lâm sàng Đa phương thức xuất ParaclinicalContextPacket."""

    @property
    @abstractmethod
    def plugin_id(self) -> str: ...

    @property
    @abstractmethod
    def modality(self) -> str: ...

    @abstractmethod
    def can_handle(self, bundle: ParaclinicalInputBundle) -> bool: ...

    @abstractmethod
    def evaluate(self, bundle: ParaclinicalInputBundle) -> ParaclinicalContextPacket: ...


class LISCorePlugin(IParaclinicalPlugin):
    """Plugin 1: Xét nghiệm LIS & Kiểm tra tính khả thi sinh học (Sanity Bounds + 10 Panels)."""

    @property
    def plugin_id(self) -> str:
        return "PLUGIN_LIS_CORE"

    @property
    def modality(self) -> str:
        return "lis_lab"

    def can_handle(self, bundle: ParaclinicalInputBundle) -> bool:
        return bool(bundle.labs)

    def evaluate(self, bundle: ParaclinicalInputBundle) -> ParaclinicalContextPacket:
        from core.agents.turn.interpreters.panels import default_panel_registry

        coded: List[Dict[str, Any]] = []
        hints: Dict[str, List[str]] = {}
        followups: List[str] = []
        quality: str = "GOOD"

        k_val = LOINCCanonicalResolver.get_value(bundle.labs, "k")
        cr_val = LOINCCanonicalResolver.get_value(bundle.labs, "creatinine")
        if k_val is not None and (k_val < 0.5 or k_val > 15.0):
            quality = "SUBOPTIMAL"
            hints.setdefault("sample_integrity", []).append(
                f"Kali={k_val} mmol/L bất hợp lý sinh học (nghi vỡ hồng cầu/lỗi lấy mẫu)"
            )
            followups.append("Lấy lại mẫu điện giải đồ tĩnh mạch không garo kéo dài")
        if cr_val is not None and (cr_val < 5.0 or cr_val > 3000.0):
            quality = "SUBOPTIMAL"
            hints.setdefault("sample_integrity", []).append(
                f"Creatinine={cr_val} µmol/L ngoài dải đo tin cậy"
            )

        panels: List[PanelInterpretation] = default_panel_registry.evaluate_applicable(
            bundle.labs,
            patient_context={
                "active_medications": bundle.active_medications,
                "age": bundle.age,
                "is_pregnant": bundle.is_pregnant,
                "vitals": bundle.vitals,
            },
        )
        for p in panels:
            for syn in p.detected_syndromes:
                coded.append({
                    "source": self.plugin_id,
                    "modality": self.modality,
                    "panel_id": p.panel_id,
                    "code": syn,
                    "severity": "high" if any(k in syn for k in ("CRITICAL", "PANIC", "SEPSIS", "DKA", "STEMI", "SHOCK", "SEVERE")) else "moderate",
                    "calculations": p.calculations,
                })
            if p.clinical_findings:
                hints.setdefault(p.panel_id.lower(), []).extend(p.clinical_findings)
            if p.recommended_next_checks:
                followups.extend(p.recommended_next_checks)

        return ParaclinicalContextPacket(
            coded_findings=coded,
            reasoning_hints=hints,
            quality_status=quality,  # type: ignore[arg-type]
            recommended_followup_cls=list(dict.fromkeys(followups))[:6],
        )


class ImagingPACSPlugin(IParaclinicalPlugin):
    """Plugin 2: Chẩn đoán hình ảnh PACS (X-quang, CT, Siêu âm/Echo, MRI)."""

    _IMAGING_MODALITIES = {"xray", "x-ray", "ct", "mri", "ultrasound", "echo", "echocardiography", "doppler", "pacs", "imaging"}

    @property
    def plugin_id(self) -> str:
        return "PLUGIN_IMAGING_PACS"

    @property
    def modality(self) -> str:
        return "imaging_pacs"

    def can_handle(self, bundle: ParaclinicalInputBundle) -> bool:
        if any(str(r.get("modality", "")).lower() in self._IMAGING_MODALITIES or not r.get("modality") for r in bundle.imaging_reports if isinstance(r, dict)):
            return bool(bundle.imaging_reports)
        return False

    def evaluate(self, bundle: ParaclinicalInputBundle) -> ParaclinicalContextPacket:
        reports = [
            r for r in bundle.imaging_reports
            if isinstance(r, dict) and str(r.get("modality", "imaging")).lower() in (self._IMAGING_MODALITIES | {"imaging", "unknown"})
        ]
        extracted = _extract_report_findings(reports)
        coded: List[Dict[str, Any]] = []
        discordance: List[str] = []
        hints: Dict[str, List[str]] = {}
        followups: List[str] = []
        quality = "GOOD"

        icd_upper = (bundle.icd10 or "").upper()
        for f in extracted:
            code = f["code"]
            raw = f["raw"]
            coded.append({
                "source": self.plugin_id,
                "modality": f["modality"],
                "organ_system": f["organ_system"],
                "code": code,
                "severity": f["severity"],
                "label_vi": f["label_vi"],
            })
            if raw.get("suboptimal") or raw.get("quality") == "SUBOPTIMAL":
                quality = "SUBOPTIMAL"

            lvef = raw.get("lvef")
            if lvef is not None:
                try:
                    lvef_f = float(lvef)
                    if lvef_f <= 40.0:
                        coded.append({"source": self.plugin_id, "modality": "echo", "organ_system": "CARDIOVASCULAR", "code": "FIND_ECHO_HFrEF", "severity": "high", "value": lvef_f})
                        hints.setdefault("cardiovascular", []).append(f"LVEF giảm nặng ({lvef_f}% <= 40%): thận trọng truyền dịch nhanh")
                except (TypeError, ValueError):
                    pass

            if code in ("FIND_PNEUMOPERITONEUM", "FIND_AORTIC_DISSECTION", "FIND_CARDIAC_TAMPONADE", "FIND_ICH_OR_MIDLINE_SHIFT"):
                hints.setdefault("emergency_pacs", []).append(f"CẢNH BÁO TỐI KHẨN CĐHA: {f['label_vi']} ({code})")
                if code == "FIND_PNEUMOPERITONEUM" and not any(k in icd_upper for k in ("K25", "K26", "K27", "K35", "K63", "K65")):
                    discordance.append(f"DISCORDANCE: CĐHA phát hiện hơi tự do ổ bụng ({code}) nhưng ICD-10 chính ({icd_upper or 'trống'}) chưa ghi nhận thủng tạng rỗng")
                if code == "FIND_AORTIC_DISSECTION" and "I71" not in icd_upper:
                    discordance.append(f"DISCORDANCE: Phát hiện phình tách động mạch chủ ({code}) chưa phản ánh trong chẩn đoán chính ({icd_upper or 'trống'})")
                if code == "FIND_CARDIAC_TAMPONADE":
                    followups.append("Hội chẩn Tim mạch cấp cứu chọc dẫn lưu màng ngoài tim dưới siêu âm")
            elif code == "FIND_DVT_PROXIMAL":
                followups.append("Đánh giá chỉ định kháng đông điều trị và tầm soát thuyên tắc phổi (CTPA)")
            elif code == "FIND_VEGETATION_ENDOCARDITIS":
                followups.append("Cấy máu 3 bộ trước kháng sinh & hội chẩn Viêm nội tâm mạc nhiễm khuẩn")

        return ParaclinicalContextPacket(
            coded_findings=coded,
            discordance_with_tier_a=discordance,
            reasoning_hints=hints,
            quality_status=quality,  # type: ignore[arg-type]
            recommended_followup_cls=list(dict.fromkeys(followups))[:6],
        )


class FunctionalEndoscopyPlugin(IParaclinicalPlugin):
    """Plugin 3: Thăm dò chức năng & Nội soi (ECG, Nội soi tiêu hóa Forrest, Hô hấp ký, EEG)."""

    _FUNC_MODALITIES = {"ecg", "endoscopy", "functional", "spirometry", "eeg", "holter"}

    @property
    def plugin_id(self) -> str:
        return "PLUGIN_FUNCTIONAL_ENDOSCOPY"

    @property
    def modality(self) -> str:
        return "functional_endoscopy"

    def can_handle(self, bundle: ParaclinicalInputBundle) -> bool:
        if bundle.functional_endoscopy_reports:
            return True
        return any(str(r.get("modality", "")).lower() in self._FUNC_MODALITIES for r in bundle.imaging_reports if isinstance(r, dict))

    def evaluate(self, bundle: ParaclinicalInputBundle) -> ParaclinicalContextPacket:
        reports = list(bundle.functional_endoscopy_reports or []) + [
            r for r in bundle.imaging_reports
            if isinstance(r, dict) and str(r.get("modality", "")).lower() in self._FUNC_MODALITIES
        ]
        extracted = _extract_report_findings(reports)
        meds_lower = " ".join(bundle.active_medications).lower()
        icd_upper = (bundle.icd10 or "").upper()

        coded: List[Dict[str, Any]] = []
        discordance: List[str] = []
        hints: Dict[str, List[str]] = {}
        followups: List[str] = []

        for f in extracted:
            code = f["code"]
            raw = f["raw"]
            coded.append({
                "source": self.plugin_id,
                "modality": f["modality"],
                "organ_system": f["organ_system"],
                "code": code,
                "severity": f["severity"],
                "label_vi": f["label_vi"],
            })

            qtc = raw.get("qtc_ms")
            if qtc is not None:
                try:
                    qtc_val = float(qtc)
                    if qtc_val >= 500.0:
                        coded.append({"source": self.plugin_id, "modality": "ecg", "organ_system": "CARDIOVASCULAR", "code": "FIND_ECG_QT_PROLONGATION", "severity": "critical", "value": qtc_val})
                        if any(m in meds_lower for m in _QT_PROLONGING_MEDS):
                            discordance.append(f"DISCORDANCE: QTc={qtc_val}ms (>=500ms) trong khi đang kê thuốc kéo dài QT")
                except (TypeError, ValueError):
                    pass

            fev1_fvc = raw.get("fev1_fvc")
            if fev1_fvc is not None:
                try:
                    ratio = float(fev1_fvc)
                    if ratio < 0.70:
                        coded.append({"source": self.plugin_id, "modality": "spirometry", "organ_system": "RESPIRATORY", "code": "FIND_SPIROMETRY_OBSTRUCTION", "severity": "moderate", "value": ratio})
                        hints.setdefault("respiratory", []).append(f"FEV1/FVC={ratio:.2f} (<0.70): xác nhận tắc nghẽn đường thở GOLD")
                except (TypeError, ValueError):
                    pass

            if code in ("FIND_ENDO_FORREST_IA_IB", "FIND_ENDO_FORREST_IIA_IIB", "FIND_ENDO_ESOPHAGEAL_VARICES_BLEED"):
                hints.setdefault("gi_bleeding", []).append(f"Xuất huyết tiêu hóa nguy cơ cao: {f['label_vi']}")
                followups.append("Cầm máu qua nội soi + PPI truyền tĩnh mạch + theo dõi Hct mỗi 6 giờ")
                if any(m in meds_lower for m in _ANTICOAG_OR_BLEED_RISKS):
                    discordance.append(f"DISCORDANCE: Nội soi phát hiện {code} trong khi phác đồ vẫn có thuốc kháng đông/kháng kết tập/NSAID")
            elif code == "FIND_ECG_ST_ELEVATION_STEMI":
                hints.setdefault("cardiovascular", []).append("STEMI cấp trên ECG: kích hoạt quy trình can thiệp mạch vành thì đầu (Door-to-Balloon < 90 phút)")
                if not any(k in icd_upper for k in ("I21", "I20", "I22")):
                    discordance.append(f"DISCORDANCE: ECG có STEMI nhưng ICD-10 ({icd_upper or 'trống'}) chưa phản ánh hội chứng vành cấp")
            elif code == "FIND_EEG_STATUS_EPILEPTICUS":
                followups.append("Cắt cơn động kinh bằng Benzodiazepine TM ngay + đánh giá bảo vệ đường thở ICU")

        return ParaclinicalContextPacket(
            coded_findings=coded,
            discordance_with_tier_a=discordance,
            reasoning_hints=hints,
            quality_status="GOOD",
            recommended_followup_cls=list(dict.fromkeys(followups))[:6],
        )


class MicrobiologyMolecularPlugin(IParaclinicalPlugin):
    """Plugin 4: Vi sinh, Kháng sinh đồ (AST) & Sinh học phân tử (PCR)."""

    @property
    def plugin_id(self) -> str:
        return "PLUGIN_MICROBIOLOGY_AST"

    @property
    def modality(self) -> str:
        return "microbiology_ast"

    def can_handle(self, bundle: ParaclinicalInputBundle) -> bool:
        return bool(bundle.microbiology_ast)

    def evaluate(self, bundle: ParaclinicalInputBundle) -> ParaclinicalContextPacket:
        coded: List[Dict[str, Any]] = []
        discordance: List[str] = []
        hints: Dict[str, List[str]] = {}
        followups: List[str] = []
        meds_lower = " ".join(bundle.active_medications).lower()

        for row in bundle.microbiology_ast:
            if not isinstance(row, dict):
                continue
            org = str(row.get("organism") or row.get("pathogen") or "Vi khuẩn chưa định danh")
            spec = str(row.get("specimen") or "bệnh phẩm")
            res_list = [str(x).lower() for x in (row.get("resistant") or row.get("resistant_to") or [])]
            sens_list = [str(x).lower() for x in (row.get("sensitive") or row.get("susceptible_to") or [])]
            is_mdr = bool(row.get("esbl") or row.get("mrsa") or row.get("cre") or len(res_list) >= 3)

            coded.append({
                "source": self.plugin_id,
                "modality": self.modality,
                "organ_system": "INFECTION_IMMUNE",
                "code": "FIND_MICRO_MDR_POSITIVE" if is_mdr else "FIND_MICRO_CULTURE_POSITIVE",
                "severity": "critical" if ("máu" in spec.lower() or "blood" in spec.lower() or is_mdr) else "high",
                "organism": org,
                "specimen": spec,
                "sensitive": sens_list,
                "resistant": res_list,
            })
            if any(r in meds_lower for r in res_list if r):
                discordance.append(f"DISCORDANCE AST: {org} ({spec}) kháng thuốc đang dùng ({', '.join(r for r in res_list if r in meds_lower)})")
                followups.append(f"Chuyển kháng sinh theo kháng sinh đồ còn nhạy: {', '.join(sens_list[:3]) or 'hội chẩn Dược lâm sàng'}")
            elif is_mdr:
                hints.setdefault("antimicrobial_stewardship", []).append(f"Phát hiện vi khuẩn đa kháng {org} tại {spec}: cân nhắc cách ly tiếp xúc & hội chẩn QĐ 5631")

        return ParaclinicalContextPacket(
            coded_findings=coded,
            discordance_with_tier_a=discordance,
            reasoning_hints=hints,
            quality_status="GOOD",
            recommended_followup_cls=list(dict.fromkeys(followups))[:6],
        )


class PathologyCytologyPlugin(IParaclinicalPlugin):
    """Plugin 5: Giải phẫu bệnh, Tế bào học & Hóa mô miễn dịch (IHC)."""

    @property
    def plugin_id(self) -> str:
        return "PLUGIN_PATHOLOGY_IHC"

    @property
    def modality(self) -> str:
        return "pathology"

    def can_handle(self, bundle: ParaclinicalInputBundle) -> bool:
        return bool(bundle.pathology_reports)

    def evaluate(self, bundle: ParaclinicalInputBundle) -> ParaclinicalContextPacket:
        coded: List[Dict[str, Any]] = []
        discordance: List[str] = []
        hints: Dict[str, List[str]] = {}
        followups: List[str] = []
        icd_upper = (bundle.icd10 or "").upper()

        for rep in _extract_report_findings(bundle.pathology_reports):
            raw = rep["raw"]
            text_blob = f"{rep['code']} {rep['label_vi']} {raw.get('diagnosis', '')}".lower()
            is_malig = rep["code"] == "FIND_PATH_MALIGNANCY" or any(k in text_blob for k in ("carcinoma", "ác tính", "ung thư", "lymphoma", "adenocarcinoma"))
            code = "FIND_PATH_MALIGNANCY" if is_malig else rep["code"]
            coded.append({
                "source": self.plugin_id,
                "modality": self.modality,
                "organ_system": "ONCOLOGY_PARANEOPLASTIC" if is_malig else rep["organ_system"],
                "code": code,
                "severity": "critical" if is_malig else rep["severity"],
                "label_vi": rep["label_vi"],
            })
            if is_malig:
                hints.setdefault("oncology", []).append(f"Giải phẫu bệnh ác tính ({rep['label_vi']}): cần hội chẩn đa chuyên khoa Ung bướu & xét nghiệm đột biến/IHC")
                followups.append("Đánh giá giai đoạn TNM & hội chẩn Hội đồng Ung bướu")
                if not icd_upper.startswith("C"):
                    discordance.append(f"DISCORDANCE: Giải phẫu bệnh xác nhận ác tính nhưng mã ICD-10 chính ({icd_upper or 'trống'}) chưa phản ánh nhóm C*")

        return ParaclinicalContextPacket(
            coded_findings=coded,
            discordance_with_tier_a=discordance,
            reasoning_hints=hints,
            quality_status="GOOD",
            recommended_followup_cls=list(dict.fromkeys(followups))[:6],
        )


class BedsideContinuousPlugin(IParaclinicalPlugin):
    """Plugin 6: Dòng dữ liệu tại giường (Foley ml/kg/h, SpO2/FiO2, Shock Index, CAM-ICU, GCS)."""

    @property
    def plugin_id(self) -> str:
        return "PLUGIN_BEDSIDE_CONTINUOUS"

    @property
    def modality(self) -> str:
        return "bedside_stream"

    def can_handle(self, bundle: ParaclinicalInputBundle) -> bool:
        return bool(bundle.bedside_streams or bundle.vitals)

    def evaluate(self, bundle: ParaclinicalInputBundle) -> ParaclinicalContextPacket:
        coded: List[Dict[str, Any]] = []
        hints: Dict[str, List[str]] = {}
        followups: List[str] = []

        merged = {**(bundle.vitals or {}), **(bundle.bedside_streams or {})}
        hr = LOINCCanonicalResolver.get_value(merged, "heart_rate") or merged.get("hr") or merged.get("pulse")
        sbp = LOINCCanonicalResolver.get_value(merged, "sbp") or merged.get("bp_systolic")
        spo2 = LOINCCanonicalResolver.get_value(merged, "spo2") or merged.get("spo2")
        fio2 = merged.get("fio2") or merged.get("FiO2")
        foley = merged.get("foley_ml_kg_h") or merged.get("urine_output_ml_kg_h")
        cam_pos = bool(merged.get("cam_icu_positive") or str(merged.get("cam_icu", "")).lower() in ("positive", "duong tinh", "dương tính"))
        gcs = merged.get("gcs")

        try:
            if hr is not None and sbp is not None and float(sbp) > 0:
                si = float(hr) / float(sbp)
                if si >= 1.0:
                    coded.append({"source": self.plugin_id, "modality": self.modality, "organ_system": "CARDIOVASCULAR", "code": "FIND_BEDSIDE_SHOCK_INDEX_HIGH", "severity": "critical", "value": round(si, 2)})
                    hints.setdefault("hemodynamics", []).append(f"Chỉ số sốc Shock Index = {si:.2f} (>=1.0): nguy cơ sốc bù trừ/suy tuần hoàn")
        except (TypeError, ValueError):
            pass

        try:
            if spo2 is not None and fio2 is not None:
                f_val = float(fio2) / 100.0 if float(fio2) > 1.0 else float(fio2)
                if f_val > 0:
                    sf = float(spo2) / f_val
                    if sf < 235.0:
                        coded.append({"source": self.plugin_id, "modality": self.modality, "organ_system": "RESPIRATORY", "code": "FIND_BEDSIDE_SEVERE_HYPOXEMIA", "severity": "critical", "value": round(sf, 1)})
                        followups.append("Đánh giá suy hô hấp cấp (SpO2/FiO2 < 235) — làm khí máu động mạch & hỗ trợ oxy")
        except (TypeError, ValueError):
            pass

        try:
            if foley is not None and float(foley) < 0.5:
                coded.append({"source": self.plugin_id, "modality": self.modality, "organ_system": "RENAL_ELECTROLYTE", "code": "FIND_BEDSIDE_OLIGURIA", "severity": "high", "value": float(foley)})
                hints.setdefault("renal", []).append(f"Thiểu niệu tại giường ({foley} ml/kg/h < 0.5): đánh giá AKI KDIGO & thể tích tuần hoàn")
        except (TypeError, ValueError):
            pass

        if cam_pos:
            coded.append({"source": self.plugin_id, "modality": self.modality, "organ_system": "NEURO_PSYCH", "code": "FIND_BEDSIDE_DELIRIUM_CAM_POS", "severity": "high"})
            followups.append("CAM-ICU Dương tính: rà soát 6 nguyên nhân thực thể gây sảng (thiếu oxy, hạ đường huyết, nhiễm trùng, thuốc kháng cholinergic/an thần)")

        try:
            if gcs is not None and float(gcs) <= 8:
                coded.append({"source": self.plugin_id, "modality": self.modality, "organ_system": "NEURO_PSYCH", "code": "FIND_BEDSIDE_COMA_GCS_LOW", "severity": "critical", "value": float(gcs)})
                followups.append("GCS <= 8: đánh giá đặt nội khí quản bảo vệ đường thở & CT sọ não cấp")
        except (TypeError, ValueError):
            pass

        return ParaclinicalContextPacket(
            coded_findings=coded,
            reasoning_hints=hints,
            quality_status="GOOD",
            recommended_followup_cls=list(dict.fromkeys(followups))[:6],
        )


class MultimodalParaclinicalDispatcher:
    """Bộ điều phối 6 Plugin Cận lâm sàng Đa phương thức -> 1 ParaclinicalContextPacket duy nhất."""

    def __init__(self, plugins: Optional[List[IParaclinicalPlugin]] = None) -> None:
        self._plugins: List[IParaclinicalPlugin] = plugins or [
            LISCorePlugin(),
            ImagingPACSPlugin(),
            FunctionalEndoscopyPlugin(),
            MicrobiologyMolecularPlugin(),
            PathologyCytologyPlugin(),
            BedsideContinuousPlugin(),
        ]

    @property
    def plugins(self) -> List[IParaclinicalPlugin]:
        return list(self._plugins)

    def evaluate(self, bundle: ParaclinicalInputBundle) -> ParaclinicalContextPacket:
        """Chạy tất cả plugin phù hợp và hợp nhất thành 1 ParaclinicalContextPacket."""
        coded: List[Dict[str, Any]] = []
        temporal: List[Dict[str, Any]] = []
        discordance: List[str] = []
        hints: Dict[str, List[str]] = {}
        followups: List[str] = []
        worst_quality = "GOOD"

        for plugin in self._plugins:
            if not plugin.can_handle(bundle):
                continue
            pkt = plugin.evaluate(bundle)
            coded.extend(pkt.coded_findings)
            temporal.extend(pkt.temporal_delta)
            discordance.extend(pkt.discordance_with_tier_a)
            for k, vals in pkt.reasoning_hints.items():
                hints.setdefault(k, []).extend(vals)
            followups.extend(pkt.recommended_followup_cls)
            if _QUALITY_ORDER.get(pkt.quality_status, 0) > _QUALITY_ORDER.get(worst_quality, 0):
                worst_quality = pkt.quality_status

        return ParaclinicalContextPacket(
            coded_findings=coded,
            temporal_delta=temporal,
            discordance_with_tier_a=list(dict.fromkeys(discordance)),
            reasoning_hints={k: list(dict.fromkeys(v)) for k, v in hints.items()},
            quality_status=worst_quality,  # type: ignore[arg-type]
            recommended_followup_cls=list(dict.fromkeys(followups))[:8],
        )


default_multimodal_dispatcher = MultimodalParaclinicalDispatcher()

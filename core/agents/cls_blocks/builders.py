"""5 CLS Block Builders độc lập theo phân hệ cận lâm sàng bệnh viện."""
from __future__ import annotations

from typing import Any, Dict, List, Tuple

from core.agents.cls_blocks.base import CLSBlockContext, CLSBlockRegistry, CLSBlockSummary, ICLSBlockBuilder


class LisCoreBlockBuilder(ICLSBlockBuilder):
    """Block 1: Xét nghiệm LIS (Huyết học · Sinh hóa · Đông máu · Khí máu · Nước tiểu)."""

    block_id = "lis_core"
    title_vi = "1. Xét nghiệm (LIS)"

    def build(self, ctx: CLSBlockContext) -> Tuple[CLSBlockSummary, List[Dict[str, Any]]]:
        items = list(ctx.enriched_labs)
        abn = sum(
            1
            for lb in items
            if lb.get("flag") in ("high", "low", "critical")
            or lb.get("freshness", {}).get("status") == "STALE_BY_INTERVENTION"
            or lb.get("drug_interferences")
        )
        highlights = [
            f"{p.get('panel_name_vi')}: {p['clinical_findings'][0]}"
            for p in ctx.panel_results
            if p.get("panel_id") not in ("microbiology_wisca", "imaging_functional")
            and p.get("severity") != "NORMAL"
            and p.get("clinical_findings")
        ][:3]
        return (
            CLSBlockSummary(
                block_id=self.block_id,
                title_vi=self.title_vi,
                item_count=len(items),
                abnormal_count=abn,
                has_data=len(items) > 0,
                ai_highlights=highlights,
            ),
            items,
        )


class MicrobiologyBlockBuilder(ICLSBlockBuilder):
    """Block 2: Vi sinh & Kháng sinh đồ (AST + WISCA + Bug-Drug Mismatch)."""

    block_id = "microbiology"
    title_vi = "2. Vi sinh & Kháng sinh đồ"

    def build(self, ctx: CLSBlockContext) -> Tuple[CLSBlockSummary, List[Dict[str, Any]]]:
        active_lower = " ".join(m.lower() for m in ctx.active_meds if m)
        items: List[Dict[str, Any]] = []
        abn = 0
        for ast in ctx.micro_ast:
            interp = str(ast.get("interpretation") or "S").upper()
            abx = str(ast.get("antibiotic_name") or "")
            mismatch = interp == "R" and bool(abx) and abx.lower() in active_lower
            if interp in ("R", "I") or mismatch:
                abn += 1
            ai_note = (
                f"CẢNH BÁO: Thuốc đang dùng ({abx}) bị đề kháng (R) — cần đổi phác đồ ngay"
                if mismatch
                else (
                    f"Đề kháng ({interp}) — tránh dùng {abx}"
                    if interp == "R"
                    else f"Nhạy cảm ({interp}) theo {ast.get('guideline_standard', 'CLSI M100')}"
                )
            )
            items.append({**ast, "mismatch": mismatch, "ai_judgment": ai_note})

        for rep in ctx.diag_reports:
            if rep.get("modality") == "microbiology":
                items.append({
                    "organism_name": rep.get("report_title") or "Báo cáo vi sinh",
                    "specimen": rep.get("technique") or "Vi sinh",
                    "interpretation": "S",
                    "ai_judgment": rep.get("impression") or rep.get("findings") or "",
                })
        return (
            CLSBlockSummary(
                block_id=self.block_id,
                title_vi=self.title_vi,
                item_count=len(items),
                abnormal_count=abn,
                has_data=len(items) > 0,
            ),
            items,
        )


class ImagingBlockBuilder(ICLSBlockBuilder):
    """Block 3: Chẩn đoán Hình ảnh (X-quang · Siêu âm · CT · MRI) tích hợp MedicalCVAdapter (Tier A vs Tier C)."""

    block_id = "imaging"
    title_vi = "3. Chẩn đoán Hình ảnh (CĐHA)"

    def build(self, ctx: CLSBlockContext) -> Tuple[CLSBlockSummary, List[Dict[str, Any]]]:
        from core.infrastructure.fhir.cv_adapter import MedicalCVAdapter

        raw_items = [r for r in ctx.diag_reports if r.get("modality") == "imaging"]
        items: List[Dict[str, Any]] = []
        for rep in raw_items:
            tier = str(rep.get("authority_tier") or "TIER_A")
            dj = rep.get("data_json") or {}
            fcodes = [str(fc) for fc in (dj.get("finding_codes") or [])]
            snomed_ids = [MedicalCVAdapter.SNOMED_MAPPING[fc] for fc in fcodes if fc in MedicalCVAdapter.SNOMED_MAPPING]
            items.append({
                **rep,
                "authority_tier": tier,
                "authority_label_vi": "AI Vision gợi ý (Chờ BS duyệt)" if "TIER_C" in tier else "Bác sĩ CĐHA xác nhận",
                "snomed_codes": snomed_ids,
            })

        _CRITICAL_IMAGING_FINDS = {
            "FIND_PNEUMOTHORAX_TENSION",
            "FIND_PULMONARY_EMBOLISM",
            "FIND_PULMONARY_EDEMA",
            "FIND_PLEURAL_EFFUSION_MASSIVE",
            "FIND_BRAIN_HEMORRHAGE_INTRACRANIAL",
            "FIND_SUBARACHNOID_HEMORRHAGE",
            "FIND_BRAIN_MIDLINE_SHIFT",
            "FIND_PNEUMOPERITONEUM",
            "FIND_AORTIC_DISSECTION",
            "FIND_CARDIAC_TAMPONADE",
            "FIND_DVT_PROXIMAL",
            "FIND_VEGETATION_ENDOCARDITIS",
        }
        abn = sum(
            1
            for r in items
            if (r.get("data_json") or {}).get("lvef", 100) < 40
            or (r.get("data_json") or {}).get("vegetation_mm")
            or any(fc in _CRITICAL_IMAGING_FINDS for fc in ((r.get("data_json") or {}).get("finding_codes") or []))
            or "TIER_C" in str(r.get("authority_tier") or "")
        )
        highlights = [
            f"{p.get('panel_name_vi')}: {p['clinical_findings'][0]}"
            for p in ctx.panel_results
            if p.get("panel_id") == "imaging_functional"
            and p.get("severity") != "NORMAL"
            and p.get("clinical_findings")
        ][:2]
        return (
            CLSBlockSummary(
                block_id=self.block_id,
                title_vi=self.title_vi,
                item_count=len(items),
                abnormal_count=abn,
                has_data=len(items) > 0,
                ai_highlights=highlights,
            ),
            items,
        )


class FunctionalEndoscopyBlockBuilder(ICLSBlockBuilder):
    """Block 4: Thăm dò Chức năng & Nội soi (ECG · Hô hấp ký · Nội soi tiêu hóa)."""

    block_id = "functional_endoscopy"
    title_vi = "4. Thăm dò Chức năng & Nội soi"

    def build(self, ctx: CLSBlockContext) -> Tuple[CLSBlockSummary, List[Dict[str, Any]]]:
        items = [r for r in ctx.diag_reports if r.get("modality") in ("functional", "endoscopy", "ecg", "eeg")]
        _CRITICAL_FUNC_FINDS = {
            "FIND_ECG_PROLONGED_QT",
            "FIND_ECG_ST_ELEVATION_STEMI",
            "FIND_ECG_VENTRICULAR_TACHYCARDIA",
            "FIND_ECG_AV_BLOCK_3RD_DEGREE",
            "FIND_ECG_HYPERKALEMIA_PEAKED_T",
            "FIND_ENDO_FORREST_IA_IB",
            "FIND_ENDO_FORREST_IIA_IIB",
            "FIND_ENDO_ESOPHAGEAL_VARICES_BLEED",
            "FIND_EEG_STATUS_EPILEPTICUS",
        }
        abn = sum(
            1
            for r in items
            if (r.get("data_json") or {}).get("qtc_ms", 0) >= 500
            or ((r.get("data_json") or {}).get("fev1_fvc") is not None and (r.get("data_json") or {}).get("fev1_fvc", 1.0) < 0.70)
            or any(fc in _CRITICAL_FUNC_FINDS for fc in ((r.get("data_json") or {}).get("finding_codes") or []))
        )
        return (
            CLSBlockSummary(
                block_id=self.block_id,
                title_vi=self.title_vi,
                item_count=len(items),
                abnormal_count=abn,
                has_data=len(items) > 0,
            ),
            items,
        )


class BedsidePrecheckBlockBuilder(ICLSBlockBuilder):
    """Block 5: Theo dõi Tại giường (Sonde Foley · Đường truyền · POCT)."""

    block_id = "bedside"
    title_vi = "5. Theo dõi Tại giường & Tiền điều kiện"

    def build(self, ctx: CLSBlockContext) -> Tuple[CLSBlockSummary, List[Dict[str, Any]]]:
        items: List[Dict[str, Any]] = []
        if ctx.vitals.get("urine_output_ml_hr") is not None:
            is_aki = bool(ctx.aki_alert and ctx.aki_alert.get("triggered"))
            items.append({
                "label": "Nước tiểu qua Sonde Foley",
                "value": f"{ctx.vitals['urine_output_ml_hr']} mL/giờ",
                "status": "critical" if is_aki else "normal",
                "ai_judgment": (
                    ctx.aki_alert["message"]
                    if is_aki and ctx.aki_alert
                    else "Lưu lượng nước tiểu đạt ngưỡng >= 0,5 mL/kg/giờ"
                ),
            })
        for dev in ctx.bedside_devices:
            need_rep = bool(dev.get("needs_replacement_alert"))
            items.append({
                "label": dev.get("device_type") or "Thiết bị tại giường",
                "value": f"{dev.get('site') or '—'} (ngày thứ {dev.get('days_in_situ', 0)})",
                "status": "warning" if need_rep else "normal",
                "ai_judgment": dev.get("alert_reason") or "Đang theo dõi thông thoáng tại giường",
            })
        abn = sum(1 for b in items if b["status"] != "normal")
        return (
            CLSBlockSummary(
                block_id=self.block_id,
                title_vi=self.title_vi,
                item_count=len(items),
                abnormal_count=abn,
                has_data=len(items) > 0,
            ),
            items,
        )


def build_default_cls_block_registry() -> CLSBlockRegistry:
    return (
        CLSBlockRegistry()
        .register(LisCoreBlockBuilder())
        .register(MicrobiologyBlockBuilder())
        .register(ImagingBlockBuilder())
        .register(FunctionalEndoscopyBlockBuilder())
        .register(BedsidePrecheckBlockBuilder())
    )


default_cls_block_registry = build_default_cls_block_registry()


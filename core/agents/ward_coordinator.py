"""Tier-2 Ward Application Coordinator (Use-Case Điều phối Bệnh phòng < 380 dòng)."""
from __future__ import annotations

import logging
import os
from typing import Any, Dict, List, Optional

from core.agents.cls_blocks import CLSBlockContext, default_cls_block_registry
from core.agents.council.cascade_interceptor import PrescribingCascadeInterceptor
from core.agents.council.cross_specialty_orchestrator import CrossSpecialtyOrchestrator
from core.agents.council.orphan_detector import OrphanAnomalyDetector
from core.agents.turn.interpreters import default_multimodal_dispatcher, default_panel_registry
from core.agents.ward_actions import WardClinicalActionsMixin
from core.clinical_domains.doctor.department_hub import DepartmentHubService
from core.clinical_domains.organ_intelligence import (
    CrossOrganConflictEngine,
    FunctionalOrganicRedFlagGate,
    MultimodalOrphanDetector,
    OrganSystemStateVector,
    YamlCascadeEngine,
)
from core.domain.encounter import (
    ClinicalDiagnosis,
    ClinicalOrder,
    Encounter,
    MedicationAdministration,
    StructuredDiagnosis,
)
from core.domain.paraclinical import ParaclinicalInputBundle
from core.domain.timeline import DerivedTimeline
from core.infrastructure.governance.feedback_loop import ClinicalFeedbackStore
from core.infrastructure.governance.kill_switch import kill_switch
from core.infrastructure.kg.drug_normalizer import drug_normalizer
from core.infrastructure.kg.service import ClinicalKnowledgeGraphService

logger = logging.getLogger("WardCoordinator")

_ORTHOGONAL_EVI_SUGGESTIONS: Dict[tuple[str, str], List[Dict[str, str]]] = {
    ("methylprednisolone", "6690-2"): [
        {"test_name": "Procalcitonin (PCT)", "loinc": "33959-8", "reason": "Phân biệt bạch cầu tăng do Corticoid vs nhiễm khuẩn thực sự (< 0.5 ng/mL)"},
        {"test_name": "Lactate máu", "loinc": "2524-7", "reason": "Loại trừ giảm tưới máu / nhiễm khuẩn nặng tiềm ẩn"},
    ],
    ("prednisolone", "6690-2"): [
        {"test_name": "Procalcitonin (PCT)", "loinc": "33959-8", "reason": "Phân biệt bạch cầu tăng do Corticoid vs nhiễm khuẩn thực sự (< 0.5 ng/mL)"},
    ],
    ("sulfamethoxazole-trimethoprim", "2160-0"): [
        {"test_name": "Urê máu (BUN)", "loinc": "3094-0", "reason": "Kiểm chứng tăng Creatinine giả tạo do ức chế bài tiết ống thận"},
        {"test_name": "Cystatin C", "loinc": "33863-2", "reason": "Đánh giá GFR độc lập với bài tiết Creatinine ống thận"},
    ],
}

_VN_MUST_NOT_MISS = [
    {"icd10": "A97.1", "title": "Sốt xuất huyết Dengue có dấu hiệu cảnh báo", "rule_out": "NS1/IgM Dengue âm tính, Tiểu cầu & Hct ổn định"},
    {"icd10": "I21.9", "title": "Hội chứng vành cấp (NMCT cấp)", "rule_out": "Troponin động học âm tính & ECG không biến đổi ST-T"},
    {"icd10": "A41.9", "title": "Nhiễm khuẩn huyết / Sốc nhiễm khuẩn", "rule_out": "qSOFA < 2, Lactate < 2.0 mmol/L, huyết động ổn"},
]


class WardCoordinator(WardClinicalActionsMixin):
    """Điều phối viên Tầng 2 kết nối WardService với Làn 1/Làn 2 và 12-Organ Matrix."""

    def __init__(self) -> None:
        self._kg_service: Optional[ClinicalKnowledgeGraphService] = None
        self._feedback_store: Optional[ClinicalFeedbackStore] = None
        self._enrich_cache: Dict[str, tuple[tuple, dict]] = {}

    def _get_kg(self) -> ClinicalKnowledgeGraphService:
        if self._kg_service is None:
            from core.infrastructure.kg.service import kg_service
            self._kg_service = kg_service
        return self._kg_service

    def _get_feedback_store(self) -> ClinicalFeedbackStore:
        if self._feedback_store is None:
            self._feedback_store = ClinicalFeedbackStore()
        return self._feedback_store

    @staticmethod
    def build_ward_feature_config() -> Dict[str, Any]:
        return {
            "bedside_device_ledger_enabled": os.getenv("CAREPULSE_ENABLE_BEDSIDE_DEVICE_LEDGER", "0") == "1",
            "high_alert_dual_sign_enforced": os.getenv("CAREPULSE_HIGH_ALERT_DUAL_SIGN", "0") == "1",
            "pharmacy_review_mode": os.getenv("CAREPULSE_PHARMACY_REVIEW_MODE", "exception_queue"),
            "experimental_rd_enabled": kill_switch.is_enabled("enable_experimental_rd"),
        }

    @staticmethod
    def _to_encounter_snapshot(c: dict, sheet: dict) -> Encounter:
        dx_list = c.get("diagnoses") or []
        p_dx = next((d for d in dx_list if d.get("primary")), dx_list[0] if dx_list else {"icd10": "J18.9", "dataTitle": "Viêm phổi"})
        active_orders = [
            ClinicalOrder(
                id=str(ln.get("id") or ""), order_type="medication" if ln.get("kind") == "drug" else "lab",
                item_name=str(ln.get("drug") or ln.get("text") or ""), dose=str(ln.get("dose") or ""),
                route=str(ln.get("route") or ""), frequency=str(ln.get("frequency") or ""),
                status="active" if sheet.get("status") == "official" else "draft",
            )
            for ln in sheet.get("lines", []) if not ln.get("removed")
        ]
        mar_items = [
            MedicationAdministration(
                administration_id=str(m.get("administration_id") or f"mar-{idx}"), item_name=str(m.get("item_name") or ""),
                status=str(m.get("status") or "completed"), valid_time=m.get("valid_time"), recorded_time=m.get("recorded_time"),
            )
            for idx, m in enumerate(c.get("mar_events") or [])
        ]
        return Encounter(
            encounter_id=str(c.get("encounterId") or c.get("id") or "enc-ward"),
            patient_id=str(c.get("patientId") or c.get("id") or "pt-ward"),
            patient_name=str(c.get("label") or "N.B"), age=int(c.get("age") or 65),
            gender="female" if c.get("sex") == "nữ" else "male",
            weight_kg=c.get("weightKg") or c.get("weight"), chief_complaint=str(c.get("chiefComplaint") or ""),
            vitals=dict(c.get("vitals") or {}), lab_results=dict(c.get("labs") or {}),
            previous_labs=dict(c.get("previousLabs") or {}), active_medications=list(c.get("homeMeds") or []),
            allergies=list(c.get("allergies") or []),
            comorbidities=[str(d.get("icd10") or "") for d in dx_list if not d.get("primary") and d.get("icd10")],
            primary_diagnosis=ClinicalDiagnosis(
                icd10=str(p_dx.get("icd10") or "J18.9"),
                title=str(p_dx.get("dataTitle") or p_dx.get("title") or p_dx.get("icd10") or "Viêm phổi"),
                is_primary=True,
            ),
            orders=active_orders, medication_administrations=mar_items, treatment_day=int(c.get("treatmentDay") or 1),
        )

    def _find_drug_interferences(self, loinc: str, meds: List[str]) -> List[Dict[str, Any]]:
        G = self._get_kg().graph
        out: List[Dict[str, Any]] = []
        seen: set[tuple[str, str]] = set()
        for med in meds:
            if not med:
                continue
            norm = drug_normalizer.normalize(med)
            d_key = str(norm["key"]).lower() if norm.get("is_mapped") and norm.get("key") else med.strip().lower()
            if not G.has_node(d_key):
                continue
            for _, target, ed in G.out_edges(d_key, data=True):
                if ed.get("relation") == "ALTERS_LAB" and str(target) == str(loinc) and (d_key, str(loinc)) not in seen:
                    seen.add((d_key, str(loinc)))
                    out.append({
                        "drug": d_key, "direction": ed.get("direction", "ALTERED"),
                        "is_artifact": bool(ed.get("is_artifact", False)),
                        "mechanism": ed.get("mechanism", ""), "clinical_action": ed.get("clinical_action", ""),
                        "source_id": ed.get("source_id", "src-clinical-kg"),
                    })
        return out

    def _build_structured_diagnosis(self, c: dict, base_record: dict, panels: List[Dict[str, Any]], aki_alert: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        dx_list = base_record.get("diagnoses") or []
        primary = next((d for d in dx_list if d.get("primary")), dx_list[0] if dx_list else {"icd10": "J18.9", "title": "Viêm phổi"})
        secondary = [d for d in dx_list if d is not primary]
        has_lab = any(str(lb.get("loinc")) in ("1988-5", "6690-2") for lb in (base_record.get("labs") or []))
        dx_status = "CONFIRMED" if (has_lab and primary.get("known", True)) else ("PROBABLE" if primary.get("known", True) else "SUSPECTED")
        curb = ((base_record.get("assessment") or {}).get("curb65") or {})
        if curb:
            severity = f"{curb.get('severity') or 'Theo dõi'} (CURB-65 = {curb.get('score', 0)} điểm)"
        else:
            abn_v = [v["label"] for v in (base_record.get("vitals") or []) if v.get("flag") == "abnormal"]
            severity = f"Cần theo dõi sát ({', '.join(abn_v)})" if abn_v else "Sinh hiệu ổn định hiện tại"

        complications = [f"{p.get('panel_name_vi')}: {p.get('summary_vi')}" for p in panels if p.get("severity") in ("CRITICAL", "HIGH", "MODERATE") and p.get("summary_vi")]
        if aki_alert and aki_alert.get("triggered"):
            complications.insert(0, aki_alert["message"])
        primary_icd = str(primary.get("icd10") or "")
        return StructuredDiagnosis(
            primary_condition={"icd10": primary_icd, "title": primary.get("title") or primary_icd, "status": dx_status,
                               "status_label_vi": {"CONFIRMED": "Đã xác định", "PROBABLE": "Nhiều khả năng", "SUSPECTED": "Đang theo dõi"}[dx_status]},
            severity_and_staging=severity, acute_complications=complications[:5],
            comorbidities_and_vn_epidemiology={
                "comorbidities": [f"{d.get('icd10')} {d.get('title')}" for d in secondary],
                "epidemiology_notes": ["Lưu ý bệnh truyền nhiễm nhiệt đới (Dengue/Melioidosis) khi sốt kéo dài hoặc giảm tiểu cầu"],
            },
            differential_board={
                "active_confirmed": [{"icd10": primary_icd, "title": primary.get("title") or primary_icd, "status": dx_status, "basis": base_record.get("chiefComplaint") or "Bệnh cảnh lâm sàng & cận lâm sàng hiện tại"}],
                "consider_further": [{"icd10": d.get("icd10", ""), "title": d.get("title", ""), "reason": "Bệnh nền đồng mắc ảnh hưởng chọn liều & tiên lượng"} for d in secondary],
                "must_not_miss": [m for m in _VN_MUST_NOT_MISS if m["icd10"] != primary_icd][:3],
            },
            hide_uncalibrated_probability=True,
        ).model_dump()

    def _compute_labs_and_panels(self, c: dict, base_record: dict, tl: DerivedTimeline, active_meds: List[str]):
        enriched_labs, abnormal_keys = [], []
        for lb in base_record.get("labs") or []:
            loinc = str(lb.get("loinc") or "")
            trend = tl.lab_trends.get(loinc) or tl.lab_trends.get(loinc.lower()) or {}
            enriched_labs.append({**lb, "freshness": trend.get("freshness") or {"weight": 1.0, "status": "FRESH", "invalidated_by_mar": []}, "drug_interferences": self._find_drug_interferences(loinc, active_meds)})
            if lb.get("flag") in ("high", "low", "critical"):
                abnormal_keys.append(loinc)

        diag_reports = list(c.get("diagnosticReports") or base_record.get("diagnosticReports") or [])
        micro_ast = list(c.get("microbiologyAst") or base_record.get("microbiologyAst") or [])
        panel_labs = dict(c.get("labs") or {})
        for rep in diag_reports:
            dj = rep.get("data_json") or {}
            for k in ("qtc_ms", "lvef", "fev1_fvc", "nihss"):
                if dj.get(k) is not None and k not in panel_labs:
                    panel_labs[k] = dj[k]
        if micro_ast:
            panel_labs["blood_culture_positive"] = any("máu" in str(a.get("specimen", "")).lower() for a in micro_ast)
            orgs = " ".join(str(a.get("organism_name", "")).lower() for a in micro_ast)
            for tag, key in (("esbl", "esbl_positive"), ("cre", "cre_positive"), ("mrsa", "mrsa_positive")):
                if tag in orgs:
                    panel_labs[key] = True

        panel_results = [p.model_dump() for p in default_panel_registry.evaluate_applicable(labs=panel_labs, patient_context={"active_medications": active_meds, "age": c.get("age"), "vitals": dict(c.get("vitals") or {})})]
        return enriched_labs, abnormal_keys, diag_reports, micro_ast, panel_labs, panel_results

    def _evaluate_radar_and_organs(self, c: dict, enc: Encounter, tl: DerivedTimeline, enriched_labs: list, abnormal_keys: list, diag_reports: list, active_meds: list, panel_labs: dict, coded_findings: list, rd_enabled: bool):
        radar_res = OrphanAnomalyDetector(kg=self._get_kg().graph).classify(enc, abnormal_keys, timeline=tl)
        double_fault_cards = [{**d.model_dump(), "orthogonal_evi": _ORTHOGONAL_EVI_SUGGESTIONS.get((d.drug_name, d.lab_key), [])} for d in radar_res.explained_by_drug]
        cascades = PrescribingCascadeInterceptor().detect_cascades(enc, enc.orders) if rd_enabled else []
        stale_items = [{"loinc": k, **(t.get("freshness") or {})} for k, t in tl.lab_trends.items() if (t.get("freshness") or {}).get("status") == "STALE_BY_INTERVENTION"]
        aki_alert = c.get("aki_oliguria_alert")
        mdt_decision = CrossSpecialtyOrchestrator(kg=self._get_kg().graph).evaluate(enc, orphan_anomalies=radar_res.orphan_anomalies, timeline=tl)
        dx_list = c.get("diagnoses") or []
        p_icd = str((next((d for d in dx_list if d.get("primary")), dx_list[0] if dx_list else {})).get("icd10") or "")
        sym_blob = " ".join([str(d.get("label") or "") for d in dx_list] + [str(s) for s in (c.get("symptoms") or [])])

        organ_vector = OrganSystemStateVector.evaluate(
            labs=panel_labs, vitals=dict(c.get("vitals") or {}), coded_findings=coded_findings,
            active_medications=active_meds, icd10=p_icd, symptoms_text=sym_blob, age=c.get("age"),
            is_pregnant=bool(c.get("isPregnant")), foley_ml_kg_h=c.get("foley_ml_kg_h"),
        )
        clinical_radar = {
            "orphan_anomalies": radar_res.orphan_anomalies, "unmasking_alerts": [u.model_dump() for u in radar_res.unmasking_alerts],
            "double_fault_alerts": double_fault_cards, "prescribing_cascades": [ca.model_dump() for ca in cascades],
            "conformal_gate": self._evaluate_conformal_uncertainty(c, enriched_labs, stale_items) if rd_enabled else None,
            "early_warning": self._evaluate_early_warning_tier_b(c, aki_alert) if rd_enabled else None,
            "experimental_rd": {"enabled": rd_enabled, "mode": "EXPERIMENTAL_TIER_C" if rd_enabled else "PILOT_DISABLED"},
            "stale_by_intervention": stale_items, "aki_oliguria_alert": aki_alert,
            "cross_specialty_consult": mdt_decision.model_dump(), "transfer_recommendation": DepartmentHubService().detect_transfer_triggers(enc),
            "emergent_alerts": [e.model_dump() for e in (MultimodalOrphanDetector.evaluate(active_medications=active_meds, labs=panel_labs, abnormal_lab_keys=abnormal_keys, coded_findings=coded_findings, icd10=p_icd) + YamlCascadeEngine.detect(active_medications=active_meds, symptoms_text=sym_blob))],
            "cross_organ_conflicts": [x.model_dump() for x in CrossOrganConflictEngine.evaluate(organ_vector)],
            "functional_organic_red_flags": [g.model_dump() for g in FunctionalOrganicRedFlagGate.evaluate(suspected_text=sym_blob, symptoms_text=sym_blob, labs=panel_labs, vitals=dict(c.get("vitals") or {}), performed_modalities=[str(r.get("modality") or "") for r in diag_reports])],
        }
        return clinical_radar, organ_vector, aki_alert

    def enrich_case_record(self, c: dict, base_record: dict, sheet: dict) -> dict:
        """Gắn 10 Panel, 6 Multimodal Plugins, 12-Organ Matrix, SafetyGrid & Foley KDIGO Guard."""
        rd_enabled = kill_switch.is_enabled("enable_experimental_rd")
        cid = str(c.get("id") or base_record.get("id") or "")
        sig = (
            cid, sheet.get("version"), c.get("department"),
            tuple(sorted((str(k), v) for k, v in (c.get("vitals") or {}).items())),
            tuple(sorted((str(k), v) for k, v in (c.get("labs") or {}).items())),
            tuple((d.get("icd10"), bool(d.get("primary"))) for d in (c.get("diagnoses") or [])),
            tuple(c.get("homeMeds") or []), len(c.get("marHistory") or []),
            bool(c.get("aki_oliguria_alert")), len(c.get("diagnosticReports") or []),
            len(c.get("microbiologyAst") or []), rd_enabled,
        )
        if cid in self._enrich_cache and self._enrich_cache[cid][0] == sig:
            return self._enrich_cache[cid][1]

        enc = self._to_encounter_snapshot(c, sheet)
        tl = DerivedTimeline.build(enc)
        active_meds = list(c.get("homeMeds") or []) + [str(ln.get("drug") or "") for ln in sheet.get("lines", []) if not ln.get("removed") and ln.get("kind") == "drug" and ln.get("drug")]
        enriched_labs, abnormal_keys, diag_reports, micro_ast, panel_labs, panel_results = self._compute_labs_and_panels(c, base_record, tl, active_meds)

        dx_list = c.get("diagnoses") or []
        p_icd = str((next((d for d in dx_list if d.get("primary")), dx_list[0] if dx_list else {})).get("icd10") or "")
        multimodal_pkt = default_multimodal_dispatcher.evaluate(
            ParaclinicalInputBundle(
                labs=panel_labs,
                imaging_reports=[r for r in diag_reports if str(r.get("modality", "")).lower() not in ("pathology", "biopsy")],
                functional_endoscopy_reports=[r for r in diag_reports if str(r.get("modality", "")).lower() in ("ecg", "endoscopy", "functional", "spirometry", "eeg", "holter")],
                microbiology_ast=micro_ast,
                pathology_reports=[r for r in diag_reports if str(r.get("modality", "")).lower() in ("pathology", "biopsy")],
                bedside_streams={"foley_ml_kg_h": c.get("foley_ml_kg_h"), **(c.get("bedsideStreams") or {})},
                vitals=dict(c.get("vitals") or {}), active_medications=active_meds, icd10=p_icd, age=c.get("age"), is_pregnant=bool(c.get("isPregnant")),
            )
        )
        clinical_radar, organ_vector, aki_alert = self._evaluate_radar_and_organs(c, enc, tl, enriched_labs, abnormal_keys, diag_reports, active_meds, panel_labs, multimodal_pkt.coded_findings, rd_enabled)
        cls_blocks = default_cls_block_registry.build_dto(
            CLSBlockContext(
                enriched_labs=enriched_labs, diag_reports=diag_reports, micro_ast=micro_ast,
                bedside_devices=list(c.get("bedsideDevices") or base_record.get("bedsideDevices") or []),
                vitals=dict(c.get("vitals") or {}), panel_results=panel_results, aki_alert=aki_alert, active_meds=active_meds,
            )
        )
        res = {
            **base_record, "department": c.get("department") or "Nội tổng hợp", "weightKg": c.get("weightKg"),
            "external_context": {"scope": "PERSONAL_OUTSIDE_HOSPITAL", "label_vi": "Thông tin cá nhân & Điều trị ngoại viện (khai báo)", "external_meds": list(c.get("homeMeds") or []), "comorbidities_count": max(0, len(dx_list) - 1)},
            "labs": enriched_labs, "cls_blocks": cls_blocks, "panel_interpretations": panel_results,
            "paraclinical_packet": multimodal_pkt.model_dump(), "organ_system_vector": organ_vector.model_dump(),
            "clinical_radar": clinical_radar, "structured_diagnosis": self._build_structured_diagnosis(c, base_record, panel_results, aki_alert),
            "ward_feature_config": self.build_ward_feature_config(),
        }
        self._enrich_cache[cid] = (sig, res)
        return res


ward_coordinator = WardCoordinator()
WardOverlayUseCase = WardCoordinator

"""Doctor & Cross-Domain Clinical Knowledge Chunk Builder (Dual-Vector DB v4, 4D Facets).

Sinh chunks văn xuôi tiếng Việt giàu ngữ cảnh từ toàn bộ nguồn tri thức chuẩn hóa trong `knowledge/`:
1. 68+ Gold Disease Cards (3 chunks/bệnh: DDx, CLS & Cờ đỏ, Phác đồ Thuốc + Điều dưỡng + Xuất viện)
2. 30 Syndrome Archetypes (syndrome_archetypes.yaml)
3. 76+ Curated ICD-10 Criteria (icd10_catalogue.yaml)
4. 17+ CLS Safety Triggers (cls_triggers.yaml)
5. 52+ Clinical Order Sets (clinical_order_sets.yaml)
6. 7 Specialty Packs đầy đủ (cụm bệnh liên khoa, bẫy an toàn, chuyển khoa, giải xung đột)
7. 23+ Store B Recommendations (clinical_recommendations.yaml)
8. 49 Clinical Conditions (clinical_conditions.json)
9. 4 Bộ Quy tắc Liên cơ quan & Tương kỵ (cross_organ_conflicts, functional_organic_redflags, iatrogenic_and_cascades, drug_lab_interferences, iv_compatibility)
"""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional
import yaml

from core.infrastructure.rag.sanitizer import PreEmbeddingSanitizer

logger = logging.getLogger("DoctorKnowledgeBuilder")

REPO_ROOT = Path(__file__).resolve().parents[3]
KNOWLEDGE_DIR = REPO_ROOT / "knowledge"
DISEASE_CARDS_DIR = KNOWLEDGE_DIR / "doctor" / "disease_cards"
STORE_B_PATH = KNOWLEDGE_DIR / "shared_standards" / "clinical_recommendations.yaml"
ORDER_SETS_PATH = KNOWLEDGE_DIR / "doctor" / "clinical_order_sets.yaml"
CONDITIONS_PATH = KNOWLEDGE_DIR / "doctor" / "clinical_conditions.json"
SYNDROME_ARCHETYPES_PATH = KNOWLEDGE_DIR / "doctor" / "syndrome_archetypes.yaml"
ICD10_CAT_PATH = KNOWLEDGE_DIR / "shared_standards" / "icd10_catalogue.yaml"
CLS_TRIGGERS_PATH = KNOWLEDGE_DIR / "shared_standards" / "cls_triggers.yaml"
CLUSTER_TAXONOMY_PATH = KNOWLEDGE_DIR / "shared_standards" / "syndrome_cluster_taxonomy.yaml"
SOURCES_PATH = KNOWLEDGE_DIR / "shared_standards" / "sources.yaml"
SPECIALTY_PACKS_DIR = KNOWLEDGE_DIR / "specialty_packs"
DOCTOR_GOLD_PATH = REPO_ROOT / "data" / "doctor" / "gold" / "chunks.jsonl"

FALLBACK_SOURCE_MAP: Dict[str, str] = {
    "J18.9": "SRC_BYT_4815_2020",
    "J44.1": "src-by-copd-2023",
    "J45.9": "SRC_BYT_ASTHMA_2020",
    "I21.9": "SRC_BYT_TIMMACH_2019",
    "I50.9": "SRC_BYT_HF_2020",
    "I26.9": "SRC_ESC_PE_2019",
    "A41.9": "SRC_BYT_HOISUC_2015",
    "A97.1": "SRC_BYT_DENGUE_2023",
    "E10.1": "SRC_BYT_NOITIET_2020",
    "E87.5": "SRC_BYT_CAPCUU_2015",
    "N17.9": "SRC_BYT_THAN_2015",
    "N39.0": "SRC_BYT_TIETNIEU_2015",
    "N20.1": "SRC_BYT_TIETNIEU_2015",
    "O14.9": "SRC_BYT_SAN_2019",
    "O24.4": "SRC_BYT_DTD_THAIKY_2018",
    "K21.0": "src-byt-inpatient-pathways-2026",
    "K35.8": "src-vn-byt-ngoai-khoa",
    "K85.9": "SRC_BYT_GI_2015",
    "K92.0": "SRC_BYT_GI_2015",
    "K92.2": "SRC_BYT_GI_2015",
    "I63.9": "SRC_BYT_STROKE_2020",
    "I61.9": "SRC_BYT_STROKE_2020",
    "M10.0": "SRC_BYT_MSK_2016",
    "M51.1": "SRC_BYT_MSK_2016",
    "M54.5": "SRC_BYT_MSK_2016",
}


class DoctorKnowledgeChunkBuilder:
    """OOP Builder sinh tri thức Bác sĩ & Liên cơ quan chuẩn 4D Facets + Contextual Header Prefix."""

    domain: str = "doctor"

    def __init__(self, repo_root: Path = REPO_ROOT):
        self.repo_root = repo_root
        self.knowledge_dir = repo_root / "knowledge"
        self.cluster_by_icd, self.cluster_by_syn = self._load_cluster_maps()
        self.year_by_source = self._load_source_years()

    def _load_source_years(self) -> Dict[str, int]:
        years: Dict[str, int] = {}
        path = self.knowledge_dir / "shared_standards" / "sources.yaml"
        if path.exists():
            try:
                data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
                for s in data.get("sources", []):
                    sid = str(s.get("id") or s.get("source_id") or "").strip()
                    yr = s.get("year")
                    if sid and yr:
                        years[sid] = int(yr)
            except Exception as exc:
                logger.debug("Source years load skipped: %s", exc)
        return years

    def resolve_year(self, source_id: str, default: int = 2023) -> int:
        if source_id in self.year_by_source:
            return self.year_by_source[source_id]
        m = re.search(r"(20\d{2})", source_id or "")
        if m:
            return int(m.group(1))
        return default

    def _load_cluster_maps(self) -> tuple[Dict[str, str], Dict[str, str]]:
        by_icd: Dict[str, str] = {}
        by_syn: Dict[str, str] = {}
        path = self.knowledge_dir / "shared_standards" / "syndrome_cluster_taxonomy.yaml"
        if path.exists():
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            for cl in data.get("clusters", []):
                cid = cl.get("cluster_id", "GENERAL")
                for b in cl.get("icd10_blocks", []):
                    by_icd[str(b).upper()] = cid
                for code in cl.get("icd10_codes", []):
                    by_icd[str(code).upper()] = cid
                for sid in cl.get("syndrome_ids", []):
                    by_syn[str(sid)] = cid
        return by_icd, by_syn

    def resolve_cluster(self, icd10: str = "", syndrome_id: str = "", explicit: str = "") -> str:
        if explicit:
            return explicit
        if syndrome_id and syndrome_id in self.cluster_by_syn:
            return self.cluster_by_syn[syndrome_id]
        code = (icd10 or "").strip().upper()
        if code in self.cluster_by_icd:
            return self.cluster_by_icd[code]
        parent = code.split(".")[0][:3] if code else ""
        return self.cluster_by_icd.get(parent, "GENERAL")

    @staticmethod
    def resolve_parent_block(icd10: str) -> str:
        code = (icd10 or "").strip().upper()
        if not code:
            return ""
        return code.split(".")[0][:3]

    @staticmethod
    def _fmt_value(val: Any) -> str:
        if val is None or val == "":
            return ""
        if isinstance(val, list):
            return "; ".join(DoctorKnowledgeChunkBuilder._fmt_value(v) for v in val if v)
        if isinstance(val, dict):
            return ", ".join(f"{k}: {DoctorKnowledgeChunkBuilder._fmt_value(v)}" for k, v in val.items() if v)
        return str(val)

    def _make_chunk(
        self,
        chunk_id: str,
        parent_id: str,
        doc_type: str,
        clinical_task: str,
        source_id: str,
        source_title: str,
        title: str,
        section_title: str,
        target_label: str,
        body_text: str,
        icd10: str = "",
        syndrome_cluster: str = "",
        must_not_miss: bool = False,
        effective_year: Optional[int] = None,
        extra: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        clean_body = PreEmbeddingSanitizer.sanitize_text(body_text)
        if not PreEmbeddingSanitizer.is_valid_chunk(clean_body, min_len=65):
            return None
        yr = effective_year or self.resolve_year(source_id)
        hdr = PreEmbeddingSanitizer.create_contextual_header(
            source_title=source_title,
            year=yr,
            section=section_title,
            target=target_label,
        )
        full_text = PreEmbeddingSanitizer.sanitize_text(f"{hdr}\n{clean_body}")
        code = icd10.strip().upper()
        cluster = self.resolve_cluster(icd10=code, explicit=syndrome_cluster)
        chunk: Dict[str, Any] = {
            "chunk_id": chunk_id,
            "parent_id": parent_id,
            "domain": self.domain,
            "doc_type": doc_type,
            "clinical_task": clinical_task,
            "syndrome_cluster": cluster,
            "source_id": source_id,
            "title": title,
            "section_title": section_title,
            "text": full_text,
            "condition_icd10": code,
            "icd10_codes": [code] if code else [],
            "parent_block": self.resolve_parent_block(code),
            "must_not_miss": bool(must_not_miss),
            "status": "current",
            "access": "open",
            "effective_year": yr,
        }
        if extra:
            chunk.update(extra)
        return chunk

    def build_disease_card_chunks(self) -> List[Dict[str, Any]]:
        chunks: List[Dict[str, Any]] = []
        dc_dir = self.knowledge_dir / "doctor" / "disease_cards"
        if not dc_dir.exists():
            return chunks
        for yf in sorted(dc_dir.glob("*.yaml")):
            card = yaml.safe_load(yf.read_text(encoding="utf-8")) or {}
            icd10 = str(card.get("condition_icd10") or yf.stem).strip().upper()
            name_vi = str(card.get("condition_name_vi") or icd10)
            name_en = str(card.get("condition_name_en") or name_vi)
            must_not_miss = bool(card.get("must_not_miss", False))
            cluster = self.resolve_cluster(icd10=icd10, explicit=str(card.get("syndrome_cluster") or ""))
            ev_list = card.get("evidence") or []
            src_id = str(
                card.get("guideline_source_id")
                or (ev_list[0].get("source_id") if ev_list and isinstance(ev_list[0], dict) else "")
                or FALLBACK_SOURCE_MAP.get(icd10, "src-byt-inpatient-pathways-2026")
            )
            src_title = f"Hướng dẫn Chẩn đoán & Điều trị {name_vi} (Bộ Y tế)"
            target = f"{name_vi} ({icd10})"

            # 1. DDx & Lab Patterns
            supp = card.get("supporting_findings") or {}
            syms = ", ".join(str(s) for s in supp.get("symptoms", []))
            signs = ", ".join(str(s) for s in supp.get("physical_signs", []))
            lab_pats = self._fmt_value(card.get("lab_patterns"))
            ddx_body = (
                f"Hội chứng: {cluster}. Bệnh lý: {name_vi} ({name_en}, ICD-10: {icd10}). "
                f"Triệu chứng hỗ trợ: {syms or 'theo bệnh cảnh'}. "
                f"Dấu hiệu thực thể: {signs or 'thăm khám trực tiếp'}."
                + (f" Đặc điểm cận lâm sàng gợi ý: {lab_pats}." if lab_pats else "")
            )
            c1 = self._make_chunk(
                f"chk-doc-{icd10}-ddx", f"card:{icd10}", "clinical_disease_card", "ddx",
                src_id, src_title, f"Hướng dẫn Chẩn đoán {name_vi} ({icd10})",
                "Tiêu chuẩn Chẩn đoán & DDx", target, ddx_body,
                icd10=icd10, syndrome_cluster=cluster, must_not_miss=must_not_miss,
            )
            if c1:
                chunks.append(c1)

            # 2. CLS & Red Flags
            workup_parts = []
            for _, items in (card.get("prerequisite_workup") or {}).items():
                if isinstance(items, list):
                    for it in items:
                        if isinstance(it, dict):
                            workup_parts.append(
                                f"- [{it.get('priority', 'STAT')}] {it.get('name', '')} ({it.get('loinc') or it.get('order_code') or it.get('modality', '')}): {it.get('rationale', '')}"
                            )
            red_flags = "; ".join(str(rf) for rf in (card.get("red_flags_alert") or []))
            cls_body = (
                f"Cận lâm sàng bắt buộc cho {name_vi} ({icd10}):\n"
                + ("\n".join(workup_parts) or "Theo chỉ định cơ bản")
                + f"\nCờ đỏ nguy kịch: {red_flags or 'Suy hô hấp, sốc, rối loạn tri giác'}."
            )
            c2 = self._make_chunk(
                f"chk-doc-{icd10}-cls", f"card:{icd10}", "clinical_disease_card", "workup_cls",
                src_id, src_title, f"Cận lâm sàng & Cờ đỏ {name_vi} ({icd10})",
                "Cận lâm sàng & Cờ đỏ", target, cls_body,
                icd10=icd10, syndrome_cluster=cluster, must_not_miss=must_not_miss,
            )
            if c2:
                chunks.append(c2)

            # 3. Candidate Orders, Nursing Monitoring & Disposition/Discharge
            regimen_lines: List[str] = []
            drugs_mentioned: List[str] = []
            for grp_key, grp_val in (card.get("candidate_orders") or {}).items():
                if isinstance(grp_val, dict):
                    meds = []
                    for m in grp_val.get("regimen", []):
                        if isinstance(m, dict):
                            dg = str(m.get("drug_generic") or m.get("drug_display") or "").strip()
                            if dg and dg.lower() not in drugs_mentioned:
                                drugs_mentioned.append(dg.lower())
                            caution = f" [Thận trọng: {', '.join(str(x) for x in m.get('contraindicated_if', []))}]" if m.get("contraindicated_if") else ""
                            meds.append(f"{m.get('drug_display') or dg} {m.get('dose', '')} {m.get('route', '')} {m.get('frequency', '')}{caution}".strip())
                    if meds:
                        regimen_lines.append(f"{grp_key}: {'; '.join(meds)}")

            nm = card.get("nursing_monitoring_orders") or {}
            nm_text = ""
            if isinstance(nm, dict) and (nm.get("nanda_label") or nm.get("monitoring_schedule")):
                nm_text = f" Theo dõi điều dưỡng ({nm.get('nanda_code', '')} {nm.get('nanda_label', '')}): {nm.get('monitoring_schedule', '')}."

            disp = card.get("disposition_criteria") or {}
            disch = "; ".join(str(d) for d in (card.get("discharge_criteria") or []))
            tx_body = (
                f"Phác đồ điều trị & phân tầng {name_vi} ({icd10}): "
                + (f"Y lệnh khuyến cáo: {' | '.join(regimen_lines)}. " if regimen_lines else "")
                + f"Ngoại trú: {self._fmt_value(disp.get('outpatient')) or 'theo mức độ nhẹ'}; "
                + f"Nội trú: {self._fmt_value(disp.get('inpatient_ward')) or 'cần theo dõi nội viện'}; "
                + f"Hồi sức ICU: {self._fmt_value(disp.get('icu_admission')) or 'khi có suy tạng/sốc'}."
                + nm_text
                + f" Tiêu chuẩn xuất viện an toàn: {disch or 'Sinh hiệu ổn định >= 24h, không còn cờ đỏ'}."
            )
            c3 = self._make_chunk(
                f"chk-doc-{icd10}-tx", f"card:{icd10}", "clinical_disease_card", "prescribe",
                src_id, src_title, f"Phác đồ Điều trị & Xuất viện {name_vi} ({icd10})",
                "Phác đồ Điều trị & Xuất viện", target, tx_body,
                icd10=icd10, syndrome_cluster=cluster, must_not_miss=must_not_miss,
                extra={"drugs_mentioned": drugs_mentioned} if drugs_mentioned else None,
            )
            if c3:
                chunks.append(c3)
        return chunks

    def build_syndrome_archetype_chunks(self) -> List[Dict[str, Any]]:
        chunks: List[Dict[str, Any]] = []
        if not SYNDROME_ARCHETYPES_PATH.exists():
            return chunks
        data = yaml.safe_load(SYNDROME_ARCHETYPES_PATH.read_text(encoding="utf-8")) or {}
        for syn in data.get("syndromes", []):
            sid = syn.get("syndrome_id", "")
            name_vi = syn.get("name_vi", sid)
            cluster = self.resolve_cluster(syndrome_id=sid)
            kws = ", ".join(syn.get("trigger_keywords", []))
            w_list = "; ".join(f"{w.get('name')} ({w.get('priority', 'STAT')}): {w.get('reason', '')}" for w in syn.get("workup_package", []))
            hold = ", ".join(syn.get("home_meds_to_hold", []))
            body = f"Hội chứng: {name_vi}. Từ khóa nhận diện: {kws}. Gói cận lâm sàng khẩn: {w_list}. Thuốc tại nhà cần cân nhắc tạm ngừng: {hold or 'không'}."
            ch = self._make_chunk(
                f"chk-syn-{sid}", f"syndrome:{sid}", "syndrome_archetype", "ddx",
                "src-byt-inpatient-pathways-2026", "30 Hội chứng Lâm sàng Cốt lõi",
                f"Hội chứng: {name_vi}", cluster, name_vi, body, syndrome_cluster=cluster,
            )
            if ch:
                chunks.append(ch)
        return chunks

    def build_icd10_criteria_chunks(self) -> List[Dict[str, Any]]:
        chunks: List[Dict[str, Any]] = []
        if not ICD10_CAT_PATH.exists():
            return chunks
        data = yaml.safe_load(ICD10_CAT_PATH.read_text(encoding="utf-8")) or {}
        for cat in data.get("categories", []):
            cat_name = cat.get("category", "")
            for item in cat.get("codes", []):
                code = str(item.get("icd10") or "").strip().upper()
                if not code:
                    continue
                t_vi = item.get("title_vi", code)
                scores = ", ".join(item.get("risk_scores", []))
                labs = ", ".join(str(x) for x in item.get("indicated_labs", []))
                body = f"Chuyên khoa: {item.get('specialty', '')}. Tiêu chuẩn chẩn đoán bắt buộc: {item.get('mandatory_diagnostic_criteria', '')}. Thang điểm áp dụng: {scores or 'NEWS2'}. Xét nghiệm LOINC chỉ định: {labs}."
                ch = self._make_chunk(
                    f"chk-icd-{code}", f"icd:{code}", "icd10_criteria", "ddx",
                    FALLBACK_SOURCE_MAP.get(code, "src-byt-inpatient-pathways-2026"),
                    "Danh mục Chuẩn ICD-10 Bộ Y tế", f"Tiêu chuẩn Chẩn đoán {t_vi} ({code})",
                    cat_name, f"{t_vi} ({code})", body,
                    icd10=code, must_not_miss=bool(item.get("must_not_miss", False)),
                )
                if ch:
                    chunks.append(ch)
        return chunks

    def build_cls_trigger_chunks(self) -> List[Dict[str, Any]]:
        chunks: List[Dict[str, Any]] = []
        if not CLS_TRIGGERS_PATH.exists():
            return chunks
        data = yaml.safe_load(CLS_TRIGGERS_PATH.read_text(encoding="utf-8")) or {}
        for tr in data.get("cls_triggers", []):
            tid = tr.get("trigger_id", "")
            title = tr.get("title", tid)
            src_id = tr.get("source_id", "src-byt-inpatient-pathways-2026")
            blocked = ", ".join(tr.get("blocked_drug_classes", []) or tr.get("held_drug_classes", []))
            orders = "; ".join(tr.get("mandatory_orders", []))
            body = f"Cơ chế: {tr.get('clinical_rationale', '')}. Thuốc chặn/tạm ngừng: {blocked or 'theo phanh'}. Xử trí bắt buộc: {tr.get('management_advice', orders)}."
            ch = self._make_chunk(
                f"chk-cls-{tid}", f"cls:{tid}", "cls_trigger_rule", "workup_cls",
                src_id, "Phanh An toàn Cận lâm sàng (CLS Triggers)",
                title, tr.get("modality", "lab"), title, body, must_not_miss=True,
            )
            if ch:
                chunks.append(ch)
        return chunks

    def build_store_b_chunks(self) -> List[Dict[str, Any]]:
        chunks: List[Dict[str, Any]] = []
        if not STORE_B_PATH.exists():
            return chunks
        data = yaml.safe_load(STORE_B_PATH.read_text(encoding="utf-8")) or {}
        for rec in data.get("recommendations", []):
            rec_id = str(rec.get("rec_id") or "")
            icd10 = str(rec.get("condition_icd10") or "").strip().upper()
            src_id = str(rec.get("source_id") or FALLBACK_SOURCE_MAP.get(icd10, "src-by-cap-2020"))
            r_det = rec.get("recommendation") or {}
            drug = r_det.get("drug", "")
            body = f"Khuyến cáo ({rec_id}) cho {icd10} ({rec.get('population', 'người lớn')}): Dùng {drug} ({r_det.get('route', 'IV')}, {r_det.get('dose_guidance', '')}). Dẫn chứng: {rec.get('exact_quote', '')}."
            ch = self._make_chunk(
                f"chk-rec-{rec_id}", f"rec:{rec_id}", "recommendation_unit", "prescribe",
                src_id, f"Khuyến cáo Lâm sàng {src_id}",
                f"Khuyến cáo {drug} cho {icd10}", f"Bệnh {icd10}", drug, body,
                icd10=icd10, extra={"drug": drug.lower()},
            )
            if ch:
                chunks.append(ch)
        return chunks

    def build_order_set_chunks(self) -> List[Dict[str, Any]]:
        chunks: List[Dict[str, Any]] = []
        if not ORDER_SETS_PATH.exists():
            return chunks
        data = yaml.safe_load(ORDER_SETS_PATH.read_text(encoding="utf-8")) or {}
        for os_item in data.get("order_sets", []):
            icd10 = str(os_item.get("icd10") or "").strip().upper()
            name_vi = str(os_item.get("condition_name_vi") or icd10)
            src_id = FALLBACK_SOURCE_MAP.get(icd10, "src-byt-inpatient-pathways-2026")
            w_list = "; ".join(f"{w.get('name')} ({w.get('timing', 'STAT')})" for w in os_item.get("prerequisite_workup", []))
            drugs_mentioned = []
            med_strs = []
            for m in os_item.get("medications", []):
                dg = str(m.get("drug") or "").strip()
                if dg and dg.lower() not in drugs_mentioned:
                    drugs_mentioned.append(dg.lower())
                med_strs.append(f"{dg} {m.get('dose', '')} ({m.get('route', '')})")
            np = os_item.get("nursing_profile") or {}
            body = f"Bệnh lý: {name_vi} ({icd10}, ưu tiên: {os_item.get('emergency_priority', 'ROUTINE')}). Cận lâm sàng tiên quyết: {w_list}. Phác đồ thuốc mẫu: {'; '.join(med_strs)}. Chăm sóc điều dưỡng: {np.get('nanda_label', '')} ({np.get('monitoring_schedule', '')})."
            ch = self._make_chunk(
                f"chk-os-{icd10}", f"orderset:{icd10}", "order_set_guide", "prescribe",
                src_id, f"Bộ Y lệnh Chuẩn CarePulse ({os_item.get('organ_system', '')})",
                f"Bộ Y lệnh Chuẩn {name_vi} ({icd10})", "Cận lâm sàng & Điều trị", f"{name_vi} ({icd10})", body,
                icd10=icd10, extra={"drugs_mentioned": drugs_mentioned} if drugs_mentioned else None,
            )
            if ch:
                chunks.append(ch)
        return chunks

    def build_specialty_pack_chunks(self) -> List[Dict[str, Any]]:
        chunks: List[Dict[str, Any]] = []
        if not SPECIALTY_PACKS_DIR.exists():
            return chunks
        for pf in sorted(SPECIALTY_PACKS_DIR.glob("*.yaml")):
            pack = yaml.safe_load(pf.read_text(encoding="utf-8")) or {}
            sid = pack.get("specialty_id") or pack.get("department_id") or pf.stem
            disp = pack.get("display_name_vi", sid)
            icds_list = [str(x).strip().upper() for x in pack.get("priority_icd10", []) if x]
            icds_str = ", ".join(icds_list)

            traps = []
            for cl in pack.get("disease_clusters", []):
                cl_name = cl.get("display_name_vi", cl.get("cluster_id", ""))
                cl_traps = "; ".join(str(t) for t in cl.get("key_safety_traps", []))
                if cl_name or cl_traps:
                    traps.append(f"{cl_name}: {cl_traps}")

            overrides = "; ".join(self._fmt_value(ov) for ov in pack.get("safety_overrides", []))
            transfers = "; ".join(self._fmt_value(tr) for tr in pack.get("transfer_out_triggers", []))
            conflicts = "; ".join(
                f"{cr.get('clinical_situation', '')} -> {cr.get('rule') or cr.get('action', '')}"
                for cr in pack.get("conflict_resolutions", [])
                if isinstance(cr, dict)
            )

            body = (
                f"Chuyên khoa {disp}: Trọng tâm lâm sàng {pack.get('lead_focus', '')}. "
                f"Các mã ICD-10 quản lý chính: {icds_str}. "
                + (f"Cụm bệnh liên khoa & bẫy an toàn: {' | '.join(traps)}. " if traps else "")
                + (f"Phanh an toàn đặc thù chuyên khoa: {overrides}. " if overrides else "")
                + (f"Tiêu chuẩn hội chẩn / chuyển khoa khẩn: {transfers}. " if transfers else "")
                + (f"Giải quyết xung đột điều trị liên khoa: {conflicts}." if conflicts else "")
            )
            ch = self._make_chunk(
                f"chk-spec-{sid}", f"specialty:{sid}", "specialty_pack", "ddx",
                "src-byt-inpatient-pathways-2026", "Gói Chuyên khoa Lâm sàng Liên khoa",
                f"Chuyên khoa {disp}", "Hướng dẫn Chuyên khoa & Giải xung đột", disp, body,
                extra={"icd10_codes": icds_list} if icds_list else None,
            )
            if ch:
                chunks.append(ch)
        return chunks

    def build_clinical_condition_chunks(self) -> List[Dict[str, Any]]:
        chunks: List[Dict[str, Any]] = []
        if not CONDITIONS_PATH.exists():
            return chunks
        conds = json.loads(CONDITIONS_PATH.read_text(encoding="utf-8"))
        for c_key, item in conds.items():
            icd10 = str(item.get("icd10") or "").strip().upper()
            name_vi = str(item.get("name_vi") or c_key)
            src_id = FALLBACK_SOURCE_MAP.get(icd10, "src-byt-inpatient-pathways-2026")
            rfs = ", ".join(str(r) for r in item.get("red_flags", []))
            tests = ", ".join(str(t) for t in item.get("prerequisite_tests", []))
            body = f"Bệnh lý: {name_vi} (ICD-10: {icd10}). Hướng xử trí điển hình: {item.get('typical_disposition', 'nội trú')}. Dấu hiệu cờ đỏ: {rfs or 'theo dõi sinh hiệu'}. Cận lâm sàng cần làm: {tests or 'công thức máu, sinh hóa'}."
            ch = self._make_chunk(
                f"chk-cond-{icd10}-{c_key[:16].replace(' ', '_')}", f"cond:{icd10}", "condition_profile", "ddx",
                src_id, f"Từ điển Bệnh lý ({item.get('specialty', 'Nội khoa')})",
                f"Hồ sơ Bệnh lý {name_vi} ({icd10})", "Phân tầng & Tầm soát", f"{name_vi} ({icd10})", body,
                icd10=icd10, must_not_miss=bool(item.get("must_not_miss", False)),
            )
            if ch:
                chunks.append(ch)
        return chunks

    def build_organ_guardrail_chunks(self) -> List[Dict[str, Any]]:
        """Sinh chunks chuẩn hóa từ 4 bộ rào an toàn liên cơ quan & nhiễu xét nghiệm."""
        chunks: List[Dict[str, Any]] = []
        ss = self.knowledge_dir / "shared_standards"

        # 1. Cross-organ conflicts
        coc_path = ss / "cross_organ_conflicts.yaml"
        if coc_path.exists():
            data = yaml.safe_load(coc_path.read_text(encoding="utf-8")) or {}
            for idx, r in enumerate(data.get("conflicts", data.get("cross_organ_conflicts", []))):
                cid = r.get("conflict_id") or r.get("id") or f"COC-{idx+1}"
                title = r.get("title_vi") or r.get("name") or cid
                body = (
                    f"Xung đột điều trị liên cơ quan ({cid} - {title}): "
                    f"Trục cơ quan {r.get('organ_a', '')} ↔ {r.get('organ_b', '')}. "
                    f"Cơ chế xung đột: {r.get('mechanism', r.get('description', ''))}. "
                    f"Phác đồ cân bằng ưu tiên: {r.get('resolution', r.get('clinical_guidance', self._fmt_value(r)))}."
                )
                ch = self._make_chunk(
                    f"chk-organ-coc-{cid}", f"organ:{cid}", "cross_organ_guardrail", "prescribe",
                    r.get("source_id", "src-byt-inpatient-pathways-2026"),
                    "Rào An toàn Xung đột Liên cơ quan", title, "Xung đột Đa bệnh lý", title, body,
                    must_not_miss=True,
                )
                if ch:
                    chunks.append(ch)

        # 2. Functional vs Organic Red Flags
        forf_path = ss / "functional_organic_redflags.yaml"
        if forf_path.exists():
            data = yaml.safe_load(forf_path.read_text(encoding="utf-8")) or {}
            for idx, g in enumerate(data.get("gates", data.get("red_flag_gates", []))):
                gid = g.get("gate_id") or g.get("id") or f"FORF-{idx+1}"
                title = g.get("syndrome_vi") or g.get("title_vi") or gid
                body = (
                    f"Cổng loại trừ bệnh thực thể nguy hiểm trước khi chẩn đoán rối loạn cơ năng ({gid} - {title}): "
                    f"{self._fmt_value(g)}"
                )
                ch = self._make_chunk(
                    f"chk-organ-forf-{gid}", f"forf:{gid}", "red_flag_gate", "ddx",
                    g.get("source_id", "src-byt-inpatient-pathways-2026"),
                    "Cổng Cờ đỏ Thực thể vs Cơ năng", title, "Loại trừ Bệnh Thực thể", title, body,
                    must_not_miss=True,
                )
                if ch:
                    chunks.append(ch)

        # 3. Iatrogenic cascades & Unmasking
        iat_path = ss / "iatrogenic_and_cascades.yaml"
        if iat_path.exists():
            data = yaml.safe_load(iat_path.read_text(encoding="utf-8")) or {}
            for sec_key in ("prescribing_cascades", "unmasking_traps", "double_fault_guards"):
                for idx, item in enumerate(data.get(sec_key, [])):
                    rid = item.get("rule_id") or item.get("id") or f"{sec_key}-{idx+1}"
                    title = item.get("title_vi") or item.get("name") or rid
                    body = f"Cảnh báo bẫy y sinh / chuỗi kê đơn chồng thuốc ({sec_key} - {rid}): {self._fmt_value(item)}."
                    ch = self._make_chunk(
                        f"chk-organ-iat-{rid}", f"iat:{rid}", "iatrogenic_guardrail", "prescribe",
                        item.get("source_id", "src-pharmacist-safety-grid"),
                        "Phòng ngừa Chuỗi Kê đơn & Che lấp Triệu chứng", title, sec_key, title, body,
                        must_not_miss=True,
                    )
                    if ch:
                        chunks.append(ch)

        # 4. Drug-Lab Interferences
        dli_path = ss / "drug_lab_interferences.yaml"
        if dli_path.exists():
            data = yaml.safe_load(dli_path.read_text(encoding="utf-8")) or {}
            for idx, item in enumerate(data.get("interferences", [])):
                drug = str(item.get("drug") or "").strip()
                loinc = str(item.get("loinc") or "").strip()
                tname = item.get("test_name", loinc)
                title = f"Nhiễu xét nghiệm {tname} ({loinc}) do {drug}"
                body = (
                    f"Tác động thuốc lên cận lâm sàng: Hoạt chất {drug} làm thay đổi {tname} (LOINC {loinc}, chiều hướng {item.get('direction', '')}, "
                    f"nhiễu giả tạo={item.get('is_artifact', False)}). Cơ chế: {item.get('mechanism', '')}. "
                    f"Hành động lâm sàng: {item.get('clinical_action', '')}."
                )
                ch = self._make_chunk(
                    f"chk-dli-{idx+1}-{loinc}", f"dli:{drug}:{loinc}", "drug_lab_interference", "workup_cls",
                    item.get("source_id", "src-pharmacist-safety-grid"),
                    " Cẩm nang Nhiễu Thuốc – Xét nghiệm", title, "Phân tích Cận lâm sàng", title, body,
                    extra={"drug": drug.lower()},
                )
                if ch:
                    chunks.append(ch)

        return chunks

    def build_chunks(self) -> List[Dict[str, Any]]:
        all_chunks = (
            self.build_disease_card_chunks()
            + self.build_syndrome_archetype_chunks()
            + self.build_icd10_criteria_chunks()
            + self.build_cls_trigger_chunks()
            + self.build_store_b_chunks()
            + self.build_order_set_chunks()
            + self.build_specialty_pack_chunks()
            + self.build_clinical_condition_chunks()
            + self.build_organ_guardrail_chunks()
        )
        DOCTOR_GOLD_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(DOCTOR_GOLD_PATH, "w", encoding="utf-8") as f:
            for ch in all_chunks:
                f.write(json.dumps(ch, ensure_ascii=False) + "\n")
        logger.info("DoctorKnowledgeChunkBuilder generated %d clean 4D-faceted chunks.", len(all_chunks))
        return all_chunks


def build_disease_card_chunks() -> List[Dict[str, Any]]:
    return DoctorKnowledgeChunkBuilder().build_disease_card_chunks()


def build_store_b_chunks() -> List[Dict[str, Any]]:
    return DoctorKnowledgeChunkBuilder().build_store_b_chunks()


def build_order_set_chunks() -> List[Dict[str, Any]]:
    return DoctorKnowledgeChunkBuilder().build_order_set_chunks()


def build_clinical_condition_chunks() -> List[Dict[str, Any]]:
    return DoctorKnowledgeChunkBuilder().build_clinical_condition_chunks()


def generate_all_doctor_gold_chunks() -> List[Dict[str, Any]]:
    return DoctorKnowledgeChunkBuilder().build_chunks()

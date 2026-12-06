"""Nursing Care Service (CP03 -> CarePulse).

Dieu phoi tron luong nghiep vu Dieu duong cho ca 3 che do:
  1. `qa`: Tra cuu quy trinh m1 + m2 co trich dan nguon CarePulse.
  2. `care_plan`: De xuat ke hoach cham soc Tang 1 (NANDA-NIC-NOC) co Out-of-Domain Guard.
  3. `phieu_cham_soc`: Soan dong ghi nhan Phieu cham soc MS: 09/BV-01 (Tang 2) voi:
     - Truy xuat Hybrid (RapidFuzz Top-50 -> BM25 + FAISS bge-m3 -> RRF k=40 -> Top-5)
     - Sap xep Lost-in-the-Middle linh hoat theo thu tu bat doi xung (1 -> 3 -> 5 -> 4 -> 2)
     - Airlock PII qua NursingLLMGateway(LLMGateway) (Bat bien 4)
     - Kiem tra Schema JSON + xac thuc ID trong cp03_database
     - Phan loai tham quyen AUTONOMOUS vs ORDER_REQUIRED dong bo voi core.ward.nursing (Bat bien 6)
     - Kiem tra nhat quan duong truyen xam lan qua ClinicalDeviceConsistencyGuard (nap dong tu knowledge/)
     - Safe Mode Fallback xac dinh khi LLM offline/degraded (Bat bien 7)
"""
from __future__ import annotations

import functools
import json
import logging
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from core.clinical_domains.nursing.rag.hybrid_retriever import (
    BaseNursingRetriever,
    HybridRRFStrategy,
    RetrievalConfig,
)
from core.clinical_domains.nursing.rag.llm_adapter import NursingLLMGateway
from core.clinical_domains.nursing.rag.prompt_builder import NursingPromptBuilder
from core.clinical_domains.nursing.rag.repository import CP03KnowledgeRepository, REPO_ROOT
from core.clinical_domains.nursing.rag.text_utils import normalize_vi
from core.clinical_domains.nursing.ward.nursing import authority as ward_authority
from core.domain.encounter import DeidentifiedClinicalContext

logger = logging.getLogger("NursingCareService")

DEFAULT_KNOWLEDGE_ROOT = Path(os.getenv("KNOWLEDGE_BASE_PATH", str(REPO_ROOT / "knowledge")))


def classify_intervention_authority(text: str) -> dict[str, Any]:
    """Phan loai tham quyen hanh dong dieu duong: AUTONOMOUS vs ORDER_REQUIRED (Bat bien 6).

    Dong bo truc tiep tu tieu chuan lam sang tai core.ward.nursing.authority, khong hardcode rieng.
    """
    return ward_authority(text)


DEVICE_INDICATOR_KEYS = ("discontinuation_indicators", "device_indicators", "reinsertion_indicators")


@functools.lru_cache(maxsize=4)
def load_device_safety_rules(knowledge_root_str: str = "") -> dict[str, Any]:
    """Tieu chi nhat quan duong truyen, chi tu nurse/order_verification/invasive_device_safety.yaml.

    Tep thieu, YAML hong, thieu khoa, danh sach tu khoa rong hoac warning_template rong → RuntimeError.
    """
    base = Path(knowledge_root_str) if knowledge_root_str else DEFAULT_KNOWLEDGE_ROOT
    if not base.is_absolute():
        base = (REPO_ROOT / base).resolve()
    rule_path = base / "nurse" / "order_verification" / "invasive_device_safety.yaml"
    try:
        data = yaml.safe_load(rule_path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as e:
        raise RuntimeError(f"Không nạp được tiêu chí an toàn đường truyền {rule_path} ({type(e).__name__}: {e})") from e
    if not isinstance(data, dict):
        raise RuntimeError(f"{rule_path}: nội dung không phải bảng khóa → giá trị")
    bad = [k for k in DEVICE_INDICATOR_KEYS
           if not isinstance(data.get(k), list) or not any(str(w).strip() for w in data[k])]
    if not str(data.get("warning_template") or "").strip():
        bad.append("warning_template")
    if bad:
        raise RuntimeError(f"{rule_path}: thiếu hoặc rỗng {', '.join(bad)}")
    return data


class ClinicalDeviceConsistencyGuard:
    """Kiem tra tinh nhat quan cua duong truyen va dung cu xam lan dua tren tri thuc dong."""

    @classmethod
    def check_warnings(
        cls,
        history_entries: list[dict[str, Any]],
        current_note: str,
        actions: list[str],
        knowledge_root: Path | None = None,
    ) -> list[str]:
        # Nap truoc nhanh tra ve som: tap luat hong luon bao loi, ke ca khi chua co lich su
        rules = load_device_safety_rules(str(knowledge_root) if knowledge_root else "")
        if not history_entries or not actions:
            return []

        discontinued_words = [normalize_vi(str(w)) for w in rules["discontinuation_indicators"] if str(w).strip()]
        device_words = [normalize_vi(str(w)) for w in rules["device_indicators"] if str(w).strip()]
        reinsert_words = [normalize_vi(str(w)) for w in rules["reinsertion_indicators"] if str(w).strip()]
        warning_msg = rules["warning_template"]

        hist_text = normalize_vi(" ".join(json.dumps(e, ensure_ascii=False) for e in history_entries))
        curr_text = normalize_vi(current_note)

        # 1. Kiem tra xem lich su co ghi nhan rut/ngung duong truyen/dung cu khong
        is_discontinued = any(dw in hist_text for dw in discontinued_words) and any(
            dev in hist_text for dev in device_words)
        if not is_discontinued:
            return []

        # 2. Kiem tra xem hien tai co y lenh dat lai/truyen moi khong
        if any(rw in curr_text for rw in reinsert_words):
            return []

        # 3. Kiem tra cac hanh dong de xuat co cham soc kim/duong truyen hoac can thiep phu thuoc duong truyen khong
        warnings: list[str] = []
        for act in actions:
            act_norm = normalize_vi(act)
            matches_device = any(dev in act_norm for dev in device_words)
            auth = classify_intervention_authority(act)
            is_order_required = auth.get("authority") == "ORDER_REQUIRED"

            if matches_device or (is_order_required and any(m in ("truyền dịch", "tiêm") for m in auth.get("matched", []))):
                warnings.append(warning_msg)
                break

        return warnings


def _extract_json_object(raw_text: str) -> dict[str, Any] | None:
    text = (raw_text or "").strip()
    if not text:
        return None
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except Exception as e:
        logger.debug("Failed parsing clean JSON: %s", e)
    match = re.search(r"\{.*\}", text, flags=re.S)
    if not match:
        return None
    try:
        parsed = json.loads(match.group(0))
        return parsed if isinstance(parsed, dict) else None
    except Exception as e:
        logger.debug("Failed parsing regex-matched JSON: %s", e)
        return None


@functools.lru_cache(maxsize=1)
def _load_sample_phieu_data(knowledge_root_str: str = "") -> dict[str, Any]:
    """Nap ban ghi mau tu data/nurse/templates/phieu_09bv01_sample.json de dung cho Safe Mode."""
    base = Path(knowledge_root_str) if knowledge_root_str else DEFAULT_KNOWLEDGE_ROOT
    if not base.is_absolute():
        base = (REPO_ROOT / base).resolve()

    sample_path = REPO_ROOT / "data" / "nurse" / "templates" / "phieu_09bv01_sample.json"
    if not sample_path.is_file():
        sample_path = base / "nurse" / "care_plans" / "mau_phieu_cham_soc_gia.json"
    if sample_path.is_file():
        try:
            return json.loads(sample_path.read_text(encoding="utf-8"))
        except Exception as e:
            logger.debug("Failed reading sample phieu data: %s", e)
    return {}


class NursingCareService:
    """Facade dich vu Dieu duong cho CP03 Hybrid RAG + Soan Phieu cham soc MS 09/BV-01."""

    def __init__(
        self,
        *,
        repo: CP03KnowledgeRepository | None = None,
        retriever: BaseNursingRetriever | None = None,
        prompt_builder: NursingPromptBuilder | None = None,
        llm_gateway: NursingLLMGateway | None = None,
        index_dir: Path | None = None,
        retrieval_config: RetrievalConfig | None = None,
    ):
        self.repo = repo or CP03KnowledgeRepository()
        self._explicit_retriever = retriever
        self._index_dir = index_dir
        self._retrieval_config = retrieval_config
        self._prefer_unified_qdrant = retriever is None and index_dir is None
        self._fallback_retriever: BaseNursingRetriever | None = retriever
        self.prompt_builder = prompt_builder or NursingPromptBuilder()
        self.llm = llm_gateway or NursingLLMGateway()

    @property
    def retriever(self) -> BaseNursingRetriever:
        if self._fallback_retriever is None:
            self._fallback_retriever = HybridRRFStrategy(
                self.repo,
                index_dir=self._index_dir,
                config=self._retrieval_config,
            )
        return self._fallback_retriever

    def search(
        self,
        query: str,
        *,
        quy_trinh: str = "",
        top_k: int = 5,
        include_m1_support: bool = True,
        include_ocr_draft: bool = False,
    ) -> dict[str, Any]:
        """Ưu tiên UnifiedQdrantStore (domain='nursing'); fallback HybridRRFStrategy khi cần."""
        if self._prefer_unified_qdrant:
            try:
                from core.clinical_domains.nursing.rag.context_order import reorder_lost_in_middle
                from core.domain.ports import resolve_port

                q_store = resolve_port("vector_store")
                doc_types = None if include_m1_support else ["nursing_care_pathway", "nic_handbook", "nanda_care_plan"]
                extra_filters: dict[str, Any] = {}
                if not include_ocr_draft:
                    extra_filters["status"] = "current"
                if quy_trinh:
                    extra_filters["quy_trinh"] = quy_trinh
                hits = q_store.retrieve(
                    query,
                    top_k=top_k,
                    domain="nursing",
                    doc_types=doc_types,
                    **extra_filters,
                )
                if hits:
                    ranked = []
                    for idx, h in enumerate(hits[:top_k], 1):
                        raw_meta = h.metadata if isinstance(h.metadata, dict) else {}
                        nested_meta = raw_meta.get("meta") if isinstance(raw_meta.get("meta"), dict) else {}
                        merged_meta = {
                            **nested_meta,
                            "chan_doan_id": nested_meta.get("chan_doan_id") or raw_meta.get("chan_doan_id") or "",
                            "ma_nanda": nested_meta.get("ma_nanda") or raw_meta.get("ma_nanda") or "",
                        }
                        ranked.append({
                            "id": h.chunk_id,
                            "rank": idx,
                            "text": h.text,
                            "noi_dung": h.text,
                            "tieu_de": h.title,
                            "quy_trinh": quy_trinh or raw_meta.get("quy_trinh") or h.section,
                            "carepulse_source_id": h.source_id,
                            "rrf_score": h.score,
                            "semantic_score": h.score,
                            "meta": merged_meta,
                        })
                    llm_ordered = reorder_lost_in_middle(ranked)
                    return {
                        "query": query,
                        "mode": f"unified_qdrant_{q_store.retrieval_mode.lower()}",
                        "eligible_count": len(ranked),
                        "ranked": ranked,
                        "llm_ordered": llm_ordered,
                        "order_pattern": [r["rank"] for r in llm_ordered],
                    }
            except Exception as exc:
                logger.debug("UnifiedQdrantStore nursing search fallback to local retriever: %s", exc)

        return self.retriever.retrieve(
            query,
            quy_trinh=quy_trinh,
            include_m1_support=include_m1_support,
            include_ocr_draft=include_ocr_draft,
            top_k=top_k,
        )

    def _collect_source_ids(self, retrieval: dict[str, Any]) -> list[str]:
        seen: list[str] = []
        for item in retrieval.get("ranked", []):
            sid = item.get("carepulse_source_id") or ""
            if sid and sid not in seen:
                seen.append(sid)
        if not seen:
            seen.append("src-form-ms09-bv01")
        return seen

    @staticmethod
    def _parse_as_of_date_time(as_of: str) -> tuple[str, str]:
        """Chuyen moc ISO-8601 sang (DD/MM/YYYY, HH:MM) khop phieu_cham_soc.schema.json."""
        if as_of:
            try:
                dt = datetime.fromisoformat(as_of)
                return dt.strftime("%d/%m/%Y"), dt.strftime("%H:%M")
            except ValueError:
                pass
        now = datetime.now()
        return now.strftime("%d/%m/%Y"), now.strftime("%H:%M")

    def _build_safe_mode_phieu(
        self,
        *,
        as_of: str,
        loai_ghi: str,
        current_note: str,
        db_candidates: dict[str, Any],
        clinical_context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Safe Mode Fallback xac dinh (Bat bien 7) khop 100% phieu_cham_soc.schema.json."""
        ctx = clinical_context or {}
        in_domain = bool(db_candidates.get("in_domain"))
        qt = db_candidates.get("quy_trinh", "") if in_domain else ""
        ngay, gio = self._parse_as_of_date_time(as_of)

        valid_loai = {"nhan_benh", "theo_doi", "dem", "ban_giao_tua", "nhan_ca", "thu_thuat", "sua_ho_so"}
        safe_loai = loai_ghi if loai_ghi in valid_loai else "theo_doi"

        raw_gender = str(ctx.get("gender") or "").strip().lower()
        gioi = "Nam" if raw_gender in ("male", "nam", "m") else ("Nữ" if raw_gender in ("female", "nu", "nữ", "f") else None)
        chan_doan_ykhoa = str(ctx.get("diagnosis_title") or ctx.get("icd10") or "").strip() or None

        can_thiep: list[str] = []
        lien_ket: dict[str, list[str]] = {"chan_doan": [], "hanh_dong": [], "luong_gia": []}

        # Lay hanh dong mau tu kho mau_phieu_cham_soc_gia.json neu co, dam bao tinh nhat quan tri thuc
        sample_doc = _load_sample_phieu_data(str(self.repo.knowledge_root))
        sample_rows = sample_doc.get("dong") or []
        matched_sample = next((r for r in sample_rows if r.get("loai") == safe_loai), None)

        if matched_sample and matched_sample.get("thuc_hien_y_lenh_cham_soc"):
            can_thiep = [str(a).lstrip("-+ ").strip() for a in matched_sample["thuc_hien_y_lenh_cham_soc"][:4]]
        else:
            can_thiep = [
                "Theo dõi dấu hiệu sinh tồn, tình trạng toàn thân và diễn biến triệu chứng của người bệnh.",
                "Thực hiện đúng các y lệnh hiện hành và báo bác sĩ ngay khi có bất thường.",
            ]

        if in_domain and db_candidates.get("chan_doan_ung_vien"):
            top_cd = db_candidates["chan_doan_ung_vien"][0]
            lien_ket["chan_doan"] = [top_cd["chan_doan_id"]]
            for mt in top_cd.get("muc_tieu", [])[:1]:
                for lg in mt.get("luong_gia", [])[:1]:
                    lien_ket["luong_gia"].append(lg["id"])
                for nh in mt.get("nhom_can_thiep", [])[:1]:
                    for hd in nh.get("hanh_dong", [])[:2]:
                        lien_ket["hanh_dong"].append(hd["id"])
                        can_thiep.append(hd["hanh_dong"])

        dien_bien_lines = [
            ln.strip() for ln in (current_note or "Người bệnh đang được theo dõi tại khoa.").splitlines() if ln.strip()
        ] or ["Người bệnh đang được theo dõi tại khoa."]

        return {
            "phieu": {
                "ten_phieu": "PHIẾU CHĂM SÓC",
                "nguoi_ghi": "Điều dưỡng",
                "mau_so": "MS: 09/BV-01",
                "phieu_so": "[MASKED]",
                "so_vao_vien": "[MASKED]",
            },
            "nguoi_benh": {
                "ho_ten": "[MASKED]",
                "tuoi": "[MASKED]",
                "gioi": gioi,
                "so_giuong": "[MASKED]",
                "buong": "[MASKED]",
                "chan_doan": chan_doan_ykhoa,
            },
            "quy_trinh_tham_chieu": qt,
            "dong": [
                {
                    "ngay": ngay,
                    "gio": gio,
                    "loai": safe_loai,
                    "theo_doi_dien_bien": [ln[:500] for ln in dien_bien_lines[:5]],
                    "thuc_hien_y_lenh_cham_soc": can_thiep,
                    "ky_ten": "[MASKED]",
                    "lien_ket": lien_ket,
                }
            ],
            "canh_bao": [],
        }

    def draft_care_note(
        self,
        *,
        user_query: str,
        mode: str = "phieu_cham_soc",
        current_note: str = "",
        history_entries: list[dict[str, Any]] | None = None,
        clinical_context: DeidentifiedClinicalContext | dict[str, Any] | None = None,
        quy_trinh: str = "",
        icd10: str = "",
        as_of: str = "",
        loai_ghi: str = "theo_doi",
        include_m1_support: bool = True,
        include_ocr_draft: bool = False,
        use_llm: bool = True,
    ) -> dict[str, Any]:
        """Chay tron luong RAG + Dynamic DB Lookup + LLM (hoac Safe Mode) + Post-validation."""
        hist = history_entries or []
        ctx = DeidentifiedClinicalContext.model_validate(clinical_context or {}).to_prompt_dict()
        effective_icd = icd10 or ctx["icd10"]

        retrieval_query = " ".join(p for p in (user_query, current_note, effective_icd) if p).strip()
        retrieval = self.search(
            retrieval_query,
            quy_trinh=quy_trinh,
            top_k=5,
            include_m1_support=include_m1_support,
            include_ocr_draft=include_ocr_draft,
        )
        db_candidates = self.repo.lookup_structured_candidates(
            retrieval_query,
            quy_trinh=quy_trinh,
            icd10=effective_icd,
        )

        system_prompt, user_prompt = self.prompt_builder.build_messages(
            mode=mode,
            user_query=user_query or "Soạn ghi nhận thực hiện y lệnh / chăm sóc điều dưỡng.",
            llm_ordered_chunks=retrieval["llm_ordered"],
            db_candidates=db_candidates,
            clinical_context=ctx,
            current_note=current_note,
            history_entries=hist,
            as_of=as_of,
        )

        source_ids = self._collect_source_ids(retrieval)
        warnings: list[str] = []
        degraded = False
        model_used = "safe-mode-fallback"
        usage: dict[str, Any] = {}
        raw_text = ""

        if use_llm and self.llm.is_available():
            llm_res = self.llm.generate_structured(
                user_prompt,
                system_prompt,
                json_mode=(mode == "phieu_cham_soc"),
            )
            raw_text = llm_res.content
            model_used = llm_res.model
            usage = llm_res.usage
            if llm_res.degraded:
                degraded = True
                warnings.append(f"LLM khong kha dung hoac suy giam ({llm_res.error}); da kich hoat Safe Mode.")
        else:
            degraded = True
            if use_llm:
                warnings.append("Chua cau hinh API key LLM; da tra ve ban nhap Safe Mode xac dinh.")

        # Che do phieu_cham_soc (Tang 2): parse + validate JSON Schema + Authority + Consistency
        phieu_payload: dict[str, Any] | None = None
        schema_errors: list[str] = []
        authority_flags: list[dict[str, Any]] = []

        if mode == "phieu_cham_soc":
            parsed = _extract_json_object(raw_text) if raw_text else None
            if parsed is None:
                degraded = True
                if raw_text:
                    warnings.append("Dau ra LLM khong phai JSON MS 09/BV-01 hop le; chuyen sang Safe Mode.")
                phieu_payload = self._build_safe_mode_phieu(
                    as_of=as_of,
                    loai_ghi=loai_ghi,
                    current_note=current_note or user_query,
                    db_candidates=db_candidates,
                    clinical_context=ctx,
                )
            else:
                phieu_payload = parsed
                # Bao dam Out-of-Domain guard: neu in_domain=False thi xoa lien ket ep
                if not db_candidates.get("in_domain"):
                    if phieu_payload.get("quy_trinh_tham_chieu"):
                        warnings.append("Out-of-Domain guard: da xoa quy_trinh_tham_chieu khong thuoc benh canh.")
                        phieu_payload["quy_trinh_tham_chieu"] = ""
                    for d in phieu_payload.get("dong") or []:
                        if isinstance(d, dict) and isinstance(d.get("lien_ket"), dict):
                            if any(d["lien_ket"].get(k) for k in ("chan_doan", "hanh_dong", "luong_gia")):
                                warnings.append("Out-of-Domain guard: da xoa ma lien_ket NANDA/NIC/NOC ngoai pham vi.")
                                d["lien_ket"] = {"chan_doan": [], "hanh_dong": [], "luong_gia": []}

            schema_errors = self.repo.validate_phieu_cham_soc(phieu_payload)
            if schema_errors:
                warnings.append(f"Phat hien {len(schema_errors)} loi schema/ID MS 09/BV-01; can dieu duong ra soat.")

            # 1. Trich xuat cac canh bao lam sang duoc LLM sinh truc tiep (Goi y 1: Few-shot prompt)
            llm_warnings = phieu_payload.get("canh_bao")
            if isinstance(llm_warnings, list):
                for w in llm_warnings:
                    if isinstance(w, str) and w.strip() and w not in warnings:
                        warnings.append(w.strip())

            # 2. Phan loai tham quyen AUTONOMOUS vs ORDER_REQUIRED (Bat bien 6)
            all_actions: list[str] = []
            for d in phieu_payload.get("dong") or []:
                if isinstance(d, dict):
                    acts = d.get("thuc_hien_y_lenh_cham_soc") or d.get("can_thiep") or []
                    if isinstance(acts, list):
                        all_actions.extend(str(a) for a in acts)
            for act in all_actions:
                auth = classify_intervention_authority(act)
                authority_flags.append({"action": act, **auth})

            # 3. Kiem tra tinh nhat quan cua duong truyen xam lan qua ClinicalDeviceConsistencyGuard
            # Dua tren tap luat dong nap tu knowledge/ (khong hardcode tu khoa trong code)
            device_warnings = ClinicalDeviceConsistencyGuard.check_warnings(
                hist,
                current_note,
                all_actions,
                knowledge_root=self.repo.knowledge_root,
            )
            for dw in device_warnings:
                if dw not in warnings:
                    warnings.append(dw)

        elif not raw_text:
            # Safe Mode cho qa / care_plan
            top_titles = [c.get("tieu_de", "") for c in retrieval.get("ranked", [])[:3] if c.get("tieu_de")]
            raw_text = (
                "[Safe Mode] He thong truy xuat duoc cac muc quy trinh lien quan: "
                + ("; ".join(top_titles) if top_titles else "chua co muc phu hop")
                + ". Vui long doi chieu truc tiep quy trinh goc truoc khi thuc hien."
            )

        return {
            "mode": mode,
            "degraded": degraded,
            "model": model_used,
            "usage": usage,
            "in_domain": bool(db_candidates.get("in_domain")),
            "quy_trinh": db_candidates.get("quy_trinh", ""),
            "answer": raw_text if mode != "phieu_cham_soc" else json.dumps(phieu_payload, ensure_ascii=False),
            "phieu_cham_soc": phieu_payload,
            "schema_errors": schema_errors,
            "authority_flags": authority_flags,
            "warnings": warnings,
            "human_review_required": True,  # Bat bien 1: AI chi goi y, dieu duong quyet dinh
            "provenance": {
                "source_ids": source_ids,
                "retrieval_mode": retrieval.get("mode", ""),
                "order_pattern": retrieval.get("order_pattern", []),
                "chunk_ids": [c["id"] for c in retrieval.get("llm_ordered", [])],
            },
            "retrieval": retrieval,
        }

    def status(self) -> dict[str, Any]:
        ret_status = self.retriever.status() if hasattr(self.retriever, "status") else {}
        return {
            "llm_available": self.llm.is_available(),
            "llm_model": self.llm.config.model,
            "retriever": ret_status,
        }

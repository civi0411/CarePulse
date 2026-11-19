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
     - Kiem tra nhat quan duong truyen xam lan qua InvasiveDeviceConsistencyGuard
     - Safe Mode Fallback xac dinh khi LLM offline/degraded (Bat bien 7)
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from core.clinical_domains.nursing.rag.hybrid_retriever import (
    BaseNursingRetriever,
    HybridRRFStrategy,
    RetrievalConfig,
)
from core.clinical_domains.nursing.rag.llm_adapter import NursingLLMGateway
from core.clinical_domains.nursing.rag.prompt_builder import NursingPromptBuilder
from core.clinical_domains.nursing.rag.repository import CP03KnowledgeRepository
from core.clinical_domains.nursing.rag.text_utils import normalize_vi
from core.clinical_domains.nursing.ward.nursing import authority as ward_authority


def classify_intervention_authority(text: str) -> dict[str, Any]:
    """Phan loai tham quyen hanh dong dieu duong: AUTONOMOUS vs ORDER_REQUIRED (Bat bien 6).

    Dong bo truc tiep tu tieu chuan lam sang tai core.ward.nursing.authority, khong hardcode rieng.
    """
    return ward_authority(text)


class InvasiveDeviceConsistencyGuard:
    """Kiem tra tinh nhat quan cua duong truyen va dung cu xam lan trong ho so dieu duong."""

    DISCONTINUED_PATTERNS = (
        r"r[uú]t\s+(?:kim|catheter|sonde|ong)",
        r"ng[uư]ng\s+(?:truy[eề]n|d[iị]ch)",
        r"kh[oô]ng\s+c[oò]n\s+(?:d[uư][oờ]ng\s+truy[eề]n|kim)",
    )
    REINSERTION_PATTERNS = (
        r"[đd][aặ]t\s+(?:l[aạ]i|m[oớ]i)\s+(?:kim|catheter|sonde)",
        r"y\s+l[eệ]nh\s+truy[eề]n\s+m[oớ]i",
    )
    ACTIVE_MAINTENANCE_PATTERNS = (
        r"ch[aă]m\s+s[oó]c\s+(?:kim\s+lu[oồ]n|catheter)",
        r"duy\s+tr[iì]\s+(?:d[uư][oờ]ng\s+truy[eề]n|t[oố]c\s+[đd][oộ]\s+truy[eề]n)",
        r"kim\s+lu[oồ]n\s+[đd]ang\s+l[uư]u",
    )

    @classmethod
    def check_warnings(
        cls,
        history_entries: list[dict[str, Any]],
        current_note: str,
        actions: list[str],
    ) -> list[str]:
        hist_text = normalize_vi(" ".join(json.dumps(e, ensure_ascii=False) for e in history_entries))
        curr_text = normalize_vi(current_note)

        is_discontinued = any(re.search(p, hist_text) for p in cls.DISCONTINUED_PATTERNS)
        if not is_discontinued:
            return []

        has_reinsertion = any(re.search(p, curr_text) for p in cls.REINSERTION_PATTERNS)
        if has_reinsertion:
            return []

        warnings: list[str] = []
        for act in actions:
            act_norm = normalize_vi(act)
            if any(re.search(p, act_norm) for p in cls.ACTIVE_MAINTENANCE_PATTERNS):
                warnings.append(
                    f"Cảnh báo nhất quán đường truyền (duong truyen): Lịch sử ghi nhận đã ngưng hoặc rút, nhưng có đề xuất '{act[:80]}'."
                )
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
    except Exception:
        pass
    match = re.search(r"\{.*\}", text, flags=re.S)
    if not match:
        return None
    try:
        parsed = json.loads(match.group(0))
        return parsed if isinstance(parsed, dict) else None
    except Exception:
        return None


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
        self.retriever: BaseNursingRetriever = retriever or HybridRRFStrategy(
            self.repo,
            index_dir=index_dir,
            config=retrieval_config,
        )
        self.prompt_builder = prompt_builder or NursingPromptBuilder()
        self.llm = llm_gateway or NursingLLMGateway()

    def search(
        self,
        query: str,
        *,
        quy_trinh: str = "",
        top_k: int = 5,
        include_m1_support: bool = True,
        include_ocr_draft: bool = False,
    ) -> dict[str, Any]:
        """Truy xuat Hybrid (RapidFuzz50 -> BM25+FAISS -> RRF40 -> Top5 -> Lost-in-the-Middle)."""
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

        if safe_loai == "ban_giao_tua":
            can_thiep = [
                "Bàn giao tình trạng người bệnh và dấu hiệu sinh tồn hiện tại cho ca tiếp theo.",
                "Rà soát và bàn giao các y lệnh đang thực hiện hoặc tồn đọng (nếu có).",
            ]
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
                "phieu_so": "[ĐÃ CHE]",
                "so_vao_vien": "[ĐÃ CHE]",
            },
            "nguoi_benh": {
                "ho_ten": "[ĐÃ CHE]",
                "tuoi": "[ĐÃ CHE]",
                "gioi": gioi,
                "so_giuong": "[ĐÃ CHE]",
                "buong": "[ĐÃ CHE]",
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
                    "ky_ten": "[ĐÃ CHE]",
                    "lien_ket": lien_ket,
                }
            ],
        }

    def draft_care_note(
        self,
        *,
        user_query: str,
        mode: str = "phieu_cham_soc",
        current_note: str = "",
        history_entries: list[dict[str, Any]] | None = None,
        clinical_context: dict[str, Any] | None = None,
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
        ctx = clinical_context or {}
        effective_icd = icd10 or str(ctx.get("icd10") or ctx.get("confirmed_diagnosis") or "")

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

        # Che do phieu_cham_soc (Tang 2): parse + validate JSON Schema + Authority + IV consistency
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

            # Kiem tra tham quyen AUTONOMOUS vs ORDER_REQUIRED + nhat quan dung cu xam lan
            all_actions: list[str] = []
            for d in phieu_payload.get("dong") or []:
                if isinstance(d, dict):
                    acts = d.get("thuc_hien_y_lenh_cham_soc") or d.get("can_thiep") or []
                    if isinstance(acts, list):
                        all_actions.extend(str(a) for a in acts)
            for act in all_actions:
                auth = classify_intervention_authority(act)
                authority_flags.append({"action": act, **auth})
            warnings.extend(InvasiveDeviceConsistencyGuard.check_warnings(hist, current_note, all_actions))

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

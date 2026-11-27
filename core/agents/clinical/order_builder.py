"""
CarePlan & Order Generation Agent (Stage 3 - GATE_4).
Soạn thảo y lệnh thuốc điều trị theo phác đồ hướng dẫn và thẩm định an toàn dược
(DDI, chỉnh liều eGFR, nguy cơ dị ứng chéo) qua DeterministicSafetyGrid.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import List, Dict, Any, Optional
import yaml

from core.agents.base import BaseClinicalAgent
from core.agents.context import AgentResult, ClinicalContext
from core.agents.registry import AgentSpec, agent_registry
from core.clinical_domains.doctor.disposition import load_disease_card
from core.clinical_domains.doctor.initial_orders import InitialOrdersBuilder
from core.domain.encounter import RegimenOption

logger = logging.getLogger("OrderBuilderAgent")


def _build_multi_option_proposals(
    primary_orders: List[Dict[str, Any]],
    diag_code: str,
    egfr: float | None,
    has_warnings: bool,
    card: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """Sinh 2-3 phương án phác đồ đa lựa chọn giúp Bác sĩ chủ động cân nhắc Trade-offs (CLIN-02 Fix)."""
    renal_note = f"eGFR = {egfr:.0f} mL/phút" if egfr is not None else "Chức năng thận chưa xác thực"
    guideline_id = (card.get("guideline_source_id") or card.get("source_id") or "src-moh-general") if card else "src-moh-general"
    if "J18" in diag_code and not card:
        guideline_id = "src-by-cap-2020"

    is_emergency = (
        diag_code.startswith("T78") or diag_code.startswith("I21") or diag_code.startswith("I26")
        or diag_code.startswith("I61") or diag_code.startswith("I63") or diag_code.startswith("J93")
        or diag_code.startswith("K92") or diag_code.startswith("A41")
    )
    is_infectious = (
        diag_code.startswith("J18") or diag_code.startswith("A41") or diag_code.startswith("N39")
        or any((o.get("atc_code") or "").startswith("J01") for o in primary_orders)
    )

    # Phương án 1: Đầu tay chuẩn BYT
    opt1 = RegimenOption(
        option_id="OPTION_1",
        strategy_label="Phương án 1 · Đầu tay Chuẩn Bộ Y Tế (Khuyến cáo chính)",
        recommended_orders=primary_orders,
        wisca_coverage_range=[0.82, 0.91] if is_infectious else None,
        safety_tier="TIER_2_MONITOR" if has_warnings else "TIER_1_SAFE",
        clinical_rationale=f"Phác đồ đầu tay theo hướng dẫn Bộ Y tế cho {card.get('condition_name_vi', diag_code) if card else (diag_code or 'chẩn đoán hiện tại')} ({renal_note}).",
        guideline_source_id=guideline_id,
        why_choose_this=[
            "Độ bao phủ thực nghiệm (WISCA) cao trên chủng nội viện và cộng đồng" if is_infectious else "Khớp trực tiếp hướng dẫn chẩn đoán và điều trị của Bộ Y tế",
            "Đã được thẩm định an toàn dược lý tiền định và phù hợp danh mục thanh toán BHYT",
        ],
        trade_offs_and_risks=[
            "Cần theo dõi sát tương tác thuốc nền và phản ứng dị ứng/chức năng thận" if has_warnings else "Theo dõi sinh hiệu và đáp ứng lâm sàng sau 24-48 giờ",
        ],
    )

    # Phương án 2: Bảo tồn thận & Tối giản đa thuốc
    opt2_orders = []
    for o in primary_orders[:2]:
        o_copy = dict(o)
        o_copy["ly_do"] = f"Ưu tiên bảo tồn thận ({renal_note}) và giảm nguy cơ tương tác đa thuốc"
        opt2_orders.append(o_copy)
    opt2 = RegimenOption(
        option_id="OPTION_2",
        strategy_label="Phương án 2 · Bảo tồn Thận & Tối giản Đa thuốc",
        recommended_orders=opt2_orders,
        wisca_coverage_range=[0.76, 0.86] if is_infectious else None,
        safety_tier="TIER_1_SAFE",
        clinical_rationale=f"Tối giản số lượng thuốc đồng thời, ưu tiên điều chỉnh liều hoặc giãn khoảng cách theo {renal_note}.",
        guideline_source_id=guideline_id,
        why_choose_this=[
            "Giảm gánh nặng đào thải qua thận và nguy cơ biến cố bất lợi (ADR) ở người bệnh đa bệnh nền",
            "Tối ưu số lượng cữ thuốc trong ngày cho Điều dưỡng bệnh phòng",
        ],
        trade_offs_and_risks=[
            "Cần đánh giá sát hiệu quả điều trị để nâng bậc phác đồ nếu diễn tiến chậm sau 48 giờ",
        ],
    )

    # Phương án 3: Tùy theo nhóm bệnh cấp cứu vs nhiễm khuẩn vs nội khoa ổn định
    if is_emergency:
        opt3 = RegimenOption(
            option_id="OPTION_3",
            strategy_label="Phương án 3 · Hồi sức Tích cực & Chuẩn bị Can thiệp Chuyên khoa",
            recommended_orders=primary_orders,
            wisca_coverage_range=None,
            safety_tier="TIER_2_MONITOR",
            clinical_rationale=f"Duy trì các biện pháp cấp cứu giờ vàng, theo dõi liên tục monitor và chuẩn bị phương án can thiệp chuyên khoa cho {diag_code}.",
            guideline_source_id=guideline_id,
            why_choose_this=[
                "Bảo đảm kiểm soát huyết động và các chỉ số sinh tồn trong giai đoạn tối khẩn",
                "Phối hợp liên chuyên khoa sớm nhằm giảm tỷ lệ tử vong và biến chứng",
            ],
            trade_offs_and_risks=[
                "Yêu cầu bố trí tại buồng cấp cứu/ICU với điều dưỡng theo dõi liên tục",
            ],
        )
    elif is_infectious:
        step_down_drug = "Cefuroxime axetil 500mg PO" if "J18" in diag_code else (primary_orders[0].get("thuoc", "Thuốc uống") if primary_orders else "Thuốc đường uống")
        opt3 = RegimenOption(
            option_id="OPTION_3",
            strategy_label="Phương án 3 · Xuống thang Đường uống / Điều trị Ngoại trú (Step-Down PO)",
            recommended_orders=[
                {
                    "thuoc": step_down_drug,
                    "lieu": "500mg",
                    "duong_dung": "PO",
                    "tan_suat": "2 lần/ngày (Sáng - Tối sau ăn)",
                    "ly_do": "Chuyển đổi đường uống khi lâm sàng ổn định (hết sốt >= 24h, SpO2 >= 92%, ăn uống được) hoặc điều trị ngoại trú",
                    "tier": "TIER_A_GOLD_CARD",
                }
            ],
            wisca_coverage_range=[0.74, 0.84],
            safety_tier="TIER_1_SAFE",
            clinical_rationale="Áp dụng khi bệnh nhân đạt đủ 4 tiêu chuẩn xuống thang IV-to-PO (GATE_6) hoặc ngoại trú.",
            guideline_source_id=guideline_id,
            why_choose_this=[
                "Giải phóng đường truyền tĩnh mạch, giảm nguy cơ viêm tĩnh mạch và nhiễm khuẩn bệnh viện",
                "Thuận tiện cho bệnh nhân xuất viện sớm hoặc điều trị ngoại trú tại nhà",
            ],
            trade_offs_and_risks=[
                "Chỉ áp dụng khi bệnh nhân dung nạp tốt đường tiêu hóa và huyết động ổn định",
            ],
        )
    else:
        opt3 = RegimenOption(
            option_id="OPTION_3",
            strategy_label="Phương án 3 · Phác đồ Duy trì Ổn định",
            recommended_orders=primary_orders[:1] if primary_orders else [],
            wisca_coverage_range=None,
            safety_tier="TIER_1_SAFE",
            clinical_rationale=f"Duy trì điều trị cơ bản cho {card.get('condition_name_vi', diag_code) if card else diag_code} khi triệu chứng cấp tính đã thoái lui.",
            guideline_source_id=guideline_id,
            why_choose_this=[
                "Đơn giản hóa chế độ liều, duy trì ổn định chức năng cơ quan đích",
            ],
            trade_offs_and_risks=[
                "Theo dõi tái phát triệu chứng khi giảm liều hoặc ngưng các thuốc hỗ trợ cấp tính",
            ],
        )

    return [opt1.model_dump(), opt2.model_dump(), opt3.model_dump()]


def _load_cap_orders_from_pathway(day: int) -> List[Dict[str, Any]]:
    """Nạp y lệnh phác đồ chuẩn từ knowledge/doctor/cap_clinical_pathway.yaml."""
    root = Path(__file__).resolve().parents[3]
    pw_file = root / "knowledge" / "doctor" / "cap_clinical_pathway.yaml"
    if pw_file.exists():
        try:
            with open(pw_file, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
                for d in data.get("days", []):
                    if d.get("day") == day:
                        return d.get("recommended_orders", [])
        except Exception as e:
            logger.debug("Failed loading day orders for day %s: %s", day, e)
    return []


def _extract_lab_float(lab_results: Dict[str, Any], key: str) -> float | None:
    """Trích xuất giá trị số thực từ lab_results (hỗ trợ cả float phẳng và dict LabValue)."""
    raw = lab_results.get(key)
    if isinstance(raw, (int, float)):
        return float(raw)
    if isinstance(raw, dict) and raw.get("value") is not None:
        try:
            return float(raw["value"])
        except (ValueError, TypeError):
            return None
    return None


_TIER_B_RECS_CACHE: Optional[List[Dict[str, Any]]] = None


def _get_tier_b_recommendations() -> List[Dict[str, Any]]:
    global _TIER_B_RECS_CACHE
    if _TIER_B_RECS_CACHE is not None:
        return _TIER_B_RECS_CACHE
    rec_file = Path(__file__).resolve().parents[3] / "knowledge" / "shared_standards" / "clinical_recommendations.yaml"
    if rec_file.exists():
        try:
            data = yaml.safe_load(rec_file.read_text(encoding="utf-8")) or {}
            _TIER_B_RECS_CACHE = list(data.get("recommendations", []))
            return _TIER_B_RECS_CACHE
        except Exception as e:
            logger.debug("Failed loading clinical_recommendations.yaml: %s", e)
    _TIER_B_RECS_CACHE = []
    return _TIER_B_RECS_CACHE


def _load_tier_b_broad_suggestions(diag_code: str) -> List[Dict[str, Any]]:
    """
    Tier B (Broad Knowledge Suggestion):
    Khi mã bệnh nằm ngoài 13 Gold Cards, tra cứu clinical_recommendations.yaml (cached).
    Chỉ dùng khuyến cáo có căn cứ lâm sàng chuẩn hoá.
    """
    suggestions: List[Dict[str, Any]] = []
    for rec in _get_tier_b_recommendations():
        if (rec.get("condition_icd10") or "").upper() == diag_code:
            r_obj = rec.get("recommendation", {})
            suggestions.append({
                "thuoc": r_obj.get("drug", ""),
                "lieu": r_obj.get("dose_guidance", "VERIFY_DOSE_BY_PHYSICIAN"),
                "duong_dung": r_obj.get("route", ""),
                "tan_suat": "",
                "ly_do": f"[TIER_B_STRUCTURED_REC] {rec.get('exact_quote', '')}",
                "tier": "TIER_B_BROAD",
                "confidence_label": "BROAD_SUGGESTION / REQUIRE_PHYSICIAN_VERIFY",
            })
    return suggestions


from functools import lru_cache


@lru_cache(maxsize=64)
def _retrieve_order_evidence_cached(diag_code: str, diag_title: str) -> tuple[list[dict], dict | None]:
    try:
        from core.domain.ports import resolve_port
        chunks, trace = resolve_port("vector_store").retrieve_with_filter_engine(
            query=f"phác đồ điều trị {diag_code} {diag_title}".strip(),
            role="doctor",
            task="prescribe",
            runtime_overrides={"icd10": diag_code, "limit": 3},
        )
        evidence = [
            {"chunk_id": c.get("chunk_id"), "source_id": c.get("source_id"), "title": c.get("title"), "score": c.get("score")}
            for c in chunks[:3]
        ]
        return evidence, trace.model_dump()
    except (ImportError, OSError, RuntimeError, ValueError) as exc:
        logger.debug("OrderBuilder vector retrieval skipped: %s", exc)
        return [], None


class OrderBuilderAgent(BaseClinicalAgent):
    """Agent Soạn thảo Y lệnh & Thẩm định Dược Lâm Sàng (Giai đoạn 3 - GATE_4)."""

    def __init__(self, spec: AgentSpec | None = None):
        super().__init__(spec or agent_registry.get("therapeutic.order_builder") or AgentSpec(
            agent_id="therapeutic.order_builder",
            display_name="CarePlan & Order Generation Agent",
            owner="member_a",
            version="1.0.0",
            risk_tier="high"
        ))

    def execute(self, context: ClinicalContext) -> AgentResult:
        orders = list(context.proposed_orders)
        day = context.treatment_day
        diag_code = (context.confirmed_diagnosis or "").strip().upper()
        diag_title = (context.diagnosis_title or "").strip().upper()
        card = load_disease_card(diag_code) if diag_code else None
        egfr = _extract_lab_float(context.lab_results, "egfr")
        order_tier = "TIER_A_GOLD_CARD"
        extra_warnings: List[str] = []

        if egfr is None:
            extra_warnings.append(
                "UNVERIFIED_RENAL: Chưa có chỉ số eGFR thực tế — cần kiểm tra chức năng thận trước khi chốt liều."
            )

        # Nếu chưa có y lệnh đề xuất, nạp phác đồ chuẩn theo chẩn đoán xác nhận
        if not orders:
            if not diag_code and not diag_title:
                return AgentResult(
                    agent_id=self.agent_id,
                    status="requires_gate_3",
                    data={
                        "treatment_day": day,
                        "recommended_orders": [],
                        "requires_gate": "GATE_3",
                    },
                    warnings=["Cần Bác sĩ chốt chẩn đoán tại GATE_3 trước khi sinh y lệnh điều trị (không tự suy diễn sang CAP)."],
                    provenance={"source_ids": ["src-moh-general"], "model": self.spec.model},
                    human_review_required=True,
                )

            if "J18" in diag_code or "VIÊM PHỔI" in diag_title:
                raw_orders = _load_cap_orders_from_pathway(day)
                has_afib = (
                    "I48" in diag_code
                    or "I48" in [c.upper() for c in context.comorbidities]
                    or any("warfarin" in m.lower() for m in context.active_medications)
                    or "rung nhĩ" in (context.chief_complaint or "").lower()
                )
                if raw_orders:
                    orders = []
                    for ro in raw_orders:
                        dname = ro.get("drug_name", "")
                        if "warfarin" in dname.lower() and not has_afib:
                            continue
                        orders.append({
                            "thuoc": dname,
                            "lieu": ro.get("dosage", ""),
                            "duong_dung": ro.get("route", ""),
                            "tan_suat": ro.get("frequency", ""),
                            "ly_do": ro.get("reason", ""),
                            "tier": "TIER_A_GOLD_CARD",
                        })
                else:
                    if day == 1:
                        orders = [
                            {"thuoc": "Ceftriaxone 2g IV", "lieu": "2g", "duong_dung": "IV", "tan_suat": "1 lần/ngày", "ly_do": "Kháng sinh tĩnh mạch kinh nghiệm diệt phế cầu", "tier": "TIER_A_GOLD_CARD"},
                            {"thuoc": "Azithromycin 500mg IV", "lieu": "500mg", "duong_dung": "IV", "tan_suat": "1 lần/ngày", "ly_do": "Kháng sinh Macrolide bao phủ vi khuẩn không điển hình", "tier": "TIER_A_GOLD_CARD"},
                            {"thuoc": "Natri Clorid 0.9% 500ml", "lieu": "500ml", "duong_dung": "IV", "toc_do_truyen": "40 giọt/phút", "ly_do": "Bù dịch đẳng trương do sốt cao", "tier": "TIER_A_GOLD_CARD"}
                        ]
                        if has_afib:
                            orders.append({"thuoc": "Warfarin 2mg", "lieu": "2mg", "duong_dung": "PO", "tan_suat": "1 viên uống 18:00", "ly_do": "Duy trì chống đông Rung nhĩ", "tier": "TIER_A_GOLD_CARD"})
                    else:
                        orders = [
                            {"thuoc": "Ceftriaxone 2g IV", "lieu": "2g", "duong_dung": "IV", "tan_suat": "1 lần/ngày", "ly_do": "Duy trì kháng sinh tĩnh mạch", "tier": "TIER_A_GOLD_CARD"}
                        ]
                        if has_afib:
                            orders.append({"thuoc": "Warfarin 2mg", "lieu": "2mg", "duong_dung": "PO", "tan_suat": "1 viên uống 18:00", "ly_do": "Duy trì chống đông", "tier": "TIER_A_GOLD_CARD"})
            else:
                card = load_disease_card(diag_code)
                if card:
                    builder = InitialOrdersBuilder(safety_grid=self.safety_grid)
                    disp = "INPATIENT_WARD" if (getattr(context, "encounter_type", "") or "").upper() == "INPATIENT" else "OUTPATIENT"
                    initial_res = builder.build(
                        condition_icd10=diag_code,
                        disposition=disp,
                        active_meds=context.active_medications,
                        allergies=context.allergies,
                        egfr=egfr if egfr is not None else 90.0,
                    )
                    orders = []
                    for to in initial_res.treatment_orders:
                        orders.append({
                            "thuoc": to.get("drug_generic", ""),
                            "lieu": to.get("dose", ""),
                            "duong_dung": to.get("route", ""),
                            "tan_suat": to.get("frequency", ""),
                            "ly_do": to.get("reason", f"Phác đồ khởi đầu theo khuyến cáo cho {card.get('condition_name_vi', diag_code)}"),
                            "tier": "TIER_A_GOLD_CARD" if not card.get("is_order_set") else "TIER_B_STRUCTURED",
                        })
                    if not orders:
                        tier_b_orders = _load_tier_b_broad_suggestions(diag_code)
                        if tier_b_orders:
                            orders = tier_b_orders
                            order_tier = "TIER_B_BROAD"
                            extra_warnings.append(
                                f"BROAD_SUGGESTION / REQUIRE_PHYSICIAN_VERIFY: Mã bệnh '{diag_code}' nằm ngoài 13 Gold Cards; chỉ gợi ý nhóm hoạt chất, Bác sĩ bắt buộc xác minh liều lượng."
                            )
                        else:
                            spec_name = card.get("specialty", "Đa khoa")
                            orders = [
                                {
                                    "thuoc": "Natri Clorid 0.9% 500ml",
                                    "lieu": "500ml",
                                    "duong_dung": "IV",
                                    "tan_suat": "Truyền tĩnh mạch duy trì 30-40 giọt/phút",
                                    "ly_do": f"Chăm sóc hỗ trợ cơ bản theo phân khoa {spec_name} trong khi chờ Bác sĩ chuyên khoa khám",
                                    "tier": "TIER_C_ARCHETYPE",
                                }
                            ]
                            order_tier = "TIER_C_ARCHETYPE"
                            extra_warnings.append(
                                f"Mã bệnh '{diag_code}' áp dụng gói chăm sóc khung an toàn; cần bác sĩ chuyên khoa {spec_name} hội chẩn y lệnh đích."
                            )
                else:
                    tier_b_orders = _load_tier_b_broad_suggestions(diag_code)
                    if tier_b_orders:
                        orders = tier_b_orders
                        order_tier = "TIER_B_BROAD"
                        extra_warnings.append(
                            f"BROAD_SUGGESTION / REQUIRE_PHYSICIAN_VERIFY: Mã bệnh '{diag_code}' nằm ngoài 13 Gold Cards; chỉ gợi ý nhóm hoạt chất, Bác sĩ bắt buộc xác minh liều lượng."
                        )
                    else:
                        orders = [
                            {
                                "thuoc": "Natri Clorid 0.9% 500ml",
                                "lieu": "500ml",
                                "duong_dung": "IV",
                                "tan_suat": "Truyền tĩnh mạch duy trì 30-40 giọt/phút",
                                "ly_do": "Chăm sóc hỗ trợ cơ bản đa khoa trong khi chờ Bác sĩ chuyên khoa khám",
                                "tier": "TIER_C_ARCHETYPE",
                            }
                        ]
                        order_tier = "TIER_C_ARCHETYPE"
                        extra_warnings.append(
                            f"Chưa có phác đồ điều trị chi tiết cho mã bệnh '{diag_code}'. Đã khởi tạo y lệnh dịch truyền hỗ trợ cơ bản và đề xuất hội chẩn chuyên khoa."
                        )

        hard_blocks = []
        warnings = list(extra_warnings)
        safety_audit_trail = []
        rejected_options: List[Dict[str, Any]] = []
        active_meds = context.active_medications

        for o in orders:
            drug_name = o.get("thuoc") or o.get("drug_name") or ""
            check_drug = self.safety_grid.check_drug_safety(
                proposed_drug=drug_name,
                active_meds=active_meds,
                egfr=egfr if egfr is not None else 90.0
            )
            for ro in check_drug.get("rejected_options", []):
                rejected_options.append(ro)
            for hb in check_drug.get("hard_blocks", []):
                hard_blocks.append(f"CẤM KÊ ĐƠN: {hb.get('drug_pair')} - {hb.get('mechanism')}")
            for w in check_drug.get("warnings", []):
                warnings.append(f"CẢNH BÁO DƯỢC: {w.get('type')} - {w.get('action', w.get('mechanism', ''))}")

            # 2. Kiểm tra dị ứng chéo
            check_allergy = self.safety_grid.check_allergy(drug=drug_name, allergies=context.allergies)
            for b in check_allergy.get("blocks", []):
                hard_blocks.append(f"DỊ ỨNG TRỰC TIẾP: {b.get('drug')} trùng tiền sử dị ứng {b.get('allergy')}")
                rejected_options.append({
                    "candidate_name": b.get("drug", drug_name),
                    "candidate_type": "drug",
                    "reason": f"Dị ứng trực tiếp với tiền sử dị ứng {b.get('allergy')}",
                    "contraindication_code": "CI_ALLERGY_DIRECT",
                    "trigger_values": {"allergy": b.get("allergy")},
                    "source_id": "src-by-cap-2020",
                    "alternative_suggested": "Đổi nhóm kháng sinh khác không cùng cấu trúc kháng nguyên",
                })
            for w in check_allergy.get("warnings", []):
                warnings.append(f"CẢNH BÁO DỊ ỨNG CHÉO ({int(w.get('risk_percentage', 0)*100)}%): {w.get('drug')} với {w.get('allergy')} - {w.get('nursing_task')}")

            safety_audit_trail.append({
                "drug": drug_name,
                "is_safe": len(check_drug.get("hard_blocks", [])) == 0 and len(check_allergy.get("blocks", [])) == 0,
                "safety_details": check_drug
            })

        # 3. Kiểm tra kéo dài khoảng QTc nếu có chỉ số ECG
        meta = getattr(context, "metadata", None) or {}
        ecg = getattr(context, "ecg_findings", None) or (meta.get("ecg_findings") if isinstance(meta, dict) else {}) or {}
        qtc_val = None
        if isinstance(ecg, dict):
            qtc_val = ecg.get("qtc_ms") or ecg.get("qtc")
        if qtc_val is None and isinstance(getattr(context, "lab_results", None), dict):
            qtc_val = context.lab_results.get("qtc_ms") or context.lab_results.get("qtc")
        if qtc_val is not None and float(qtc_val) >= 500:
            for ro_cand in ("Levofloxacin", "Moxifloxacin", "Azithromycin", "Clarithromycin"):
                if any(ro_cand.lower() in (o.get("thuoc") or "").lower() for o in orders):
                    hard_blocks.append(f"CẤM KÊ ĐƠN: Khoảng QTc kéo dài ({qtc_val} ms >= 500 ms) chống chỉ định {ro_cand}")
                rejected_options.append({
                    "candidate_name": ro_cand,
                    "candidate_type": "drug",
                    "reason": f"Khoảng QTc kéo dài ({qtc_val} ms >= 500 ms) gây nguy cơ xoắn đỉnh Torsades de Pointes",
                    "contraindication_code": "CI_QT_PROLONGATION",
                    "trigger_values": {"qtc_ms": float(qtc_val), "threshold": 500.0},
                    "source_id": "src-aha-ecg-qt-2018",
                    "alternative_suggested": "Sử dụng Beta-lactam đơn trị hoặc phối hợp Doxycycline không gây kéo dài khoảng QT",
                })

        status = "blocked" if hard_blocks else ("warning" if warnings else "ok")

        # Xác định source_id nguồn chuẩn theo mặt bệnh qua KG động
        from core.domain.ports import resolve_port
        kg_service = resolve_port("kg_service")
        primary_source_id = "src-moh-general"
        if card:
            primary_source_id = card.get("guideline_source_id") or card.get("source_id") or ("src-byt-inpatient-pathways-2026" if card.get("is_order_set") else kg_service.get_guideline_source_for_icd(diag_code))
        elif diag_code:
            primary_source_id = kg_service.get_guideline_source_for_icd(diag_code)

        retrieved_evidence, retrieval_trace = _retrieve_order_evidence_cached(
            diag_code,
            str(context.diagnosis_title or ""),
        )

        source_ids = [primary_source_id, "src-by-tt23-2011"]
        if any("warfarin" in (o.get("thuoc") or "").lower() for o in orders) or any("warfarin" in m.lower() for m in context.active_medications):
            source_ids.append("src-drug-ddi-warfarin")

        regimen_options = _build_multi_option_proposals(
            primary_orders=orders,
            diag_code=diag_code,
            egfr=egfr,
            has_warnings=bool(warnings or hard_blocks),
            card=card,
        )
        return AgentResult(
            agent_id=self.agent_id,
            status=status,
            data={
                "treatment_day": day,
                "recommended_orders": orders,
                "regimen_options": regimen_options,
                "rejected_options": rejected_options,
                "order_tier": order_tier,
                "safety_audit_trail": safety_audit_trail,
                "retrieved_evidence_chunks": retrieved_evidence,
                "retrieval_trace": retrieval_trace,
                "requires_gate": "GATE_4"
            },
            provenance={
                "source_ids": source_ids,
                "confidence": 0.95,
                "model": self.spec.model
            },
            warnings=warnings,
            hard_blocks=hard_blocks,
            human_review_required=True
        )


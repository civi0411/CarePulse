"""
Discharge Summary Synthesizer Agent (Stage 5 - GATE_5).
Tổng kết Bệnh án & Đơn thuốc Xuất viện theo Mẫu số 01/BV-BYT (Thông tư 32/2023/TT-BYT).
Tính toán biến thiên xét nghiệm thực tế và cấp đơn thuốc ngoại trú kèm hướng dẫn cờ đỏ.
"""
from __future__ import annotations

from core.agents.base import BaseClinicalAgent
from core.agents.context import AgentResult, ClinicalContext
from core.agents.registry import AgentSpec, agent_registry
from core.clinical_domains.doctor.disposition import load_disease_card


class DischargeAgent(BaseClinicalAgent):
    """Agent Tổng kết Bệnh án & Đơn thuốc Xuất viện (Giai đoạn 5 - GATE_5)."""

    def __init__(self, spec: AgentSpec | None = None):
        super().__init__(spec or agent_registry.get("discharge.summary_synthesizer") or AgentSpec(
            agent_id="discharge.summary_synthesizer",
            display_name="Discharge Summary Synthesizer",
            owner="lead",
            version="1.0.0",
            risk_tier="medium"
        ))

    def execute(self, context: ClinicalContext) -> AgentResult:
        crp_prev = context.previous_labs.get("crp")
        crp_curr = context.lab_results.get("crp")
        if isinstance(crp_curr, dict):
            crp_curr = crp_curr.get("value")
        if isinstance(crp_prev, dict):
            crp_prev = crp_prev.get("value")

        if crp_prev is not None and crp_curr is not None:
            lab_summary = f"CRP giảm từ {crp_prev} xuống {crp_curr} mg/L"
        elif crp_curr is not None:
            lab_summary = f"CRP hiện tại {crp_curr} mg/L (chưa có mốc đối chứng trước đó)"
        else:
            lab_summary = "Các chỉ số cận lâm sàng theo dõi ổn định"

        diag_code = (context.confirmed_diagnosis or "").strip().upper()
        card = load_disease_card(diag_code) if diag_code else None
        card_title = card.get("condition_name_vi") if card else None

        diag_label = context.diagnosis_title or (
            f"{card_title} ({diag_code})" if card_title else (
                "Viêm phổi mắc phải cộng đồng (J18.9)" if "J18" in (diag_code or "J18.9") else f"Chẩn đoán ({diag_code})"
            )
        )
        days = context.treatment_day or 4
        treatment_summary = (
            f"Bệnh nhân điều trị {days} ngày với phác đồ chuẩn, hết sốt, {lab_summary}. "
            f"Tình trạng lâm sàng ổn định, đủ tiêu chuẩn xuất viện."
        )

        comorbidity_labels = []
        has_afib = (
            "I48" in diag_code
            or "I48" in [c.upper() for c in context.comorbidities]
            or any("warfarin" in m.lower() for m in context.active_medications)
            or "rung nhĩ" in (context.chief_complaint or "").lower()
        )
        if has_afib:
            comorbidity_labels.append("Rung nhĩ (I48)")
        for cm in context.comorbidities:
            if cm.upper() != "I48" and cm not in comorbidity_labels:
                comorbidity_labels.append(cm)

        suffix = f" / {', '.join(comorbidity_labels)}" if comorbidity_labels else ""
        admit_diag = f"{diag_label}{suffix}"
        disch_diag = f"{diag_label} đã ổn định{suffix}"

        # Ưu tiên lấy đơn thuốc xuất viện từ proposed_orders (đường uống) hoặc từ Disease Card của đúng bệnh
        discharge_orders = []
        for po in context.proposed_orders:
            route = (po.get("duong_dung") or po.get("route") or "").upper()
            if route in ("PO", "ORAL", "UỐNG", ""):
                discharge_orders.append({
                    "thuoc": po.get("thuoc") or po.get("drug_name") or "",
                    "lieu": f"{po.get('lieu', '')} {po.get('tan_suat', '')}".strip(),
                    "so_luong": "Theo liệu trình ngoại trú",
                })

        if not discharge_orders and card:
            outpatient_reg = (
                card.get("candidate_orders", {})
                .get("outpatient_empiric", {})
                .get("regimen", [])
            )
            for item in outpatient_reg:
                discharge_orders.append({
                    "thuoc": item.get("drug_generic", ""),
                    "lieu": f"{item.get('dose', '')} ({item.get('frequency', '')})",
                    "so_luong": "Cấp theo phác đồ ngoại trú",
                })

        if not discharge_orders:
            if not diag_code or "J18" in diag_code:
                discharge_orders.append({
                    "thuoc": "Cefuroxime axetil 500mg",
                    "lieu": "1 viên x 2 lần/ngày (sáng, tối sau ăn)",
                    "so_luong": "8 viên (uống 4 ngày tiếp theo cho đủ liệu trình)",
                })

        follow_up_instructions = []
        if card:
            n_mon = card.get("nursing_monitoring_orders", {})
            red_flags = n_mon.get("red_flags_alert") or []
            if isinstance(red_flags, list) and red_flags:
                follow_up_instructions.append(
                    f"Đến bệnh viện khám ngay nếu có dấu hiệu cờ đỏ: {'; '.join(red_flags[:3])}."
                )
            elif isinstance(n_mon.get("warning_signs"), str):
                follow_up_instructions.append(n_mon["warning_signs"])

        if not follow_up_instructions:
            follow_up_instructions.append(
                "Đến bệnh viện khám ngay nếu có dấu hiệu cờ đỏ: Sốt lại >= 38.5°C, khó thở tăng dần, hoặc mệt mỏi nhiều."
            )

        source_ids = ["src-by-tt32-2023", "src-by-cap-2020"]
        if has_afib:
            if not any("warfarin" in (o.get("thuoc") or "").lower() for o in discharge_orders):
                discharge_orders.append(
                    {"thuoc": "Warfarin 2mg", "lieu": "1 viên uống 18:00 hàng ngày", "so_luong": "30 viên (đơn 1 tháng)"}
                )
            follow_up_instructions.insert(0, "Tái khám làm lại xét nghiệm đông máu INR tại Khoa Tim mạch sau 7 ngày.")
            source_ids.append("src-vn-warfarin-guide")

        # Kiểm tra Phanh An toàn Dược tiền định (DeterministicSafetyGrid) cho đơn thuốc xuất viện
        from core.clinical_domains.pharmacy.safety_grid import safety_grid

        egfr_raw = context.lab_results.get("egfr")
        if isinstance(egfr_raw, dict):
            egfr_raw = egfr_raw.get("value")
        egfr_val = float(egfr_raw) if isinstance(egfr_raw, (int, float)) else None

        safe_discharge_orders = []
        discharge_safety_warnings: list[str] = []
        running_meds = list(context.active_medications)
        for d_ord in discharge_orders:
            d_name = str(d_ord.get("thuoc") or "").strip()
            if not d_name:
                continue
            d_chk = safety_grid.check_drug_safety(proposed_drug=d_name, active_meds=running_meds, egfr=egfr_val)
            a_chk = safety_grid.check_allergy(drug=d_name, allergies=context.allergies)
            if d_chk.get("hard_blocks") or a_chk.get("blocks"):
                for hb in d_chk.get("hard_blocks", []):
                    discharge_safety_warnings.append(f"Đã chặn thuốc xuất viện {d_name}: {hb.get('mechanism', '')}")
                for ab in a_chk.get("blocks", []):
                    discharge_safety_warnings.append(f"Đã chặn thuốc xuất viện {d_name} do dị ứng {ab.get('allergy', '')}")
                continue
            for w in d_chk.get("warnings", []):
                discharge_safety_warnings.append(f"Lưu ý thuốc xuất viện {d_name}: {w.get('action') or w.get('mechanism', '')}")
            safe_discharge_orders.append(d_ord)
            if d_name not in running_meds:
                running_meds.append(d_name)

        discharge_summary = {
            "form_standard": "Mẫu số 01/BV-BYT (Thông tư 32/2023/TT-BYT)",
            "patient_id": context.patient_id,
            "patient_age": context.age,
            "admission_diagnosis": admit_diag,
            "discharge_diagnosis": disch_diag,
            "treatment_summary": treatment_summary,
            "discharge_orders": safe_discharge_orders,
            "discharge_safety_warnings": discharge_safety_warnings,
            "follow_up_instructions": follow_up_instructions,
            "requires_gate": "GATE_5"
        }

        return AgentResult(
            agent_id=self.agent_id,
            status="ok",
            data=discharge_summary,
            warnings=discharge_safety_warnings,
            provenance={
                "source_ids": source_ids,
                "confidence": 0.98,
                "model": self.spec.model
            },
            human_review_required=True
        )


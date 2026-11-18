"""
Nursing Planner Agent (GATE_6).
Lập kế hoạch chăm sóc và lịch trình điều dưỡng theo giờ.
"""
from typing import Optional

from core.agents.base import BaseClinicalAgent
from core.agents.context import AgentResult, ClinicalContext
from core.agents.registry import AgentSpec, agent_registry
from core.clinical_domains.nursing.order_checker import NurseOrderChecker


class NursingPlannerAgent(BaseClinicalAgent):
    """Agent Lập Kế hoạch Chăm sóc & Lịch Trình Điều Dưỡng (Giai đoạn 3-4 - GATE_6)."""

    def __init__(self, spec: Optional[AgentSpec] = None):
        super().__init__(spec or agent_registry.get("therapeutic.nursing_planner") or AgentSpec(
            agent_id="therapeutic.nursing_planner",
            display_name="Hourly Nursing Schedule Agent",
            owner="member_b",
            version="1.0.0",
            risk_tier="medium"
        ))
        self.nurse_checker = NurseOrderChecker()

    def execute(self, context: ClinicalContext) -> AgentResult:
        orders = context.proposed_orders
        all_warnings = []
        checked_orders = []

        # 1. Thẩm định an toàn dùng thuốc đầu giường theo 11 tiêu chí TT 23/2011 & ISMP High-Alert
        for order in orders:
            order_warns = self.nurse_checker.check_order(order)
            checked_orders.append({
                "order": order,
                "verification_warnings": order_warns,
                "requires_double_check": any(w.get("nhom") == "thuoc_nguy_co_cao" for w in order_warns)
            })
            for w in order_warns:
                all_warnings.append(f"[{w.get('nhom')}] {order.get('thuoc', '')}: {w.get('noi_dung')}")

        # 2. Truy xuất Kế hoạch Chăm sóc NANDA-NIC-NOC từ CP03 Database
        from core.clinical_domains.nursing.care_plan_kb import care_plan_kb
        diag_code = (context.confirmed_diagnosis or "").upper()
        qt_id = "qt01"  # Mặc định hô hấp / COPD / CAP
        if "I50" in diag_code or "I21" in diag_code or "TIM" in (context.diagnosis_title or "").upper():
            qt_id = "qt03"
        elif "I25" in diag_code or "CAN THIEP" in (context.diagnosis_title or "").upper():
            qt_id = "qt04"

        proc_data = care_plan_kb.load_procedure(qt_id)
        selected_nanda_diag = "00031 - Làm sạch đường thở không hiệu quả liên quan đến tăng tiết đờm nhầy"
        cp03_diagnoses = []
        if proc_data:
            for cd in proc_data.get("chan_doan", []):
                cp03_diagnoses.append({
                    "id": cd["id"],
                    "ma_nanda": cd.get("ma_nanda"),
                    "ten_chan_doan": cd.get("ten_chan_doan"),
                    "lien_quan": cd.get("lien_quan"),
                    "trang": cd.get("trang"),
                    "tai_lieu": cd.get("tai_lieu")
                })
            if proc_data.get("chan_doan"):
                first_cd = proc_data["chan_doan"][0]
                selected_nanda_diag = f"{first_cd.get('ma_nanda', 'NANDA')} - {first_cd.get('ten_chan_doan')}"

        # 3. Sinh lịch trình thực hiện task điều dưỡng theo giờ (Phân định AUTONOMOUS vs ORDER_REQUIRED)
        hourly_schedule = [
            {
                "time": "08:00",
                "task": "Đo dấu hiệu sinh tồn (Mạch, Nhiệt độ, Huyết áp, SpO2, Nhịp thở)",
                "authority": "autonomous",
                "procedure_code": "GL-KSNK-02",
                "provenance": {"source": "sach_nanda_nic_noc", "page": "2"}
            }
        ]

        # Lên lịch cho từng thuốc trong y lệnh thực tế
        for idx, o in enumerate(orders):
            med_name = o.get("thuoc") or o.get("drug_name") or ""
            route = (o.get("duong_dung") or o.get("route") or "PO").upper()
            if not med_name:
                continue

            if "IV" in route or "tiêm" in med_name.lower():
                hourly_schedule.append({
                    "time": "08:15" if idx == 0 else f"08:{15 + idx * 10}",
                    "task": f"Thực hiện thuốc: Tiêm truyền tĩnh mạch {med_name} (Kiểm tra 5 Đúng)",
                    "authority": "order_required",
                    "double_check": False,
                    "provenance": {"source": "QĐ 4815/QĐ-BYT", "page": "12"}
                })
            elif "PO" in route or "uống" in med_name.lower():
                is_high_risk = "warfarin" in med_name.lower() or "insulin" in med_name.lower()
                hourly_schedule.append({
                    "time": "18:00",
                    "task": f"Phát thuốc {med_name} (THUỐC NGUY CƠ CAO - Double check 2 điều dưỡng)" if is_high_risk else f"Phát thuốc {med_name}",
                    "authority": "order_required",
                    "double_check": is_high_risk,
                    "provenance": {"source": "TT 23/2011/TT-BYT & ISMP High-Alert" if is_high_risk else "QĐ 4815/QĐ-BYT"}
                })

        # Nếu có đơn thuốc và tiền sử dị ứng, thêm task theo dõi phản ứng
        if context.allergies:
            hourly_schedule.append({
                "time": "08:45",
                "task": f"Theo dõi phản ứng dị ứng sau truyền thuốc 30 phút (tiền sử dị ứng: {', '.join(context.allergies)})",
                "authority": "autonomous",
                "procedure_code": "GL-DD-04",
                "provenance": {"source": "pharmacist_allergy_grid"}
            })

        hourly_schedule.extend([
            {
                "time": "09:30",
                "task": "Hướng dẫn người bệnh ho khạc đờm, hít sâu thở chậm và vỗ rung lồng ngực (NIC 3390)",
                "authority": "autonomous",
                "nanda_code": "00031",
                "nic_code": "3390",
                "provenance": {"source": "sach_nanda_nic_noc", "page": "2", "procedure": "qt01"}
            },
            {
                "time": "12:00",
                "task": "Đo lại SpO2 và thân nhiệt giữa ngày",
                "authority": "autonomous",
                "provenance": {"source": "GL-KSNK-02"}
            }
        ])

        has_warfarin = any("warfarin" in (o.get("thuoc") or "").lower() for o in orders) or \
                       any("warfarin" in m.lower() for m in context.active_medications)
        if has_warfarin:
            hourly_schedule.append({
                "time": "20:00",
                "task": "Đánh giá dấu hiệu xuất huyết dưới da, chảy máu chân răng và xuất huyết niêm mạc (NANDA 00206)",
                "authority": "autonomous",
                "nanda_code": "00206",
                "provenance": {"source": "sach_nanda_nic_noc", "page": "74", "procedure": "qt03"}
            })

        return AgentResult(
            agent_id=self.agent_id,
            status="warning" if all_warnings else "ok",
            data={
                "verified_orders": checked_orders,
                "hourly_timeline": hourly_schedule,
                "nanda_diagnosis": selected_nanda_diag,
                "cp03_procedure": proc_data.get("quy_trinh") if proc_data else None,
                "cp03_available_diagnoses": cp03_diagnoses,
                "requires_gate": "GATE_6"
            },
            provenance={
                "source_ids": ["sach_nanda_nic_noc", "src-by-tt23-2011", "ismp_high_alert"],
                "confidence": 0.95,
                "model": self.spec.model
            },
            warnings=all_warnings,
            human_review_required=True
        )

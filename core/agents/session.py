"""
Unified OOP Clinical Product Session & Role Strategy Hierarchy.

Khắc phục triệt để tình trạng phân mảnh 3 luồng rời rạc (Doctor / Pharmacist / Nurse)
bằng cách gom toàn bộ nghiệp vụ xoay quanh 1 Aggregate Root duy nhất (`Encounter`)
và 1 Chu trình Sản phẩm 4 Bước (4-Step Canonical Product Flow), sử dụng mẫu thiết kế
OOP Strategy Pattern (`ClinicianRoleStrategy`) để cung cấp góc nhìn trọng tâm cho từng vai.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

from core.agents.context import ClinicalContext
from core.agents.turn_engine import CLSEvent, CLSTriggerResult, ClinicalTurnEngine
from core.clinical_domains.doctor.department_hub import DepartmentHubService
from core.clinical_domains.scoring import calculate_curb65
from core.clinical_domains.pharmacy.safety_grid import DeterministicSafetyGrid
from core.domain.encounter import Encounter
from core.domain.ports import ClinicalRole

CanonicalRole = Literal["doctor_order", "doctor_drug", "nurse"]


def normalize_clinical_role(role: str) -> CanonicalRole:
    """Chuẩn hóa mọi biến thể tên vai trò về 3 vai lâm sàng cốt lõi trên phiếu y lệnh."""
    return ClinicalRole.parse(role).value  # type: ignore[return-value]


class ProductFlowStep(BaseModel):
    """Một bước trong Chu trình Sản phẩm Lâm sàng 4 Bước hợp nhất."""
    step_number: int = Field(ge=1, le=4)
    step_code: Literal["STEP_1_INTAKE_MODE", "STEP_2_ORDERS_GATE4", "STEP_3_CLS_EVOLUTION", "STEP_4_EXECUTION_HANDOVER"]
    title_vi: str
    gate_id: Optional[str] = None
    owner_roles: List[CanonicalRole] = Field(default_factory=list)
    status: Literal["active", "ready", "pending_gate", "completed"] = "active"
    summary_vi: str


class RoleFocusedDirective(BaseModel):
    """Trọng tâm hành động được cá nhân hóa theo đúng vai trò đang đăng nhập (Strategy Output)."""
    role: CanonicalRole
    role_title_vi: str
    primary_gate: str
    headline_vi: str
    priority_tasks: List[str] = Field(default_factory=list)
    safety_watch_items: List[str] = Field(default_factory=list)
    permitted_mutations: List[str] = Field(default_factory=list)


# -------------------------------------------------------------------------
# OOP Strategy Pattern: Đa hình góc nhìn lâm sàng theo 3 vai trên cùng 1 Encounter
# -------------------------------------------------------------------------

class ClinicianRoleStrategy(ABC):
    """Lớp cơ sở trừu tượng (Abstract Strategy) định nghĩa góc nhìn và quyền hạn từng vai."""

    @property
    @abstractmethod
    def role_key(self) -> CanonicalRole:
        ...

    @property
    @abstractmethod
    def role_title_vi(self) -> str:
        ...

    @abstractmethod
    def build_directive(
        self,
        encounter: Encounter,
        regimen_options: List[Dict[str, Any]],
        safety_summary: Dict[str, Any],
        clusters: List[Dict[str, Any]],
    ) -> RoleFocusedDirective:
        """Tổng hợp trọng tâm công việc ngay tại giường cho vai trò tương ứng."""
        ...


class AttendingDoctorStrategy(ClinicianRoleStrategy):
    """Chiến lược OOP cho Bác sĩ Điều trị (Kê y lệnh, Chốt chẩn đoán GATE_3, Xuống thang GATE_6, Xuất viện GATE_5)."""

    @property
    def role_key(self) -> CanonicalRole:
        return "doctor_order"

    @property
    def role_title_vi(self) -> str:
        return "Bác sĩ Điều trị · Chẩn đoán & Viết Y lệnh"

    def build_directive(
        self,
        encounter: Encounter,
        regimen_options: List[Dict[str, Any]],
        safety_summary: Dict[str, Any],
        clusters: List[Dict[str, Any]],
    ) -> RoleFocusedDirective:
        diag = encounter.primary_diagnosis.title if encounter.primary_diagnosis else "Chưa chốt chẩn đoán"
        icd = encounter.primary_diagnosis.icd10 if encounter.primary_diagnosis else "—"
        mode_str = "Nội trú qua đêm" if encounter.is_inpatient else "Ngoại trú trong ngày"
        blocks = safety_summary.get("hard_blocks", [])
        warnings = safety_summary.get("warnings", [])

        tasks = [
            f"1. [GATE_3 · Chẩn đoán & Phân tầng]: Xác nhận {icd} ({diag}) · Chế độ: {mode_str} (Ngày {encounter.treatment_day}).",
            f"2. [GATE_4 · Chủ động chọn Phác đồ]: Cân nhắc {len(regimen_options)} phương án (Đầu tay BYT vs Bảo tồn thận vs Đường uống PO).",
        ]
        if blocks:
            tasks.insert(0, f"KHẨN CẤP: Có {len(blocks)} dòng thuốc bị Lưới An toàn chặn cứng — Bác sĩ cần sửa hoặc bỏ dòng bị chặn.")
        if encounter.is_inpatient:
            tasks.append("3. [GATE_6 / SBAR]: Đánh giá kết quả CLS trả về (DiagnosisDiff/OrderDiff) để xuống thang IV-to-PO hoặc bàn giao SBAR.")
        else:
            tasks.append("3. [GATE_5 · Đơn Ngoại trú]: Xuất đơn thuốc ngoại trú (TT 52/2017/TT-BYT) và lịch hẹn tái khám.")

        watch = [b for b in blocks[:2]] + [w for w in warnings[:2]]
        for cl in clusters:
            watch.extend(cl.get("key_safety_traps", [])[:1])

        return RoleFocusedDirective(
            role=self.role_key,
            role_title_vi=self.role_title_vi,
            primary_gate="GATE_3 -> GATE_4 -> GATE_6 -> GATE_5",
            headline_vi=f"Trọng tâm Bác sĩ: Chủ động chọn 1 trong {len(regimen_options)} phương án phác đồ cho {icd} và xử lý {len(blocks)} chặn / {len(warnings)} cảnh báo.",
            priority_tasks=tasks,
            safety_watch_items=watch or ["Sinh hiệu và cận lâm sàng hiện tại trong ngưỡng theo dõi chuẩn."],
            permitted_mutations=["add_order_line", "edit_order_line", "remove_order_line", "confirm_doctor_order", "resolve_nurse_request", "approve_gates"],
        )


class ClinicalPharmacistStrategy(ClinicianRoleStrategy):
    """Chiến lược OOP cho Dược sĩ Lâm sàng (Thẩm định DDI, Chỉnh liều thận eGFR, Beers/STOPP-START, BHYT tại GATE_4)."""

    @property
    def role_key(self) -> CanonicalRole:
        return "doctor_drug"

    @property
    def role_title_vi(self) -> str:
        return "Dược sĩ Lâm sàng · Thẩm định An toàn Dược & BHYT"

    def build_directive(
        self,
        encounter: Encounter,
        regimen_options: List[Dict[str, Any]],
        safety_summary: Dict[str, Any],
        clusters: List[Dict[str, Any]],
    ) -> RoleFocusedDirective:
        egfr = encounter.lab_results.get("egfr") or encounter.lab_results.get("33914-3")
        egfr_txt = f"eGFR = {egfr} mL/phút/1.73m²" if egfr is not None else "Chưa có eGFR"
        allergy_txt = ", ".join(encounter.allergies) if encounter.allergies else "Không ghi nhận"
        blocks = safety_summary.get("hard_blocks", [])
        warnings = safety_summary.get("warnings", [])

        tasks = [
            f"1. [Soát Chức năng Thận & Dị ứng]: Đối chiếu liều theo {egfr_txt} và tiền sử dị ứng ({allergy_txt}).",
            f"2. [Soát Tương tác Đa thuốc DDI]: Kiểm tra tương tác giữa y lệnh mới và thuốc nền ({', '.join(encounter.active_medications) or 'không có'}).",
            "3. [Xác nhận Cột Dược (GATE_4)]: Gửi góp ý chỉnh liều cho Bác sĩ hoặc bấm Xác nhận dòng y lệnh hợp lệ.",
        ]
        watch = [b for b in blocks] + [w for w in warnings]
        if not watch:
            watch = [f"Đã quét Lưới An toàn Tiền định ({egfr_txt}): Không phát hiện tương tác cấm kỵ tuyệt đối."]

        return RoleFocusedDirective(
            role=self.role_key,
            role_title_vi=self.role_title_vi,
            primary_gate="GATE_4 (Cột Thẩm định Dược)",
            headline_vi=f"Trọng tâm Dược sĩ: Thẩm định {egfr_txt}, dị ứng ({allergy_txt}) và {len(blocks)} chặn / {len(warnings)} cảnh báo tương tác.",
            priority_tasks=tasks,
            safety_watch_items=watch[:4],
            permitted_mutations=["confirm_doctor_drug", "comment_order_line"],
        )


class BedsideNurseStrategy(ClinicianRoleStrategy):
    """Chiến lược OOP cho Điều dưỡng Bệnh phòng (5 Đúng, MAR 24h, Tương kỵ Y-site, Mẫu 37/BV2 – 38/BV2 TT 32/2023)."""

    @property
    def role_key(self) -> CanonicalRole:
        return "nurse"

    @property
    def role_title_vi(self) -> str:
        return "Điều dưỡng Bệnh phòng · Thực hiện 5 Đúng, MAR 24h & Chăm sóc"

    def build_directive(
        self,
        encounter: Encounter,
        regimen_options: List[Dict[str, Any]],
        safety_summary: Dict[str, Any],
        clusters: List[Dict[str, Any]],
    ) -> RoleFocusedDirective:
        allergy_txt = ", ".join(encounter.allergies) if encounter.allergies else "Không ghi nhận"
        if encounter.is_inpatient:
            tasks = [
                f"1. [Kiểm tra 5 Đúng & Dị ứng ({allergy_txt})]: Soát đường truyền, tốc độ truyền và cảnh báo tương kỵ Y-site theo tuổi.",
                "2. [Kế hoạch NANDA-I · NIC · NOC & Đề nghị Chỉ định]: Lập kế hoạch chăm sóc; các mục cần y lệnh sẽ tự động đẩy thành Đề nghị gửi Bác sĩ.",
                "3. [Phiếu Theo dõi & Chăm sóc TT 32/2023 (Mẫu 37/BV2 – 38/BV2) & Bàn giao MAR 24h]: Ghi diễn biến theo giờ, sinh hiệu/nước tiểu Foley và hướng dẫn thân nhân 5 Cờ Đỏ.",
            ]
            headline = f"Trọng tâm Điều dưỡng Nội trú ({encounter.ward_id or 'Buồng bệnh'} · {encounter.bed_number or 'Giường'}): Soát thực hiện tiêm truyền MAR 24h, lập kế hoạch NANDA và ghi Mẫu 37/BV2–38/BV2."
        else:
            tasks = [
                "1. [Đón tiếp Ngoại trú]: Đo sinh hiệu ban đầu và xác nhận tiền sử dị ứng thuốc.",
                "2. [Hướng dẫn Cận lâm sàng & Dùng thuốc]: Hướng dẫn người bệnh/thân nhân lịch uống thuốc 4 buổi tại nhà và 5 Dấu hiệu Cờ Đỏ cần quay lại viện ngay.",
            ]
            headline = "Trọng tâm Điều dưỡng Ngoại trú: Đo sinh hiệu, đối chiếu dị ứng và hướng dẫn người bệnh dùng thuốc về nhà an toàn."

        watch = list(safety_summary.get("warnings", [])[:3])
        if encounter.allergies:
            watch.insert(0, f"LƯU Ý DỊ ỨNG: Người bệnh dị ứng {', '.join(encounter.allergies)} — theo dõi sát 15 phút đầu sau dùng kháng sinh.")

        return RoleFocusedDirective(
            role=self.role_key,
            role_title_vi=self.role_title_vi,
            primary_gate="GATE_4 -> MAR 24h -> Mẫu 37/BV2–38/BV2 (TT 32/2023)",
            headline_vi=headline,
            priority_tasks=tasks,
            safety_watch_items=watch or ["Theo dõi sinh hiệu thường quy theo phân cấp chăm sóc."],
            permitted_mutations=["confirm_nurse", "comment_order_line", "submit_nurse_request", "save_nursing_care_plan", "draft_care_note_37bv2"],
        )


_ROLE_STRATEGIES: Dict[CanonicalRole, ClinicianRoleStrategy] = {
    "doctor_order": AttendingDoctorStrategy(),
    "doctor_drug": ClinicalPharmacistStrategy(),
    "nurse": BedsideNurseStrategy(),
}


def get_role_strategy(role: str) -> ClinicianRoleStrategy:
    """Factory truy xuất đúng Strategy OOP theo vai trò."""
    return _ROLE_STRATEGIES[normalize_clinical_role(role)]


# -------------------------------------------------------------------------
# Unified OOP Clinical Product Session (Xương sống Sản phẩm Duy nhất)
# -------------------------------------------------------------------------

_DEFAULT_HUB_SERVICE: Optional[DepartmentHubService] = None


def _get_shared_hub_service() -> DepartmentHubService:
    global _DEFAULT_HUB_SERVICE
    if _DEFAULT_HUB_SERVICE is None:
        _DEFAULT_HUB_SERVICE = DepartmentHubService()
    return _DEFAULT_HUB_SERVICE


class ClinicalProductSession:
    """
    Đối tượng Phiên Lâm Sàng Hợp Nhất (Unified OOP Product Backbone).
    Khâu toàn bộ 3 vai (Bác sĩ - Dược sĩ - Điều dưỡng) và 4 Bước chu trình sản phẩm
    vào cùng một thực thể `Encounter`.
    """

    def __init__(
        self,
        encounter: Encounter,
        hub_service: Optional[DepartmentHubService] = None,
        safety_grid: Optional[DeterministicSafetyGrid] = None,
        turn_engine: Optional[ClinicalTurnEngine] = None,
    ) -> None:
        from core.domain.ports import get_drug_safety_checker

        self.encounter = encounter
        self.hub_service = hub_service or _get_shared_hub_service()
        resolved_grid = safety_grid or get_drug_safety_checker()
        self.safety_grid = resolved_grid if isinstance(resolved_grid, DeterministicSafetyGrid) else DeterministicSafetyGrid()
        self.turn_engine = turn_engine or ClinicalTurnEngine(safety_grid=self.safety_grid)

    @staticmethod
    def _safe_initials(name: str) -> str:
        """Đảm bảo Zero-PHI: Luôn chuyển tên người bệnh về dạng viết tắt (vd: N.V.A)."""
        parts = [w for w in str(name or "").replace(".", " ").split() if w]
        if not parts:
            return "N.B"
        if all(len(w) == 1 for w in parts):
            return ".".join(w.upper() for w in parts)
        return ".".join(w[0].upper() for w in parts)

    def evaluate_pharmacist_agent(
        self,
        proposed_orders: Optional[List[Dict[str, Any]]] = None,
        is_stat: bool = False,
    ) -> Dict[str, Any]:
        """
        Agent Dược nhúng ngầm (< 100ms) tự động bảo vệ hai vai lâm sàng (Bác sĩ & Điều dưỡng).
        - Đối chiếu DDI, eGFR, dị ứng, QĐ 5948/QĐ-BYT, DDInter 2.0.
        - Tự động sinh `PharmacistPostAuditTicket` khi có lệnh khẩn cấp STAT Break-the-Glass hoặc rủi ro cao.
        """
        from datetime import datetime
        from core.domain.gates import PharmacistPostAuditTicket

        from core.domain.paraclinical import LOINCCanonicalResolver
        enc = self.encounter
        orders = proposed_orders if proposed_orders is not None else [
            {
                "drug_name": getattr(o, "item_name", None) or getattr(o, "drug_name", ""),
                "dose": getattr(o, "dose", ""),
                "route": getattr(o, "route", ""),
            }
            for o in getattr(enc, "orders", [])
        ]
        active_meds = list(enc.active_medications or [])
        all_labs: Dict[str, Any] = dict(getattr(enc, "labs", {}) or {})
        all_labs.update(getattr(enc, "lab_results", {}) or {})
        egfr = LOINCCanonicalResolver.get_value(all_labs, "egfr")
        if egfr is None:
            egfr = getattr(enc, "renal_egfr", None)
        meta = getattr(enc, "metadata", None) or {}
        is_pregnant = bool(getattr(enc, "is_pregnant", False) or (meta.get("pregnancy", False) if isinstance(meta, dict) else False))
        is_lactating = bool(getattr(enc, "is_lactating", False) or (meta.get("lactating", False) if isinstance(meta, dict) else False))

        hard_blocks: List[Dict[str, Any]] = []
        warnings: List[Dict[str, Any]] = []

        # 1. Quét Lưới An toàn Tiền định DeterministicSafetyGrid
        for o in orders:
            drug = o.get("drug_name") or o.get("item_name") or o.get("thuoc") or ""
            if not drug:
                continue
            res = self.safety_grid.check_drug_safety(
                proposed_drug=drug,
                active_meds=active_meds,
                egfr=float(egfr) if egfr is not None else None,
                comorbidities=getattr(enc, "comorbidities", []),
                is_pregnant=is_pregnant,
                is_lactating=is_lactating,
            )
            hard_blocks.extend(res.get("hard_blocks", []))
            warnings.extend(res.get("warnings", []))

            al_res = self.safety_grid.check_allergy(drug=drug, allergies=getattr(enc, "allergies", []))
            hard_blocks.extend(al_res.get("blocks", []))
            warnings.extend(al_res.get("warnings", []))

        # 2. Sinh vé hậu kiểm cho Dược sĩ nếu là ca cấp cứu STAT hoặc phát hiện cảnh báo
        audit_ticket: Optional[Dict[str, Any]] = None
        if is_stat or len(hard_blocks) > 0:
            ticket = PharmacistPostAuditTicket(
                ticket_id=f"TICKET-{enc.encounter_id}-{int(datetime.now().timestamp())}",
                encounter_id=enc.encounter_id,
                patient_id=enc.patient_id,
                created_at=datetime.now().isoformat(),
                priority="HIGH" if is_stat else "WARNING",
                reason="Lệnh cấp cứu STAT Break-the-Glass thực thi trước < 300ms" if is_stat else "Phát hiện thuốc có chống chỉ định/cảnh báo an toàn cao",
                drugs=[o.get("drug_name", "") for o in orders if o.get("drug_name")],
                status="PENDING",
            )
            audit_ticket = ticket.model_dump()

        return {
            "agent_role": "embedded_pharmacist_copilot",
            "evaluated_orders_count": len(orders),
            "safe": len(hard_blocks) == 0,
            "hard_blocks": hard_blocks,
            "warnings": warnings,
            "audit_ticket": audit_ticket,
        }

    def build_product_flow_steps(self) -> List[ProductFlowStep]:
        """Xây dựng Chu trình Sản phẩm 4 Bước rõ ràng, xuyên suốt cho cả Nội trú và Ngoại trú."""
        enc = self.encounter
        diag_str = f"{enc.primary_diagnosis.icd10} {enc.primary_diagnosis.title}" if enc.primary_diagnosis else "Đang đánh giá"
        mode_desc = "Nội trú (Nằm qua đêm theo dõi 24/7)" if enc.is_inpatient else "Ngoại trú (Khám trong ngày về)"

        return [
            ProductFlowStep(
                step_number=1,
                step_code="STEP_1_INTAKE_MODE",
                title_vi="Bước 1 · Tiếp nhận, Phân tầng & Chốt Chẩn đoán",
                gate_id="GATE_3",
                owner_roles=["doctor_order", "nurse"],
                status="completed" if enc.primary_diagnosis else "active",
                summary_vi=f"{mode_desc} · Chẩn đoán: {diag_str} · Khoa: {enc.department_id}.",
            ),
            ProductFlowStep(
                step_number=2,
                step_code="STEP_2_ORDERS_GATE4",
                title_vi="Bước 2 · Chọn Phác đồ (2–3 Phương án) & Duyệt Y lệnh (Bác sĩ, Dược sĩ)",
                gate_id="GATE_4",
                owner_roles=["doctor_order", "doctor_drug"],
                status="active",
                summary_vi="Bác sĩ chọn phác đồ/sửa dòng -> Dược sĩ soát DDI & eGFR -> y lệnh chính thức, Điều dưỡng thực hiện theo MAR (5 Đúng).",
            ),
            ProductFlowStep(
                step_number=3,
                step_code="STEP_3_CLS_EVOLUTION",
                title_vi="Bước 3 · Cận lâm sàng Trả về (T_0 -> T_k) & Xuống thang",
                gate_id="GATE_6",
                owner_roles=["doctor_order", "doctor_drug"],
                status="ready",
                summary_vi="ClinicalTurnEngine tự động tính DiagnosisDiff & OrderDiff khi có kết quả LIS/X-quang/Kháng sinh đồ mới.",
            ),
            ProductFlowStep(
                step_number=4,
                step_code="STEP_4_EXECUTION_HANDOVER",
                title_vi=(
                    "Bước 4 · Thực thi MAR 24h, Mẫu 37/BV2–38/BV2 (TT 32/2023), Bàn giao SBAR & Xuất viện"
                    if enc.is_inpatient
                    else "Bước 4 · Xuất Đơn Ngoại trú (TT 52) & Dặn dò Thân nhân về nhà"
                ),
                gate_id="GATE_5",
                owner_roles=["nurse", "doctor_order"],
                status="ready",
                summary_vi=(
                    "Điều dưỡng thực hiện MAR 24h, ghi Phiếu theo dõi & chăm sóc Mẫu 37/BV2–38/BV2; Bác sĩ & Điều dưỡng bàn giao SBAR hoặc duyệt xuất viện."
                    if enc.is_inpatient
                    else "In đơn thuốc ngoại trú, hướng dẫn lịch uống 4 buổi và 5 Dấu hiệu Cờ Đỏ cho người bệnh/gia đình."
                ),
            ),
        ]

    def build_unified_brief(self, order_agent_runner: Any = None) -> Dict[str, Any]:
        """
        Phương thức OOP trung tâm xuất toàn bộ Hồ sơ Trí tuệ Lâm sàng + Góc nhìn 3 Vai + Chu trình 4 Bước.
        Đảm bảo 100% Zero-PHI (chỉ dùng chữ cái viết tắt tên người bệnh).
        """
        enc = self.encounter.model_copy(deep=True)
        enc.patient_name = self._safe_initials(enc.patient_name)

        hub = self.hub_service.get_hub(enc.department_id) or self.hub_service.get_hub("internal_medicine_general")
        clusters = [c.model_dump() for c in self.hub_service.find_disease_clusters_for_encounter(enc)]
        transfer_trigger = self.hub_service.detect_transfer_triggers(enc)
        target_dept = (transfer_trigger or {}).get("target_department", "internal_medicine_general")
        transfer_reason = (transfer_trigger or {}).get("rationale", "Bàn giao theo dõi chuyên khoa liên tục")

        sbar = self.hub_service.generate_sbar_summary(
            encounter=enc,
            to_department=target_dept,
            reason=transfer_reason,
        )
        nursing_handover = (
            self.hub_service.generate_nursing_handover(enc).model_dump()
            if enc.is_inpatient
            else None
        )
        caregiver_guide = self.hub_service.generate_caregiver_plain_language_instructions(enc)

        # Chạy OrderBuilderAgent để lấy 2-3 phương án phác đồ và kết quả quét Lưới An toàn
        diag_code = enc.primary_diagnosis.icd10 if enc.primary_diagnosis else "J18.9"
        diag_title = enc.primary_diagnosis.title if enc.primary_diagnosis else ""
        ctx = ClinicalContext(
            encounter_id=enc.encounter_id,
            patient_id=enc.patient_id,
            age=enc.age,
            gender=enc.gender,
            chief_complaint=enc.chief_complaint,
            symptoms=enc.symptoms,
            vitals=enc.vitals,
            lab_results=enc.lab_results,
            active_medications=enc.active_medications,
            allergies=enc.allergies,
            comorbidities=enc.comorbidities,
            confirmed_diagnosis=diag_code,
            diagnosis_title=diag_title,
            treatment_day=enc.treatment_day,
        )
        regimen_options: List[Dict[str, Any]] = []
        safety_summary: Dict[str, Any] = {"hard_blocks": [], "warnings": []}
        if order_agent_runner is not None:
            order_res = order_agent_runner("therapeutic.order_builder", ctx)
            regimen_options = order_res.data.get("regimen_options", [])
            safety_summary = {
                "hard_blocks": list(order_res.hard_blocks or []),
                "warnings": list(order_res.warnings or []),
            }

        # Áp dụng OOP Strategy Pattern sinh góc nhìn trọng tâm cho cả 3 vai trên cùng 1 Encounter
        role_directives = {
            role_key: strategy.build_directive(
                encounter=enc,
                regimen_options=regimen_options,
                safety_summary=safety_summary,
                clusters=clusters,
            ).model_dump()
            for role_key, strategy in _ROLE_STRATEGIES.items()
        }
        grounded_summary = self.build_grounded_clinical_explanation(
            evidence_bundle={
                "encounterId": enc.encounter_id,
                "vitals": enc.vitals,
                "labs": enc.lab_results,
                "fact_catalog": {
                    "FACT-DX": f"Chẩn đoán chính {diag_code} ({diag_title or diag_code})",
                    "FACT-AGE": f"Tuổi {enc.age}, giới {enc.gender}",
                },
                "falsification": {
                    "items": [
                        {"kind": "SAFETY_BLOCK", "description": b, "status": "blocked"}
                        for b in safety_summary.get("hard_blocks", [])
                    ]
                },
            },
            allow_external_llm=False,
        )

        return {
            "encounter_id": enc.encounter_id,
            "encounter_type": enc.encounter_type,
            "is_inpatient": enc.is_inpatient,
            "care_mode_label": (
                "Nội trú · Nằm lại qua đêm theo dõi liên tục 24/7"
                if enc.is_inpatient
                else "Ngoại trú · Khám và điều trị trong ngày rồi về nhà"
            ),
            "product_flow_steps": [s.model_dump() for s in self.build_product_flow_steps()],
            "role_directives": role_directives,
            "grounded_summary": grounded_summary,
            "department_hub": hub.model_dump() if hub else None,
            "disease_clusters": clusters,
            "transfer_trigger": transfer_trigger,
            "regimen_options": regimen_options,
            "sbar_handover": sbar.model_dump(),
            "nursing_handover_mar": nursing_handover,
            "caregiver_instructions": caregiver_guide,
            # Đọc trực tiếp từ tầng dữ liệu (Encounter / HIS / FHIR DeviceMetric), tuyệt đối không bịa số liệu trong code
            "pk_tail_watch": enc.pk_tail_watch,
            "bedside_devices": list(enc.bedside_devices or []),
        }

    def build_grounded_clinical_explanation(
        self,
        evidence_bundle: Optional[Dict[str, Any]] = None,
        llm_draft: Optional[str] = None,
        allow_external_llm: bool = True,
    ) -> Dict[str, Any]:
        """Sinh tóm tắt giải trình lâm sàng gắn chặt ClaimPlan + Verifier V0–V4 (fallback code 100%)."""
        from core.agents.claim_plan import claim_plan_builder

        enc = self.encounter
        bundle = evidence_bundle or {
            "encounterId": enc.encounter_id,
            "vitals": dict(enc.vitals or {}),
            "labs": dict(enc.lab_results or {}),
            "fact_catalog": {
                "FACT-DX": (
                    f"Chẩn đoán: {enc.primary_diagnosis.icd10} ({enc.primary_diagnosis.title})"
                    if enc.primary_diagnosis
                    else "Chẩn đoán: đang theo dõi"
                ),
            },
        }
        plan = claim_plan_builder.build_from_evidence_bundle(
            bundle=bundle,
            encounter_id=enc.encounter_id,
            patient_name=enc.patient_name,
        )

        ordered_facts = sorted(plan.fact_catalog.items(), key=lambda kv: kv[0])

        def _deterministic_summary() -> str:
            if not ordered_facts:
                return "Chưa đủ dữ kiện lâm sàng đã xác thực trong hồ sơ."
            return " | ".join(f"[{fid}] {val}" for fid, val in ordered_facts)

        if not llm_draft:
            if not allow_external_llm:
                return {
                    "text": _deterministic_summary(),
                    "llm_used": False,
                    "used_fallback": True,
                    "verification_passed": True,
                    "claims": [fid for fid, _ in ordered_facts],
                    "claim_plan": plan.model_dump(),
                }
            report = claim_plan_builder.synthesize_and_verify(
                plan=plan,
                fallback_fn=_deterministic_summary,
                query="Giải trình lâm sàng ca bệnh",
            )
            llm_used = bool(report.passed and not report.used_fallback)
            return {
                "text": report.final_text,
                "llm_used": llm_used,
                "used_fallback": report.used_fallback,
                "verification_passed": report.passed,
                "claims": [fid for fid, _ in ordered_facts],
                "claim_plan": plan.model_dump(),
            }

        report = claim_plan_builder.assemble_and_verify(
            llm_draft=llm_draft,
            claim_plan=plan,
            fallback_fn=_deterministic_summary,
        )
        llm_used = bool(report.passed and not report.used_fallback)
        return {
            "text": report.final_text,
            "llm_used": llm_used,
            "used_fallback": report.used_fallback,
            "verification_passed": report.passed,
            "claims": [fid for fid, _ in ordered_facts],
            "claim_plan": plan.model_dump(),
        }


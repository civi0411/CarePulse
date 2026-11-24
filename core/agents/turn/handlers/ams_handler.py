"""Antimicrobial Stewardship (AST & Isolation Precaution) Handler (ICLSHandler)."""
from __future__ import annotations

from core.agents.turn.handlers.base import ICLSHandler
from core.agents.turn.models import OrderDiffItem, TurnExecutionState
from core.domain.evidence import NursingMARDiffInstruction, PharmacistExceptionTicket

_MDRO_KEYWORDS = (
    "mrsa",
    "cre",
    "esbl",
    "vre",
    "mdr",
    "acinetobacter baumannii",
    "pseudomonas aeruginosa đa kháng",
    "afb(+)",
    "lao",
    "tuberculosis",
    "clostridioides difficile",
)


class AntimicrobialStewardshipHandler(ICLSHandler):
    """Cơ chế 3: Empirical -> Targeted theo Kháng sinh đồ AST, Bug-Drug Mismatch & Cách ly đa kháng."""

    @property
    def handler_name(self) -> str:
        return "antimicrobial_stewardship"

    def handle(self, state: TurnExecutionState) -> None:
        event = state.event
        if event.modality != "microbiology":
            return

        ast_data = event.data_payload.get("ast", {})
        organism = event.data_payload.get("organism", event.text_value or "Vi khuẩn phân lập")

        if ast_data:
            self._handle_ast_matching(state, ast_data, organism)

        organism_text = f"{event.name} {event.text_value or ''} {organism}".lower()
        if any(k in organism_text for k in _MDRO_KEYWORDS):
            state.nursing_mar_diffs.append(
                NursingMARDiffInstruction(
                    instruction_type="ISOLATION_PRECAUTION",
                    reason=f"Phát hiện vi sinh vật đa kháng / lây nhiễm cao ({organism}). Kích hoạt quy trình kiểm soát nhiễm khuẩn và phòng ngừa cách ly.",
                    action_required="Dán biển cảnh báo cách ly tại cửa phòng, điều dưỡng thực hiện nghiêm ngặt phòng ngừa tiếp xúc và dụng cụ y tế dùng riêng.",
                    priority="STAT",
                    source_id="src-nurse-cp03",
                )
            )

    def _handle_ast_matching(self, state: TurnExecutionState, ast_data: dict, organism: str) -> None:
        event = state.event
        encounter = state.encounter
        ast_norm = {k.lower(): v.upper() for k, v in ast_data.items()}
        mismatch_found = False

        for o in encounter.orders:
            if o.order_type != "medication" or o.status != "active":
                continue
            drug_l = o.item_name.lower()
            matched_ast_drug = self._find_resistant_match(drug_l, ast_norm)
            if not matched_ast_drug:
                continue

            mismatch_found = True
            state.triggers_selective_409 = True
            state.safety_alerts.append({
                "type": "CRITICAL_BUG_DRUG_MISMATCH",
                "drug": o.item_name,
                "organism": organism,
                "status": "RESISTANT",
                "message": f"BÁO ĐỘNG VI SINH: Vi khuẩn '{organism}' KHÁNG THUỐC (R) với kháng sinh đang điều trị '{o.item_name}'.",
                "source_id": "src-by-ams-2020",
            })
            state.order_diffs.append(
                OrderDiffItem(
                    action="DISCONTINUE",
                    drug_name=o.item_name,
                    current_regimen=o.dose,
                    reason=f"Đình chỉ khẩn cấp do vi sinh kháng thuốc (AST: {organism} kháng {matched_ast_drug.title()}).",
                    supporting_fact_ids=[event.event_id],
                    supersedes_order_id=o.id,
                )
            )
            state.nursing_mar_diffs.append(
                NursingMARDiffInstruction(
                    instruction_type="AUTO_HOLD_DOSE",
                    order_id=o.id,
                    drug_name=o.item_name,
                    reason=f"Vi khuẩn {organism} kháng thuốc {o.item_name} trên AST. Tạm hoãn cữ thuốc tiếp theo chờ y lệnh mới từ bác sĩ.",
                    action_required="Khóa ngay cữ thuốc trên MAR, không cấp phát liều tiếp theo và báo bác sĩ điều trị.",
                    priority="STAT",
                    source_id="src-nurse-cp03",
                )
            )

        if mismatch_found:
            susceptible_drugs = [k.title() for k, v in ast_norm.items() if v == "S"]
            if susceptible_drugs:
                target_drug = susceptible_drugs[0]
                state.order_diffs.append(
                    OrderDiffItem(
                        action="ADD_NEW",
                        drug_name=f"{target_drug} (theo AST)",
                        intent="TARGETED",
                        reason=f"Chuyển sang kháng sinh nhạy cảm (S) theo kháng sinh đồ ({organism} nhạy với {', '.join(susceptible_drugs[:3])}).",
                        supporting_fact_ids=[event.event_id],
                    )
                )
                state.pharmacy_tickets.append(
                    PharmacistExceptionTicket(
                        ticket_type="AMS_RESTRICTED_ANTIBIOTIC",
                        encounter_id=encounter.encounter_id,
                        drug_name=target_drug,
                        clinical_rationale=f"Bug-Drug Mismatch: {organism} kháng kháng sinh kinh nghiệm, chuyển sang điều trị trúng đích {target_drug}.",
                        urgency="EMERGENCY",
                        suggested_action=f"Thẩm định liều tối ưu và chế độ truyền {target_drug} theo chức năng thận và MIC vi sinh (QĐ 5631/QĐ-BYT).",
                        source_id="src-by-ams-2020",
                    )
                )
        elif any(v == "S" for v in ast_norm.values()):
            for o in encounter.orders:
                if o.intent == "EMPIRICAL" and o.order_type == "medication":
                    state.order_diffs.append(
                        OrderDiffItem(
                            action="STEP_DOWN",
                            drug_name=o.item_name,
                            current_regimen=o.dose,
                            proposed_regimen="Chuyển sang kháng sinh phổ hẹp trúng đích đường uống theo AST",
                            intent="TARGETED",
                            reason=f"Kết quả cấy vi sinh phân lập {organism}. Xuống thang từ kháng sinh kinh nghiệm sang điều trị trúng đích.",
                            supporting_fact_ids=[event.event_id],
                            supersedes_order_id=o.id,
                        )
                    )

    @staticmethod
    def _find_resistant_match(drug_l: str, ast_norm: dict[str, str]) -> str | None:
        d_clean = drug_l.split()[0].strip().rstrip("e")
        for ast_k, ast_res in ast_norm.items():
            if ast_res != "R":
                continue
            k_clean = ast_k.strip().rstrip("e")
            if (
                ast_k in drug_l
                or drug_l in ast_k
                or (len(k_clean) >= 4 and len(d_clean) >= 4 and (k_clean in drug_l or d_clean in ast_k or k_clean == d_clean))
            ):
                return ast_k
        return None


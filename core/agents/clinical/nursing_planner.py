"""
Nursing Planner Agent (GATE_6).
Lập kế hoạch chăm sóc và lịch trình điều dưỡng theo giờ.
"""
from functools import lru_cache
from pathlib import Path
from typing import Dict, Optional
import yaml

from core.agents.base import BaseClinicalAgent
from core.agents.context import AgentResult, ClinicalContext
from core.agents.registry import AgentSpec, agent_registry
from core.clinical_domains.nursing.order_checker import NurseOrderChecker


@lru_cache(maxsize=1)
def _get_icd_to_qt_map() -> Dict[str, str]:
    """Tải ánh xạ ICD sang quy trình CP03 từ knowledge/nurse/protocols/icd_to_cp03_map.yaml."""
    yaml_path = Path(__file__).resolve().parents[3] / "knowledge" / "nurse" / "protocols" / "icd_to_cp03_map.yaml"
    if yaml_path.exists():
        try:
            with open(yaml_path, encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
                mappings = data.get("mappings", {})
                if mappings:
                    return mappings
        except (OSError, yaml.YAMLError) as exc:
            import logging
            logging.getLogger("NursingPlannerAgent").warning("Failed loading icd_to_cp03_map.yaml: %s", exc)
    return {
        "J": "qt01", "I20": "qt04", "I21": "qt03", "I22": "qt03", "I24": "qt03", "I25": "qt04",
        "I26": "qt04", "I48": "qt03", "I50": "qt03", "I60": "qt06", "I61": "qt06", "I63": "qt06",
        "I64": "qt06", "G": "qt06", "K22": "qt12", "K25": "qt12", "K26": "qt12", "K92": "qt12",
        "K80": "qt13", "K81": "qt13", "K85": "qt13", "K40": "qt15", "N17": "qt19", "N20": "qt19",
        "N21": "qt19", "O14": "qt20", "O24": "qt20", "C34": "qt21", "C25": "qt21", "M16": "qt11",
        "S22": "qt10",
    }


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

        # 2. Định tuyến 3 tầng Điều dưỡng:
        # Tầng 1: Theo dõi đặc thù theo mặt bệnh từ Disease Card / Order Set (nursing_monitoring_orders / nursing_profile)
        # Tầng 2: Kế hoạch chăm sóc NANDA-NIC-NOC theo hệ cơ quan / 21 Quy trình Chuẩn CP03
        from core.clinical_domains.doctor.disposition import load_disease_card
        from core.clinical_domains.nursing.care_plan_kb import care_plan_kb

        diag_code = (context.confirmed_diagnosis or "").strip().upper()
        diag_title = (context.diagnosis_title or "").strip().upper()
        card = load_disease_card(diag_code) if diag_code else None
        disease_monitoring = (card.get("nursing_monitoring_orders") or card.get("nursing_orders") or card.get("nursing_profile") or {}) if card else {}

        icd_to_qt_map = _get_icd_to_qt_map()
        qt_id = disease_monitoring.get("procedure_id")
        if not qt_id:
            for prefix, mapped_qt in icd_to_qt_map.items():
                if diag_code.startswith(prefix) or prefix in diag_code:
                    qt_id = mapped_qt
                    break
        if qt_id is None:
            if "TIM" in diag_title:
                qt_id = "qt03"
            elif "CAN THIEP" in diag_title:
                qt_id = "qt04"
            elif "ĐỘT QUỴ" in diag_title or "NAO" in diag_title:
                qt_id = "qt06"
            elif not diag_code or "PHỔI" in diag_title or "HÔ HẤP" in diag_title:
                qt_id = "qt01"

        proc_data = care_plan_kb.load_procedure(qt_id) if qt_id else None

        # Ưu tiên NANDA được chỉ định chuẩn từ Disease Card / Order Set
        if disease_monitoring.get("nanda_code") and disease_monitoring.get("nanda_label"):
            selected_nanda_diag = f"{disease_monitoring['nanda_code']} - {disease_monitoring['nanda_label']}"
        else:
            selected_nanda_diag = (
                "00031 - Làm sạch đường thở không hiệu quả liên quan đến tăng tiết đờm nhầy"
                if qt_id == "qt01"
                else f"Theo dõi chăm sóc chuyên biệt cho {card.get('condition_name_vi', diag_code or 'bệnh nhân nội trú') if card else (diag_code or 'bệnh nhân nội trú')}"
            )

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
            if proc_data.get("chan_doan") and not (disease_monitoring.get("nanda_code") and disease_monitoring.get("nanda_label")):
                first_cd = proc_data["chan_doan"][0]
                selected_nanda_diag = f"{first_cd.get('ma_nanda', 'NANDA')} - {first_cd.get('ten_chan_doan')}"
        elif diag_code and not card:
            all_warnings.append(f"NANDA_MAPPING_MISSING: Chưa có bộ quy trình NANDA/CP03 chuyên biệt cho mã '{diag_code}', áp dụng lịch theo dõi sinh hiệu chuẩn.")

        # 3. Sinh lịch trình thực hiện task điều dưỡng theo giờ (Phân định AUTONOMOUS vs ORDER_REQUIRED qua NursingTaskScheduler)
        from core.clinical_domains.nursing.task_scheduler import NursingTaskScheduler
        scheduler = NursingTaskScheduler(nurse_checker=self.nurse_checker)
        scheduled_tasks = scheduler.schedule_tasks(context)

        hourly_schedule = []
        for t in scheduled_tasks:
            hourly_schedule.append({
                "time": t.scheduled_time,
                "task": t.title,
                "authority": "order_required" if t.task_type == "MEDICATION_ADMINISTRATION" else "autonomous",
                "double_check": t.requires_double_check,
                "task_id": t.task_id,
                "task_type": t.task_type,
                "lock_reason": t.lock_reason,
                "provenance": {
                    "source": "TT 23/2011/TT-BYT & ISMP High-Alert" if t.requires_double_check else "QĐ 4815/QĐ-BYT"
                }
            })

        # Bổ sung task theo dõi phản ứng dị ứng nếu có tiền sử dị ứng
        if context.allergies:
            hourly_schedule.append({
                "time": "08:45",
                "task": f"Theo dõi phản ứng dị ứng sau truyền thuốc 30 phút (tiền sử dị ứng: {', '.join(context.allergies)})",
                "authority": "autonomous",
                "procedure_code": "GL-DD-04",
                "provenance": {"source": "pharmacist_allergy_grid"}
            })

        # Bổ sung task theo dõi sinh hiệu giữa ngày cho người bệnh nội trú
        hourly_schedule.append({
            "time": "12:00",
            "task": "Đo lại SpO2 và thân nhiệt giữa ngày",
            "authority": "autonomous",
            "provenance": {"source": "GL-KSNK-02"}
        })

        # Can thiệp chuyên khoa lúc 09:30 dựa trên hệ cơ quan và mặt bệnh thực tế (CLIN-01 Fix):
        # Chống chỉ định vỗ rung lồng ngực tuyệt đối với: Tràn khí màng phổi (J93), Xuất huyết não (I60-I62),
        # Xuất huyết tiêu hóa (K92/K25/K26), Viêm tụy cấp (K85), Phản vệ cấp (T78).
        is_pneumothorax = diag_code.startswith("J93") or "TRÀN KHÍ" in diag_title
        is_intracranial_bleed = (
            diag_code.startswith("I60") or diag_code.startswith("I61") or diag_code.startswith("I62")
            or "XUẤT HUYẾT NÃO" in diag_title or "CHẢY MÁU NÃO" in diag_title
        )
        is_gi_bleed_or_acute_abdomen = (
            diag_code.startswith("K92") or diag_code.startswith("K22") or diag_code.startswith("K85")
            or "XUẤT HUYẾT TIÊU HÓA" in diag_title or "VIÊM TỤY" in diag_title
        )
        is_anaphylaxis = diag_code.startswith("T78") or "PHẢN VỆ" in diag_title

        if (diag_code.startswith("J") or qt_id == "qt01") and not (is_pneumothorax or is_intracranial_bleed or is_gi_bleed_or_acute_abdomen or is_anaphylaxis):
            # Can thiệp hô hấp chuẩn khi có tăng tiết đờm nhầy và không có chống chỉ định
            hourly_schedule.append({
                "time": "09:30",
                "task": "Hướng dẫn người bệnh ho khạc đờm, hít sâu thở chậm và vỗ rung lồng ngực (NIC 3390)",
                "authority": "autonomous",
                "nanda_code": "00031",
                "nic_code": "3390",
                "provenance": {"source": "sach_nanda_nic_noc", "page": "2", "procedure": "qt01"}
            })
        elif is_pneumothorax:
            hourly_schedule.append({
                "time": "09:30",
                "task": "Kiểm tra hệ thống dẫn lưu màng phổi, phát hiện phì phò khí, theo dõi SpO2 và tần số thở (Chống chỉ định can thiệp gõ rung màng phổi)",
                "authority": "autonomous",
                "nanda_code": "00032",
                "provenance": {"source": "QĐ 4815/QĐ-BYT", "procedure": "CP-NURSE-CHEST-DRAIN"}
            })
        elif is_intracranial_bleed:
            hourly_schedule.append({
                "time": "09:30",
                "task": "Đánh giá tri giác (GCS), đồng tử và dấu thần kinh khu trú, duy trì tư thế đầu cao 30 độ (Chống chỉ định gõ rung làm tăng ICP)",
                "authority": "autonomous",
                "nanda_code": "00201",
                "provenance": {"source": "QĐ 4815/QĐ-BYT", "procedure": "qt06"}
            })
        elif is_gi_bleed_or_acute_abdomen:
            hourly_schedule.append({
                "time": "09:30",
                "task": "Theo dõi tính chất phân/dịch nôn/sonde dạ dày, đánh giá dấu hiệu mất máu cấp và duy trì nhịn ăn đường miệng",
                "authority": "autonomous",
                "nanda_code": "00206",
                "provenance": {"source": "QĐ 4815/QĐ-BYT", "procedure": "qt12"}
            })
        elif is_anaphylaxis:
            hourly_schedule.append({
                "time": "09:30",
                "task": "Theo dõi sát tri giác, mạch, huyết áp mỗi 15 phút, phát hiện phù thanh môn hoặc phản vệ pha 2 (Tư thế nằm chân cao)",
                "authority": "autonomous",
                "nanda_code": "00029",
                "provenance": {"source": "TT 51/2017/TT-BYT"}
            })
        elif diag_code.startswith("I") or qt_id in ("qt03", "qt04"):
            hourly_schedule.append({
                "time": "09:30",
                "task": "Đánh giá dấu hiệu đau ngực, khó thở, tĩnh mạch cổ nổi và kiểm tra phù ngoại vi (NANDA 00029 - Giảm cung lượng tim)",
                "authority": "autonomous",
                "nanda_code": "00029",
                "provenance": {"source": "sach_nanda_nic_noc", "page": "45", "procedure": "qt03"}
            })
        elif diag_code.startswith("N17"):
            hourly_schedule.append({
                "time": "09:30",
                "task": "Theo dõi lượng nước tiểu qua sonde giờ thứ 3, kiểm tra bilan dịch vào-ra và dấu hiệu quá tải tuần hoàn (NANDA 00026)",
                "authority": "autonomous",
                "nanda_code": "00026",
                "provenance": {"source": "QĐ 4815/QĐ-BYT", "procedure": "qt19"}
            })
        else:
            hourly_schedule.append({
                "time": "09:30",
                "task": "Đánh giá tình trạng toàn thân, mức độ đau (VAS) và đáp ứng với kế hoạch điều trị ban đầu",
                "authority": "autonomous",
                "provenance": {"source": "TT 31/2021/TT-BYT"}
            })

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

        # Sắp xếp lịch theo mốc thời gian
        time_rank = {"STAT": -1, "06:00": 600, "08:00": 800, "08:45": 845, "09:30": 930, "12:00": 1200, "14:00": 1400, "16:00": 1600, "18:00": 1800, "20:00": 2000, "00:00": 2400}
        hourly_schedule.sort(key=lambda x: time_rank.get(x["time"], 9999))

        # Phân cấp chăm sóc theo Thông tư 31/2021 & TT 32/2023 (Mẫu 37/BV2 vs 38/BV2)
        from core.domain.ports import resolve_port
        kg_service = resolve_port("kg_service")
        kg_pathway = kg_service.get_nursing_pathway(diag_code) if diag_code else {}
        if not qt_id and kg_pathway.get("procedure_id"):
            qt_id = kg_pathway["procedure_id"]
        if not selected_nanda_diag and kg_pathway.get("nanda_code"):
            selected_nanda_diag = f"{kg_pathway['nanda_code']} - {kg_pathway['nanda_label']}"

        is_critical_care = bool(
            (context.vitals.get("spo2") is not None and float(context.vitals["spo2"]) < 92)
            or (context.vitals.get("sbp") is not None and float(context.vitals["sbp"]) < 90)
            or diag_code in ("I21.9", "I21.0", "I61.9", "I63.9", "A41.9", "A97.1", "K92.0", "K85.9", "E10.1")
        )
        tt32_care_level = "CAP_1" if is_critical_care else "CAP_2_3"
        tt32_form_code = "37/BV2" if is_critical_care else "38/BV2"

        retrieved_evidence: list[dict] = []
        try:
            from core.domain.ports import resolve_port
            chunks, _ = resolve_port("vector_store").retrieve_with_filter_engine(
                query=f"chăm sóc điều dưỡng {diag_code} {diag_title} {selected_nanda_diag}".strip(),
                role="nurse",
                task="care_plan",
                runtime_overrides={"icd10": diag_code, "limit": 3},
            )
            retrieved_evidence = [{"chunk_id": c.get("chunk_id"), "source_id": c.get("source_id"), "title": c.get("title"), "score": c.get("score")} for c in chunks[:3]]
        except (ImportError, OSError, RuntimeError, ValueError) as exc:
            import logging
            logging.getLogger("NursingPlannerAgent").debug("Vector retrieval skipped: %s", exc)

        return AgentResult(
            agent_id=self.agent_id,
            status="warning" if all_warnings else "ok",
            data={
                "verified_orders": checked_orders,
                "hourly_timeline": hourly_schedule,
                "disease_specific_monitoring": disease_monitoring,
                "nanda_diagnosis": selected_nanda_diag,
                "cp03_procedure": proc_data.get("quy_trinh") if proc_data else None,
                "cp03_available_diagnoses": cp03_diagnoses,
                "tt32_care_level": tt32_care_level,
                "tt32_form_code": tt32_form_code,
                "retrieved_evidence_chunks": retrieved_evidence,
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

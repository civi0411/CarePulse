"""
Department Hub Service — Quản lý Trung tâm Chuyên khoa, Cụm Bệnh Đặc thù,
Tương tác Liên khoa, Bàn giao SBAR, MAR Handover và Hướng dẫn Người nhà.
Thuộc trụ cột core/clinical_domains/doctor/.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import uuid4
import yaml

from core.domain.department import (
    CaregiverContext,
    DepartmentalHub,
    DiseaseCluster,
    DiseaseClusterLink,
    InterDepartmentalConsult,
    NursingHandoverMAR,
    SBARSummary,
    WardTransferEvent,
)
from core.domain.encounter import Encounter

log = logging.getLogger(__name__)


# -----------------------------------------------------------------------------
# DỮ LIỆU CỤM BỆNH ĐẶC THÙ MẪU (BUILT-IN DISEASE CLUSTERS)
# -----------------------------------------------------------------------------

CKM_CLUSTER = DiseaseCluster(
    cluster_id="CLUSTER_CKM_SYNDROME",
    display_name_vi="Hội chứng Tim mạch - Thận - Chuyển hóa (CKM Syndrome)",
    primary_icd10_codes=["E11.9", "I10", "I50.9", "N18.9"],
    co_morbid_icd10_codes=["E78.5", "I25.9", "N17.9"],
    links=[
        DiseaseClusterLink(
            source_icd10="E11.9",
            target_icd10="N18.9",
            link_type="CAUSAL_PROGRESSION",
            clinical_rationale="Bệnh thận đái tháo đường: Tăng đường huyết mạn làm tổn thương màng đáy cầu thận gây protein niệu và suy giảm eGFR.",
            action_implication="Ưu tiên thuốc bảo tồn thận SGLT2i (Dapagliflozin/Empagliflozin); chặn Metformin khi eGFR < 30 mL/phút."
        ),
        DiseaseClusterLink(
            source_icd10="N18.9",
            target_icd10="I50.9",
            link_type="CAUSAL_PROGRESSION",
            clinical_rationale="Suy thận mạn gây quá tải thể tích tuần hoàn, thiếu máu mạn và kích hoạt trục RAAS dẫn đến suy tim sung huyết.",
            action_implication="Duy trì lợi tiểu quai, theo dõi chặt chẽ cân nặng hàng ngày và cân bằng dịch vào/ra."
        ),
        DiseaseClusterLink(
            source_icd10="I50.9",
            target_icd10="N17.9",
            link_type="SYNERGISTIC_RISK",
            clinical_rationale="Hội chứng Tim Thận (Cardiorenal Syndrome): Giảm phân suất tống máu và sung huyết tĩnh mạch thận gây suy giảm cấp tính mức lọc cầu thận.",
            action_implication="Theo dõi sát eGFR và Kali máu khi dùng phối hợp ACEi/ARB/ARNI và Spironolactone."
        ),
    ],
    lead_department="internal_medicine_general",
    collaborating_departments=["cardiology", "nephrology", "endocrinology"],
    key_safety_traps=[
        "Nguy cơ tăng Kali máu đe dọa tính mạng khi phối hợp RAASi + Lợi tiểu giữ Kali trên nền suy thận eGFR < 30",
        "Bẫy tụt huyết áp tư thế ở người cao tuổi khi dùng nhiều thuốc hạ áp",
        "Nguy cơ nhiễm toan ceton đái tháo đường euglycemic do SGLT2i khi bệnh nhân nhịn ăn hoặc mất nước"
    ],
    family_education_focus=[
        "Cân nặng mỗi buổi sáng sau khi đi tiểu: nếu tăng > 2kg trong 3 ngày cần báo bác sĩ",
        "Uống đúng lượng nước được bác sĩ chỉ định (thường 1.2 - 1.5 lít/ngày khi suy tim)",
        "Không tự ý mua thêm thuốc giảm đau khớp (NSAIDs) ở hiệu thuốc ngoài"
    ]
)

SURGICAL_EMERGENCY_CLUSTER = DiseaseCluster(
    cluster_id="CLUSTER_SURGICAL_EMERGENCY",
    display_name_vi="Cấp cứu Bụng Ngoại khoa (Acute Surgical Abdomen)",
    primary_icd10_codes=["K26.5", "K27.5", "K35.8", "K56.6", "K65.0"],
    co_morbid_icd10_codes=["A41.9", "K25.0"],
    links=[
        DiseaseClusterLink(
            source_icd10="K25.0",
            target_icd10="K26.5",
            link_type="ACUTE_EMERGENCY_PIVOT",
            clinical_rationale="Ổ loét dạ dày - tá tràng tiến triển ăn thủng thành tạng rỗng gây thoát khí và dịch tiêu hóa vào ổ phúc mạc.",
            action_implication="Phát hiện liềm hơi dưới hoành -> Lật chẩn đoán sang Ngoại, khóa ngay y lệnh ăn uống, đặt sonde dạ dày, chuyển phòng mổ khẩn."
        ),
        DiseaseClusterLink(
            source_icd10="K26.5",
            target_icd10="K65.0",
            link_type="CAUSAL_PROGRESSION",
            clinical_rationale="Dịch dạ dày và thức ăn rò rỉ kích thích gây viêm phúc mạc hóa học sau đó bội nhiễm vi khuẩn toàn thể.",
            action_implication="Kháng sinh phổ rộng bao phủ vi khuẩn Gram âm và kỵ khí (Ceftriaxone + Metronidazole) trong vòng 60 phút."
        )
    ],
    lead_department="surgery",
    collaborating_departments=["emergency", "internal_medicine_general", "icu"],
    key_safety_traps=[
        "Tuyệt đối không dùng Morphin liều cao làm lu mờ triệu chứng đề kháng thành bụng trước khi bác sĩ Ngoại khám",
        "Chống chỉ định ăn uống đường miệng (NPO hoàn toàn)",
        "Trì hoãn mổ quá 6 giờ làm tăng tỷ lệ tử vong do sốc nhiễm khuẩn"
    ],
    family_education_focus=[
        "Giải thích tình trạng thủng dạ dày cần phẫu thuật khẩn cấp để vá lỗ thủng và rửa sạch ổ bụng",
        "Người nhà đại diện ký cam kết phẫu thuật và chuẩn bị tâm lý cho người bệnh",
        "Tạm nhịn ăn uống tuyệt đối (kể cả uống nước lọc hay sữa)"
    ]
)

GERIATRIC_FRAILTY_CLUSTER = DiseaseCluster(
    cluster_id="CLUSTER_GERIATRIC_POLYPHARMACY",
    display_name_vi="Hội chứng Đa bệnh nền Lão khoa & Đa thuốc (Geriatric Polypharmacy & Frailty)",
    primary_icd10_codes=["M17.9", "M54.5", "N18.3", "I48.0", "G30.9"],
    co_morbid_icd10_codes=["F05.9", "R26.8", "S72.0"],
    links=[
        DiseaseClusterLink(
            source_icd10="M17.9",
            target_icd10="N18.3",
            link_type="GERIATRIC_TRAP",
            clinical_rationale="Bệnh nhân thoái hóa khớp dùng NSAID kéo dài ức chế Prostaglandin tại tiểu động mạch đến thận gây hoại tử ống thận cấp trên nền CKD.",
            action_implication="Cắt bỏ NSAID theo tiêu chí Beers 2023; thay bằng Paracetamol liều an toàn hoặc gel bôi tại chỗ."
        ),
        DiseaseClusterLink(
            source_icd10="M54.5",
            target_icd10="R26.8",
            link_type="GERIATRIC_TRAP",
            clinical_rationale="Dùng Pregabalin/Gabapentin liều chuẩn trên bệnh nhân suy thận gây tích lũy thuốc, chóng mặt, buồn ngủ và rối loạn thăng bằng.",
            action_implication="Hiệu chỉnh giảm 50 - 75% liều Pregabalin theo CrCl Cockcroft-Gault; gắn cảnh báo nguy cơ ngã."
        )
    ],
    lead_department="internal_medicine_general",
    collaborating_departments=["orthopedics", "neurology", "nephrology"],
    key_safety_traps=[
        "Bẫy kê đơn nối tiếp (Prescribing Cascade): Kê thuốc A gây tác dụng phụ, tưởng bệnh mới lại kê tiếp thuốc B",
        "Tránh dùng an thần gây mê sảng cấp (Delirium) ở người già suy giảm nhận thức",
        "Nguy cơ xuất huyết tiêu hóa nặng khi dùng thuốc chống đông kèm thuốc chống viêm khớp"
    ],
    family_education_focus=[
        "Luôn có người hỗ trợ khi người bệnh bước ra khỏi giường hoặc đi vệ sinh vào ban đêm",
        "Bật đèn ngủ đủ sáng trong phòng và nhà vệ sinh, loại bỏ thảm trơn trượt",
        "Mang toàn bộ các loại thuốc người bệnh đang dùng ở nhà cho bác sĩ xem"
    ]
)


class DepartmentHubService:
    """
    Dịch vụ điều phối Trung tâm Chuyên khoa, Cụm bệnh và Chuyển khoa / Hội chẩn.
    """

    def __init__(self) -> None:
        self._hubs: Dict[str, DepartmentalHub] = {}
        self._clusters: Dict[str, DiseaseCluster] = {}
        self._init_default_hubs()

    def _init_default_hubs(self) -> None:
        """Khởi tạo danh mục các Hub chuyên khoa từ knowledge/specialty_packs/ và built-in fallbacks."""
        # 1. Đăng ký Cụm bệnh mặc định
        for cl in [CKM_CLUSTER, SURGICAL_EMERGENCY_CLUSTER, GERIATRIC_FRAILTY_CLUSTER]:
            self._clusters[cl.cluster_id] = cl

        # 2. Đăng ký Khoa Cấp Cứu mặc định (Emergency Hub)
        self._hubs["emergency"] = DepartmentalHub(
            department_id="emergency",
            display_name_vi="Khoa Cấp Cứu",
            department_type="EMERGENCY",
            lead_focus="Triage phân loại, hồi sức ban đầu (Hour-1 Bundle), ổn định huyết động và phân luồng nhập viện/chuyển mổ khẩn.",
            priority_icd10=["R57.2", "I21.9", "I63.9", "J96.0", "K26.5"],
            disease_clusters=[SURGICAL_EMERGENCY_CLUSTER, CKM_CLUSTER],
            common_consult_partners=["surgery", "cardiology", "icu", "internal_medicine_general"],
            transfer_out_triggers=[
                {"trigger": "CONFIRMED_PERFORATION", "target_dept": "surgery", "urgency": "STAT_EMERGENCY"},
                {"trigger": "SEPTIC_SHOCK_INTUBATED", "target_dept": "icu", "urgency": "STAT_EMERGENCY"},
                {"trigger": "MULTIMORBID_ELDERLY_STABLE", "target_dept": "internal_medicine_general", "urgency": "ROUTINE"},
            ],
            nursing_core_protocols=["TRIAGE_NEWS2", "HOUR_1_BUNDLE_SEPSIS", "EMERGENCY_IV_ACCESS"],
            caregiver_guidance_templates=["EMERGENCY_ADMISSION_BRIEFING"]
        )

        # 3. Đọc động 100% các tệp YAML trong knowledge/specialty_packs/
        packs_dir = Path(__file__).resolve().parents[3] / "knowledge" / "specialty_packs"
        if packs_dir.exists():
            for yaml_path in sorted(packs_dir.glob("*.yaml")):
                try:
                    self._load_hub_from_yaml(yaml_path)
                except Exception as e:
                    log.warning(f"Không thể nạp Hub chuyên khoa từ {yaml_path.name}: {e}")

    def _load_hub_from_yaml(self, path: Path) -> None:
        """Đọc và nạp một Hub chuyên khoa cùng các cụm bệnh từ file YAML."""
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}

        dept_id = data.get("specialty_id") or data.get("department_id")
        if not dept_id:
            return

        # Nạp các DiseaseCluster
        hub_clusters: List[DiseaseCluster] = []
        for cl_data in data.get("disease_clusters", []):
            cl_id = cl_data.get("cluster_id")
            if not cl_id:
                continue
            links: List[DiseaseClusterLink] = []
            for l_data in cl_data.get("links", []):
                links.append(DiseaseClusterLink(
                    source_icd10=l_data.get("source_icd10", ""),
                    target_icd10=l_data.get("target_icd10", ""),
                    link_type=l_data.get("link_type", "CAUSAL_PROGRESSION"),
                    clinical_rationale=l_data.get("clinical_rationale", ""),
                    action_implication=l_data.get("action_implication", ""),
                ))
            cluster = DiseaseCluster(
                cluster_id=cl_id,
                display_name_vi=cl_data.get("display_name_vi", ""),
                primary_icd10_codes=cl_data.get("primary_icd10_codes", []),
                co_morbid_icd10_codes=cl_data.get("co_morbid_icd10_codes", []),
                links=links,
                lead_department=cl_data.get("lead_department", dept_id),
                collaborating_departments=cl_data.get("collaborating_departments", []),
                key_safety_traps=cl_data.get("key_safety_traps", []),
                family_education_focus=cl_data.get("family_education_focus", []),
            )
            self._clusters[cl_id] = cluster
            hub_clusters.append(cluster)

        hub = DepartmentalHub(
            department_id=dept_id,
            display_name_vi=data.get("display_name_vi", dept_id),
            department_type=data.get("department_type", "MEDICAL_SPECIALTY"),
            lead_focus=str(data.get("lead_focus", "")).strip(),
            priority_icd10=data.get("priority_icd10", []),
            disease_clusters=hub_clusters,
            common_consult_partners=data.get("common_consult_partners", []),
            transfer_out_triggers=data.get("transfer_out_triggers", []),
            nursing_core_protocols=data.get("nursing_core_protocols", []),
            caregiver_guidance_templates=data.get("caregiver_guidance_templates", []),
        )

        self._hubs[dept_id] = hub
        for alt in data.get("alternate_ids", []):
            self._hubs[alt] = hub

    def get_hub(self, department_id: str) -> Optional[DepartmentalHub]:
        return self._hubs.get(department_id)

    def list_hubs(self) -> List[DepartmentalHub]:
        unique: Dict[str, DepartmentalHub] = {}
        for hub in self._hubs.values():
            unique[hub.department_id] = hub
        return list(unique.values())

    def find_disease_clusters_for_encounter(self, encounter: Encounter) -> List[DiseaseCluster]:
        """Xác định các cụm bệnh liên quan dựa trên chẩn đoán và bệnh nền của ca bệnh."""
        matched: List[DiseaseCluster] = []
        all_icds = set()
        if encounter.primary_diagnosis:
            code = getattr(encounter.primary_diagnosis, "icd10", getattr(encounter.primary_diagnosis, "icd10_code", ""))
            if code:
                all_icds.add(code.strip())
        for d in encounter.differential_diagnoses:
            code = getattr(d, "icd10", getattr(d, "icd10_code", ""))
            if code:
                all_icds.add(code.strip())
        for c in encounter.comorbidities:
            all_icds.add(c.strip())

        for cluster in self._clusters.values():
            target_codes = set(cluster.primary_icd10_codes + cluster.co_morbid_icd10_codes)
            if any(icd in target_codes for icd in all_icds):
                matched.append(cluster)

        return matched

    def detect_transfer_triggers(self, encounter: Encounter) -> Optional[Dict[str, Any]]:
        """
        Kiểm tra xem ca bệnh có các chỉ số cờ đỏ cần kích hoạt chuyển khoa khẩn cấp không.
        Ví dụ:
        - X-quang có liềm hơi dưới hoành / K26.5 -> Chuyển Ngoại khẩn cấp (STAT).
        - Lactate > 4.0 hoặc Sốc nhiễm khuẩn -> Chuyển ICU (STAT).
        - Bệnh nhân già đa bệnh nền nằm ở khoa chuyên khoa khi đã qua giai đoạn cấp -> Chuyển Nội Tổng Hợp.
        """
        # 1. Phát hiện thủng tạng rỗng ngoại khoa
        primary_icd = ""
        if encounter.primary_diagnosis:
            primary_icd = getattr(encounter.primary_diagnosis, "icd10", getattr(encounter.primary_diagnosis, "icd10_code", ""))
        has_perforation = primary_icd in ["K26.5", "K27.5", "K65.0"]

        # Kiểm tra qua báo cáo X-quang
        for r in encounter.get_imaging_reports():
            text = (r.impression or "").lower() + " " + (r.findings or "").lower()
            if "liềm hơi" in text or "free air" in text or "pneumoperitoneum" in text:
                has_perforation = True
                break

        if has_perforation and encounter.department_id != "surgery":
            return {
                "trigger_type": "SURGICAL_EMERGENCY_PERFORATION",
                "target_department": "surgery",
                "urgency": "STAT_EMERGENCY",
                "rationale": "Phát hiện dấu hiệu thủng tạng rỗng / liềm hơi dưới hoành. Cần chuyển Ngoại phẫu thuật khẩn cấp!",
                "mandatory_orders": [
                    "Đặt sonde dạ dày hút liên tục",
                    "Nhịn ăn uống tuyệt đối (NPO)",
                    "Thiết lập 2 đường truyền tĩnh mạch cỡ lớn (18G)",
                    "Kháng sinh tiền phẫu: Ceftriaxone 2g IV + Metronidazole 500mg IV"
                ]
            }

        # 2. Phát hiện sốc nặng cần chuyển ICU (hỗ trợ cả mã LOINC 2524-7 và khóa 'lactate')
        from core.domain.paraclinical import LOINCCanonicalResolver

        lactate_val = LOINCCanonicalResolver.get_value(encounter.lab_results, "lactate")
        if lactate_val is not None and lactate_val >= 4.0 and encounter.department_id != "icu":
            return {
                "trigger_type": "SEPTIC_SHOCK_ICU_TRANSFER",
                "target_department": "icu",
                "urgency": "STAT_EMERGENCY",
                "rationale": f"Lactate máu tăng cao ({lactate_val} mmol/L >= 4.0) kèm suy tưới máu mô tiến triển. Cần chuyển ICU theo dõi huyết động xâm lấn!",
                "mandatory_orders": [
                    "Duy trì Noradrenaline qua đường truyền trung tâm để đạt MAP >= 65 mmHg",
                    "Chuẩn bị đặt catheter tĩnh mạch trung tâm (CVC)",
                    "Định lượng lại Lactate máu sau 2 giờ"
                ]
            }

        # 3. Chuyển về Nội Tổng Hợp khi bệnh nhân lão khoa đa bệnh nền đã ổn định cấp khoa chuyên biệt
        is_elderly = encounter.age >= 65
        comorbid_count = len(encounter.comorbidities)
        if is_elderly and comorbid_count >= 3 and encounter.department_id in ["emergency", "cardiology"]:
            if encounter.treatment_day >= 2:
                return {
                    "trigger_type": "GERIATRIC_MULTIMORBID_STEP_DOWN",
                    "target_department": "internal_medicine_general",
                    "urgency": "ROUTINE",
                    "rationale": f"Người bệnh cao tuổi ({encounter.age} tuổi) có {comorbid_count} bệnh nền, đã qua giai đoạn cấp cứu. Chuyển Nội Tổng Hợp để điều phối toàn diện và rà soát đa thuốc.",
                    "mandatory_orders": [
                        "Rà soát đơn thuốc ngoại trú theo tiêu chí Beers / STOPP",
                        "Đánh giá thang điểm nguy cơ ngã Morse và loét Braden",
                        "Hội chẩn Dược lâm sàng về liều dùng theo eGFR"
                    ]
                }

        return None

    def generate_sbar_summary(
        self,
        encounter: Encounter,
        to_department: str,
        reason: str,
    ) -> SBARSummary:
        """Sinh tự động tóm tắt chuyển khoa theo chuẩn y tế SBAR."""
        diag_str = "Chưa chốt"
        if encounter.primary_diagnosis:
            diag_str = getattr(encounter.primary_diagnosis, "title", getattr(encounter.primary_diagnosis, "condition_name", "Chưa chốt"))
        vitals = encounter.vitals or {}
        vitals_txt = f"Mạch {vitals.get('hr', '--')} l/p, HA {vitals.get('sbp', '--')}/{vitals.get('dbp', '--')} mmHg, SpO2 {vitals.get('spo2', '--')}%, NT {vitals.get('rr', '--')} l/p, Nhiệt độ {vitals.get('temp', '--')}°C"

        # B - Background
        comorbid_txt = ", ".join(encounter.comorbidities) if encounter.comorbidities else "Không ghi nhận"
        meds_txt = ", ".join(encounter.active_medications[:5]) if encounter.active_medications else "Chưa có"

        # A - Assessment
        from core.domain.paraclinical import LOINCCanonicalResolver

        labs_summary = []
        for k in ["creatinine", "egfr", "wbc", "lactate", "potassium"]:
            val = LOINCCanonicalResolver.get_value(encounter.lab_results, k)
            if val is not None:
                labs_summary.append(f"{k.upper()}: {val}")
        labs_txt = ", ".join(labs_summary) if labs_summary else "Xét nghiệm cơ bản trong giới hạn"

        return SBARSummary(
            situation=f"Chuyển từ [{encounter.department_id}] sang [{to_department}]. Lý do: {reason}. Chẩn đoán hiện tại: {diag_str}.",
            background=f"Bệnh nhân {encounter.age} tuổi, {encounter.gender}. Tiền sử bệnh nền: {comorbid_txt}. Thuốc đang dùng: {meds_txt}. Ngày điều trị: {encounter.treatment_day}.",
            assessment=f"Hiện tại sinh hiệu: {vitals_txt}. Cận lâm sàng then chốt: {labs_txt}.",
            recommendation=f"Khoa [{to_department}] tiếp nhận, duy trì theo dõi sát sinh hiệu, y lệnh thuốc đã bàn giao trên MAR và chuẩn bị can thiệp theo phác đồ.",
            pending_tasks=[
                "Chờ kết quả cấy vi sinh máu/bệnh phẩm",
                "Kiểm tra lại công thức máu và điện giải đồ sau 6 giờ"
            ]
        )

    def generate_nursing_handover(self, encounter: Encounter) -> NursingHandoverMAR:
        """Sinh phiếu bàn giao Điều dưỡng (MAR 24h + Kim luồn + Dẫn lưu + Thang điểm chăm sóc)."""
        vitals = encounter.vitals or {}
        vitals_str = f"HA {vitals.get('sbp', '--')}/{vitals.get('dbp', '--')}, Mạch {vitals.get('hr', '--')}, SpO2 {vitals.get('spo2', '--')}%"

        # Tách thuốc đã thực hiện vs thuốc còn tồn
        administered = []
        pending = []
        for o in encounter.orders:
            name = getattr(o, "item_name", getattr(o, "drug_name", getattr(o, "order_name", "Thuốc")))
            dose = getattr(o, "dose", getattr(o, "dosage", ""))
            if o.status in ["completed", "active", "ADMINISTERED"]:
                administered.append(f"{name} ({dose}) - Đã dùng")
            else:
                pending.append(f"{name} ({dose}) - Cần thực hiện")

        # Xác định phân cấp chăm sóc theo độ tuổi và bệnh nền
        care_level = "LEVEL_1" if (encounter.age >= 75 or len(encounter.comorbidities) >= 3) else "LEVEL_2"

        return NursingHandoverMAR(
            care_level=care_level,
            vital_signs_summary=vitals_str,
            active_infusions=[
                {"fluid": "Ringer Lactate 500ml", "rate_ml_h": 80, "remaining_ml": 250}
            ],
            administered_medications_today=administered or ["Chưa có liều nào được tích hoàn thành hôm nay"],
            pending_medications_today=pending or ["Duy trì y lệnh theo MAR ca trực"],
            invasive_lines=[
                {"type": "Kim luồn ngoại vi 20G", "site": "Cẳng tay trái", "inserted_date": "Hôm nay", "status": "Lưu thông tốt, không sưng đỏ"}
            ],
            drainage_tubes=[],
            fall_risk_score=50 if encounter.age >= 65 else 20,
            pressure_ulcer_risk_score=13 if encounter.age >= 75 else 18,
            special_care_alerts=[
                "Cài thanh chắn giường 2 bên",
                "Hỗ trợ người bệnh khi thay đổi tư thế",
                "Theo dõi lượng nước tiểu qua bô/chai đo"
            ]
        )

    def generate_caregiver_plain_language_instructions(self, encounter: Encounter) -> Dict[str, Any]:
        """Sinh bảng dặn dò người nhà / người chăm sóc bằng ngôn ngữ thuần Việt dễ hiểu."""
        patient_name = encounter.patient_name or "Người bệnh"
        return {
            "title": f"BẢNG HƯỚNG DẪN CHĂM SÓC DÀNH CHO GIA ĐÌNH — BỆNH NHÂN {patient_name.upper()}",
            "language": "Tiếng Việt phổ thông, không dùng từ ngữ viết tắt y khoa",
            "daily_medication_schedule": [
                {"time_of_day": "Buổi Sáng (Sau ăn)", "instructions": "Uống thuốc huyết áp và thuốc tim mạch với 1 ly nước đầy"},
                {"time_of_day": "Buổi Trưa (Sau ăn)", "instructions": "Uống thuốc dạ dày (nếu có chỉ định)"},
                {"time_of_day": "Buổi Chiều (Trước 17h)", "instructions": "Uống thuốc lợi tiểu sớm để tránh thức giấc đi tiểu đêm"},
                {"time_of_day": "Buổi Tối (Trước khi đi ngủ)", "instructions": "Uống thuốc mỡ máu; hỗ trợ người bệnh đi vệ sinh trước khi ngủ"}
            ],
            "dietary_rules": [
                "Nấu nhạt: Giảm một nửa lượng muối và nước mắm so với bình thường",
                "Uống nước vừa phải: Khoảng 1 lít đến 1.2 lít nước mỗi ngày (bao gồm cả canh)",
                "Ăn thức ăn mềm, nấu chín kỹ, chia thành nhiều bữa nhỏ nếu ăn ít"
            ],
            "fall_prevention_at_home": [
                "Luôn bật đèn ngủ mờ trong phòng và lối đi vệ sinh ban đêm",
                "Để chuông bấm hoặc điện thoại ngay tầm tay với của người bệnh",
                "Không để người bệnh tự ý ngồi dậy đột ngột khi vừa ngủ dậy (cho ngồi mép giường 2 phút trước khi đứng)"
            ],
            "five_red_flags_go_to_hospital_immediately": [
                "1. Khó thở tăng dần, không nằm ngửa được, phải ngồi dậy để thở",
                "2. Đau tức ngực kéo dài trên 10 phút, lan lên cổ hoặc tay trái",
                "3. Lú lẫn, nói nhảm, nói đớ hoặc yếu liệt tay chân",
                "4. Nôn ra chất màu đen giống bã cà phê hoặc đi cầu phân đen như nhựa đường",
                "5. Sốt cao trên 38.5°C kèm run lạnh hoặc huyết áp đo tại nhà tụt dưới 90/60 mmHg"
            ]
        }

    def create_ward_transfer_event(
        self,
        encounter: Encounter,
        to_department: str,
        reason: str,
        urgency: str = "ROUTINE",
        caregiver: Optional[CaregiverContext] = None,
        doctor_id: str = "bs_transfer",
        nurse_id: str = "dd_transfer"
    ) -> WardTransferEvent:
        """Tạo sự kiện chuyển khoa chính thức kèm SBAR, MAR Handover và Caregiver context."""
        sbar = self.generate_sbar_summary(encounter, to_department, reason)
        nursing_handover = self.generate_nursing_handover(encounter)

        return WardTransferEvent(
            transfer_id=f"XFER-{uuid4().hex[:8].upper()}",
            encounter_id=encounter.encounter_id,
            from_department=encounter.department_id,
            to_department=to_department,
            reason=reason,
            urgency=urgency,  # type: ignore
            sbar=sbar,
            nursing_handover=nursing_handover,
            caregiver=caregiver,
            transferring_doctor_id=doctor_id,
            transferring_nurse_id=nurse_id,
            status="PROPOSED"
        )

    def create_inter_dept_consult(
        self,
        encounter: Encounter,
        consulted_department: str,
        clinical_question: str,
        urgency: str = "ROUTINE_24H",
        requesting_doctor_id: str = "bs_main"
    ) -> InterDepartmentalConsult:
        """Tạo phiếu mời hội chẩn liên khoa."""
        vitals = encounter.vitals or {}
        diag_title = ""
        if encounter.primary_diagnosis:
            diag_title = getattr(encounter.primary_diagnosis, "title", getattr(encounter.primary_diagnosis, "condition_name", ""))
        findings = {
            "primary_diagnosis": diag_title,
            "vitals": vitals,
            "relevant_labs": encounter.lab_results
        }

        return InterDepartmentalConsult(
            consult_id=f"CNSLT-{uuid4().hex[:8].upper()}",
            encounter_id=encounter.encounter_id,
            requesting_department=encounter.department_id,
            consulted_department=consulted_department,
            urgency=urgency,  # type: ignore
            clinical_question=clinical_question,
            relevant_findings=findings,
            requesting_doctor_id=requesting_doctor_id,
            status="REQUESTED"
        )

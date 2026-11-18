"""
In-Memory Encounter Repository (Pitching & Demo Adapter).
Mô phỏng cơ sở dữ liệu EMR/HIS của bệnh viện với 5 ca bệnh điển hình,
tuân thủ tuyệt đối Driven Port `EncounterRepository`.
"""
from __future__ import annotations

import copy
from typing import Dict, List, Optional

from core.domain.encounter import (
    ClinicalDiagnosis,
    ClinicalOrder,
    Encounter,
    LabValue,
    VitalSigns,
)
from core.domain.ports import EncounterRepository


class InMemoryEncounterRepository(EncounterRepository):
    """Kho lưu trữ trong bộ nhớ phục vụ pitching & demo không cần chạm hạ tầng thật."""

    def __init__(self):
        self._storage: Dict[str, Encounter] = {}
        self._seed_pitch_cases()

    def _seed_pitch_cases(self) -> None:
        """Nạp sẵn 5 ca bệnh kinh điển phục vụ thuyết trình pitching Vinmec Central Park."""
        cases = [
            # Ca 1: Viêm phổi CAP + Rung nhĩ (Ca Vàng cốt lõi)
            Encounter(
                encounter_id="enc-V2611-0042-01",
                patient_id="V2611-0042",
                patient_name="Nguyễn Văn An",
                age=67,
                gender="male",
                chief_complaint="Sốt 3 ngày, ho khạc đờm mủ đục, khó thở tăng dần",
                symptoms=["Sốt cao", "Ho đờm", "Khó thở"],
                vitals=VitalSigns(temp=38.8, hr=102, sbp=118, dbp=72, rr=26, spo2=93).to_dict(),
                active_medications=["Warfarin 3mg"],
                allergies=["Penicillin"],
                lab_results={"crp": 86.0, "wbc": 14.2, "egfr": 48.0, "inr": 2.45, "bun": 6.8},
                previous_labs={},
                primary_diagnosis=ClinicalDiagnosis(
                    icd10="J18.9",
                    title="Viêm phổi mắc phải cộng đồng",
                    is_primary=True,
                    probability=0.88,
                    source_id="src-by-cap-2020"
                ),
                treatment_day=1,
                stage="diagnosis"
            ),
            # Ca 1b: Tái khám ngoại trú ngày 7 (Longitudinal Outpatient Tracking cho ca V2611-0042)
            Encounter(
                encounter_id="enc-V2611-0042-02",
                patient_id="V2611-0042",
                patient_name="Nguyễn Văn An",
                age=67,
                gender="male",
                chief_complaint="Tái khám sau xuất viện điều trị viêm phổi, kiểm tra chức năng thận và INR",
                symptoms=["Không còn sốt", "Hết ho đờm"],
                vitals=VitalSigns(temp=36.6, hr=76, sbp=122, dbp=78, rr=18, spo2=98).to_dict(),
                active_medications=["Warfarin 2mg"],
                allergies=["Penicillin"],
                lab_results={"crp": 8.5, "wbc": 6.8, "egfr": 55.0, "inr": 2.2},
                previous_labs={"crp": 86.0, "wbc": 14.2, "egfr": 48.0},
                primary_diagnosis=ClinicalDiagnosis(
                    icd10="J18.9",
                    title="Viêm phổi mắc phải cộng đồng đã khỏi",
                    is_primary=True,
                    probability=0.99,
                    source_id="src-by-cap-2020"
                ),
                treatment_day=7,
                stage="discharge"
            ),
            # Ca 2: Đợt cấp COPD (J44.1)
            Encounter(
                encounter_id="enc-V2611-0088-01",
                patient_id="V2611-0088",
                patient_name="Trần Thị Mai",
                age=71,
                gender="female",
                chief_complaint="Khó thở thì thở ra, co kéo cơ hô hấp phụ, đờm đặc khó khạc",
                symptoms=["Khó thở thì thở ra", "Thở khò khè", "Tăng tiết đờm"],
                vitals=VitalSigns(temp=37.2, hr=96, sbp=135, dbp=85, rr=28, spo2=90).to_dict(),
                active_medications=["Salbutamol xịt", "Seretide 25/250"],
                allergies=[],
                lab_results={"crp": 22.0, "wbc": 11.5, "egfr": 65.0, "pco2": 52.0},
                primary_diagnosis=ClinicalDiagnosis(
                    icd10="J44.1",
                    title="Đợt cấp bệnh phổi tắc nghẽn mạn tính",
                    is_primary=True,
                    probability=0.92,
                    source_id="src-by-copd-2020"
                ),
                treatment_day=1,
                stage="treatment"
            ),
            # Ca 3: Nghi nhiễm khuẩn huyết (Sepsis A41.9)
            Encounter(
                encounter_id="enc-V2611-0105-01",
                patient_id="V2611-0105",
                patient_name="Lê Hoàng Nam",
                age=54,
                gender="male",
                chief_complaint="Sốt rét run, tụt huyết áp, lơ mơ",
                symptoms=["Sốt rét run", "Tụt huyết áp", "Rối loạn ý thức"],
                vitals=VitalSigns(temp=39.5, hr=124, sbp=85, dbp=50, rr=30, spo2=91).to_dict(),
                active_medications=[],
                allergies=[],
                lab_results={"lactate": 4.2, "procalcitonin": 12.8, "wbc": 21.0, "platelets": 95.0},
                primary_diagnosis=ClinicalDiagnosis(
                    icd10="A41.9",
                    title="Nhiễm khuẩn huyết chưa xác định",
                    is_primary=True,
                    probability=0.85,
                    source_id="src-surviving-sepsis-2021"
                ),
                treatment_day=1,
                stage="intake"
            ),
            # Ca 4: Hậu phẫu thay khớp háng (Z96.6)
            Encounter(
                encounter_id="enc-V2611-0142-01",
                patient_id="V2611-0142",
                patient_name="Phạm Thị Lan",
                age=62,
                gender="female",
                chief_complaint="Hậu phẫu ngày 2, đau vết mổ vừa, cần tập phục hồi chức năng",
                symptoms=["Đau vết mổ", "Hạn chế vận động"],
                vitals=VitalSigns(temp=37.0, hr=78, sbp=125, dbp=75, rr=18, spo2=98).to_dict(),
                active_medications=["Paracetamol 1g IV", "Enoxaparin 40mg SC"],
                allergies=["Tramadol"],
                lab_results={"hemoglobin": 105.0, "platelets": 210.0},
                primary_diagnosis=ClinicalDiagnosis(
                    icd10="Z96.6",
                    title="Tình trạng có khớp háng nhân tạo",
                    is_primary=True,
                    probability=0.99,
                    source_id="src-vn-ortho-guide"
                ),
                treatment_day=2,
                stage="monitoring"
            ),
            # Ca 5: Xuất viện an toàn sau điều trị CAP (J18.9)
            Encounter(
                encounter_id="enc-V2611-0199-01",
                patient_id="V2611-0199",
                patient_name="Vũ Đình Toàn",
                age=69,
                gender="male",
                chief_complaint="Hết sốt 3 ngày, ăn uống tốt, chuẩn bị làm thủ tục xuất viện",
                symptoms=[],
                vitals=VitalSigns(temp=36.6, hr=74, sbp=120, dbp=78, rr=18, spo2=98).to_dict(),
                active_medications=["Cefuroxime 500mg PO", "Warfarin 2mg"],
                allergies=[],
                lab_results={"crp": 12.0, "wbc": 7.2, "inr": 2.2},
                previous_labs={"crp": 78.0, "wbc": 15.6},
                primary_diagnosis=ClinicalDiagnosis(
                    icd10="J18.9",
                    title="Viêm phổi mắc phải cộng đồng đã ổn định",
                    is_primary=True,
                    probability=0.99,
                    source_id="src-by-cap-2020"
                ),
                treatment_day=5,
                stage="discharge"
            )
        ]

        for c in cases:
            self._storage[c.encounter_id] = c

    def get_by_id(self, encounter_id: str) -> Optional[Encounter]:
        enc = self._storage.get(encounter_id)
        return copy.deepcopy(enc) if enc else None

    def get_by_patient_id(self, patient_id: str) -> List[Encounter]:
        return [
            copy.deepcopy(e)
            for e in self._storage.values()
            if e.patient_id == patient_id
        ]

    def save(self, encounter: Encounter) -> None:
        self._storage[encounter.encounter_id] = copy.deepcopy(encounter)

    def list_encounters(self, limit: int = 50) -> List[Encounter]:
        return [copy.deepcopy(e) for e in list(self._storage.values())[:limit]]


# Singleton instance dùng chung
encounter_repository: EncounterRepository = InMemoryEncounterRepository()


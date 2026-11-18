"""
Domain Ports (Driven and Driving Interfaces).
Thiết lập các cổng giao tiếp trừu tượng (Ports) tuân thủ kiến trúc Hexagonal / Clean Architecture.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List, Optional

from core.domain.encounter import Encounter


class EncounterRepository(ABC):
    """
    Driven Port: Lưu trữ và truy xuất hồ sơ bệnh án (Encounter).
    Các adapter cụ thể:
    - InMemoryEncounterRepository: Phục vụ demo/pitching với dữ liệu giả lập.
    - SqliteEncounterRepository: Sandbox lưu trữ cục bộ.
    - HisFhirEncounterRepository: Tích hợp với hệ thống HIS/EMR thực tế qua chuẩn HL7 FHIR.
    """

    @abstractmethod
    def get_by_id(self, encounter_id: str) -> Optional[Encounter]:
        """Truy xuất một đợt khám/điều trị theo mã ID."""
        pass

    @abstractmethod
    def get_by_patient_id(self, patient_id: str) -> List[Encounter]:
        """Truy xuất toàn bộ các đợt khám/điều trị của một người bệnh theo mã patient_id (theo dõi dọc/longitudinal tracking)."""
        pass

    @abstractmethod
    def save(self, encounter: Encounter) -> None:
        """Lưu hoặc cập nhật hồ sơ đợt khám."""
        pass

    @abstractmethod
    def list_encounters(self, limit: int = 50) -> List[Encounter]:
        """Danh sách các đợt khám gần nhất."""
        pass


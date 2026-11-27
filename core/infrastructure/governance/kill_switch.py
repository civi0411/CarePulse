"""
Kill Switch Governance Engine — Công Tắc Kiểm Soát Tính Năng An Toàn Độc Lập.
Tuân thủ Clean Architecture (Infrastructure / Governance Layer):
1. Zero-Downtime Hot Reload: Bật/tắt tức thì các tính năng lâm sàng mà không cần khởi động lại dịch vụ.
2. Independent Feature Knobs:
   - `enable_llm_lane2`: Bật/tắt Làn 2 (LLM sinh Claim Plan / giải thích ca). Khi tắt, hệ thống chạy 100% Làn 1 tiền định.
   - `enable_mar_soft_hold`: Bật/tắt tính năng hoãn cữ MAR mềm của Điều dưỡng.
   - `enable_tier_c_vision`: Bật/tắt tiếp nhận phân loại AI Vision (Tier C). Khi tắt, chỉ nhận Tier A/B certified.
   - `enable_two_lane_orders`: Bật/tắt luồng Two-Lane Orders (1 chữ ký Bác sĩ điều trị chốt y lệnh tức thì).
   - `global_maintenance_bypass`: Chế độ bảo trì hệ thống toàn cục (đóng băng mọi gợi ý AI, chuyển sang Read-Only Pass-Through).
3. Thread-Safe & Immutable Audit Trail: Mọi thao tác đổi trạng thái đều ghi nhận người thực hiện, lý do và timestamp.
"""

from __future__ import annotations

import json
import logging
import os
import threading
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class SwitchAuditEntry:
    feature_name: str
    old_value: bool
    new_value: bool
    updated_by: str
    reason: str
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class KillSwitchManager:
    """Quản lý các công tắc ngắt khẩn cấp an toàn hệ thống (Kill Switches)."""

    DEFAULT_FLAGS: Dict[str, bool] = {
        "enable_llm_lane2": True,
        "enable_mar_soft_hold": True,
        "enable_tier_c_vision": True,
        "enable_two_lane_orders": True,
        "enable_experimental_rd": False,
        "global_maintenance_bypass": False,
    }

    DESCRIPTIONS: Dict[str, str] = {
        "enable_llm_lane2": "Cho phép Làn 2 (LLM sinh giải thích, Claim Plan). Tắt -> 100% Làn 1 Tiền định.",
        "enable_mar_soft_hold": "Cho phép Điều dưỡng hoãn cữ MAR có lý do chuyên môn.",
        "enable_tier_c_vision": "Cho phép TurnEngine tiếp nhận kết quả AI Vision X-quang/ECG (Tier C).",
        "enable_two_lane_orders": "Cho phép Bác sĩ điều trị ký chốt Y lệnh trực tiếp mở khóa MAR 24h.",
        "enable_experimental_rd": "Nhánh R&D thử nghiệm (Conformal Gate, Prescribing Cascade, Early Warning) — TẮT mặc định ở Pilot.",
        "global_maintenance_bypass": "Chế độ bảo trì toàn cục: Đóng băng AI, chuyển giao diện sang Read-Only.",
    }

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._flags: Dict[str, bool] = {}
        self._audit_log: List[SwitchAuditEntry] = []
        self._load_initial_env()

    def _load_initial_env(self) -> None:
        """Đọc cờ khởi tạo từ biến môi trường CAREPULSE_KILL_SWITCH_* hoặc mặc định."""
        with self._lock:
            for key, default_val in self.DEFAULT_FLAGS.items():
                env_key = f"CAREPULSE_KILL_SWITCH_{key.upper()}"
                env_val = os.getenv(env_key)
                if env_val is not None:
                    parsed = env_val.strip().lower() in ("1", "true", "yes", "on")
                    self._flags[key] = parsed
                else:
                    self._flags[key] = default_val

    def is_enabled(self, feature_name: str) -> bool:
        """Kiểm tra một tính năng có đang được kích hoạt hay không."""
        with self._lock:
            # Nếu đang ở chế độ bảo trì toàn cục (global_maintenance_bypass)
            # Mọi tính năng AI và can thiệp đều bị vô hiệu hóa (ngoại trừ chính cờ bypass)
            if feature_name != "global_maintenance_bypass" and self._flags.get("global_maintenance_bypass", False):
                return False
            return self._flags.get(feature_name, self.DEFAULT_FLAGS.get(feature_name, False))

    def set_switch(
        self,
        feature_name: str,
        enabled: bool,
        updated_by: str = "system",
        reason: str = "Operational update",
    ) -> bool:
        """
        Bật/tắt một công tắc kiểm soát và ghi nhận nhật ký kiểm toán.
        Trả về True nếu giá trị thực sự thay đổi.
        """
        with self._lock:
            if feature_name not in self.DEFAULT_FLAGS:
                raise KeyError(f"Feature '{feature_name}' không nằm trong danh mục Kill Switch quy chuẩn.")

            old_val = self._flags.get(feature_name, self.DEFAULT_FLAGS[feature_name])
            if old_val == enabled:
                return False

            self._flags[feature_name] = enabled
            entry = SwitchAuditEntry(
                feature_name=feature_name,
                old_value=old_val,
                new_value=enabled,
                updated_by=updated_by,
                reason=reason,
            )
            self._audit_log.append(entry)
            return True

    def get_all_switches(self) -> Dict[str, Dict[str, Any]]:
        """Trả về toàn bộ trạng thái công tắc kèm mô tả chức năng."""
        with self._lock:
            result: Dict[str, Dict[str, Any]] = {}
            for k in self.DEFAULT_FLAGS:
                result[k] = {
                    "enabled": self.is_enabled(k),
                    "raw_state": self._flags.get(k, self.DEFAULT_FLAGS[k]),
                    "description": self.DESCRIPTIONS.get(k, ""),
                }
            return result

    def get_audit_trail(self) -> List[Dict[str, Any]]:
        """Lấy toàn bộ lịch sử thay đổi cờ kiểm soát."""
        with self._lock:
            return [asdict(e) for e in self._audit_log]

    def reset_defaults(self) -> None:
        """Khôi phục trạng thái mặc định của toàn bộ công tắc."""
        with self._lock:
            for k, v in self.DEFAULT_FLAGS.items():
                if self._flags.get(k) != v:
                    self.set_switch(k, v, updated_by="system", reason="Reset to default settings")

    def save_state(self, file_path: Union[str, Path]) -> None:
        """Lưu trạng thái công tắc ra tệp JSON để duy trì qua các lần khởi động lại."""
        p = Path(file_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            data = {
                "flags": self._flags,
                "saved_at": datetime.now(timezone.utc).isoformat(),
                "audit_trail": [asdict(e) for e in self._audit_log[-50:]],
            }
            p.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    def load_state(self, file_path: Union[str, Path]) -> bool:
        """Nạp trạng thái công tắc từ tệp JSON đã lưu."""
        p = Path(file_path)
        if not p.exists():
            return False
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            flags = data.get("flags", {})
            with self._lock:
                for k, v in flags.items():
                    if k in self.DEFAULT_FLAGS:
                        self._flags[k] = bool(v)
            return True
        except Exception as exc:
            logging.getLogger("KillSwitch").warning("Failed loading KillSwitch state from %s: %s", p, exc)
            return False


# Singleton toàn cục dùng chung cho toàn bộ ứng dụng
kill_switch = KillSwitchManager()


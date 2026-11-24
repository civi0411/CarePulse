"""
Wave D Test Suite: Concurrency Lock per Encounter & Alert Fatigue Policy.

Kiểm chứng các năng lực kỹ thuật và an toàn trong Wave D:
1. EncounterSerialExecutor:
   - Cô lập luồng tuần tự theo từng ca bệnh (Per-Encounter Mutex Lock).
   - Ngăn chặn race condition giữa Bác sĩ duyệt y lệnh và Điều dưỡng cập nhật MAR.
   - Các ca bệnh khác nhau chạy song song không bị nghẽn (Non-blocking cross-encounter).
   - Tự động dọn dẹp lock reference sau khi hoàn thành.
2. AlertFatiguePolicy:
   - Phân tầng 4 cấp độ cảnh báo y tế chuẩn mực:
     + Level 1: Hard Stop (Không thể ghi đè)
     + Level 2: Interruptive (Yêu cầu lý do lâm sàng)
     + Level 3: Inline (Badge/nhắc nhở mềm)
     + Level 4: Silent Audit (Ghi log ngầm)
   - Kiểm soát ngân sách cảnh báo (Alert Budget) và gom nhóm cảnh báo cùng cơ chế.
"""
import asyncio
import pytest

from core.infrastructure.concurrency import EncounterSerialExecutor
from core.clinical_domains.alert_fatigue_policy import (
    AlertFatiguePolicy,
    AlertSeverityLevel,
    alert_fatigue_policy,
)


@pytest.mark.asyncio
async def test_encounter_serial_executor_mutual_exclusion():
    """Kiểm tra 5 tasks đồng thời trên cùng một ca bệnh thực thi tuần tự tuyệt đối."""
    executor = EncounterSerialExecutor()
    encounter_id = "ENC-CONCUR-TEST-01"

    execution_order = []
    shared_counter = 0

    async def worker(task_id: int):
        nonlocal shared_counter
        async with executor.lock(encounter_id):
            execution_order.append(f"start_{task_id}")
            current = shared_counter
            await asyncio.sleep(0.01)  # Giả lập thời gian xử lý I/O hoặc DB update
            shared_counter = current + 1
            execution_order.append(f"end_{task_id}")

    # Khởi chạy 5 tasks đồng thời
    await asyncio.gather(*(worker(i) for i in range(5)))

    # Kiểm tra counter tăng chính xác 5 lần không bị mất dữ liệu (Lost Update)
    assert shared_counter == 5
    assert len(execution_order) == 10

    # Kiểm tra không có task nào xen ngang vào giữa start và end của task khác
    for i in range(0, 10, 2):
        start_item = execution_order[i]
        end_item = execution_order[i + 1]
        t_id = start_item.split("_")[1]
        assert end_item == f"end_{t_id}"

    # Sau khi chạy xong, bộ đếm lock phải được dọn dẹp về 0
    assert executor.active_locks_count == 0


@pytest.mark.asyncio
async def test_encounter_serial_executor_independent_encounters():
    """Kiểm tra các ca bệnh khác nhau có thể chạy song song độc lập mà không chờ nhau."""
    executor = EncounterSerialExecutor()

    enc_a = "ENC-ALPHA"
    enc_b = "ENC-BETA"

    timeline = []

    async def worker_a():
        async with executor.lock(enc_a):
            timeline.append("start_a")
            await asyncio.sleep(0.03)
            timeline.append("end_a")

    async def worker_b():
        async with executor.lock(enc_b):
            timeline.append("start_b")
            await asyncio.sleep(0.01)
            timeline.append("end_b")

    await asyncio.gather(worker_a(), worker_b())

    # Task B chạy nhanh hơn (0.01s) nên kết thúc trước Task A (0.03s), chứng tỏ chạy song song
    assert timeline.index("start_b") < timeline.index("end_a")
    assert timeline.index("end_b") < timeline.index("end_a")
    assert executor.active_locks_count == 0


def test_alert_fatigue_policy_4_levels_classification():
    """Kiểm tra phân tầng chuẩn 4 cấp độ cảnh báo an toàn y tế."""
    policy = AlertFatiguePolicy()

    # 1. Level 1: Hard Stop (DDI tử vong, chống chỉ định tuyệt đối)
    raw_hstop = {
        "severity": "CRITICAL",
        "type": "CONTRAINDICATION",
        "message": "Chống chỉ định tuyệt đối: Nguy cơ xoắn đỉnh và tử vong khi dùng đồng thời Amiodarone và Levofloxacin",
    }
    assert policy.classify_severity(raw_hstop) == AlertSeverityLevel.LEVEL_1_HARD_STOP

    # 2. Level 2: Interruptive (Chỉnh liều eGFR)
    raw_renal = {
        "severity": "MAJOR",
        "type": "RENAL_ADJUSTMENT",
        "message": "eGFR = 28 mL/phút: Cần chỉnh liều Enoxaparin xuống 1mg/kg mỗi 24 giờ",
    }
    assert policy.classify_severity(raw_renal) == AlertSeverityLevel.LEVEL_2_INTERRUPTIVE

    # 3. Level 3: Inline (Nhắc nhở theo dõi sinh hiệu)
    raw_inline = {
        "severity": "MODERATE",
        "type": "MONITORING_REMINDER",
        "message": "Theo dõi nồng độ Kali máu sau khi khởi động Spironolactone",
    }
    assert policy.classify_severity(raw_inline) == AlertSeverityLevel.LEVEL_3_INLINE

    # 4. Level 4: Silent Audit (Lưu ý nhẹ)
    raw_silent = {
        "severity": "MINOR",
        "type": "THEORETICAL_INTERACTION",
        "message": "Tương tác nhẹ không có ý nghĩa lâm sàng đáng kể",
    }
    assert policy.classify_severity(raw_silent) == AlertSeverityLevel.LEVEL_4_SILENT_AUDIT


def test_alert_fatigue_policy_budget_and_deduplication():
    """Kiểm tra chính sách giới hạn ngân sách tối đa 3 cảnh báo ngắt quãng."""
    policy = AlertFatiguePolicy(max_interruptive_budget=3)

    raw_alerts = [
        {"id": "a1", "category": "DDI", "severity": "CRITICAL", "message": "Chống chỉ định tử vong Metformin toan lactic"},
        {"id": "a2", "category": "RENAL", "severity": "MAJOR", "message": "Chỉnh liều Cefuroxime theo eGFR"},
        {"id": "a3", "category": "HEPATIC", "severity": "MAJOR", "message": "Chống chỉ định Paracetamol suy gan nặng"},
        {"id": "a4", "category": "DDI_MAJOR", "severity": "MAJOR", "message": "Tương tác Clopidogrel và Omeprazole"},
        {"id": "a5", "category": "ANTICOAG", "severity": "MAJOR", "message": "Chỉnh liều Enoxaparin theo eGFR < 30"},
        {"id": "a6", "category": "ELECTROLYTE", "severity": "MAJOR", "message": "Nguy cơ xoắn đỉnh khi dùng kèm thuốc kéo dài QT"},
        {"id": "a7", "category": "MONITORING", "severity": "MODERATE", "message": "Theo dõi huyết áp định kỳ"},
        {"id": "a8", "category": "THEORETICAL", "severity": "MINOR", "message": "Tương tác dược lực học nhẹ"},
    ]

    result = policy.triage_alerts(raw_alerts)

    assert result.total_raw_alerts == 8
    assert result.has_hard_stop is True
    assert len(result.hard_stops) == 1

    # Nhóm Interruptive bị chặn lại ở mức tối đa ngân sách (<= 3)
    assert len(result.interruptive_alerts) <= 3
    # Các cảnh báo tràn ngân sách được đẩy nhẹ nhàng xuống tầng Inline
    assert result.suppressed_count > 0
    assert len(result.inline_alerts) >= 1
    assert len(result.silent_audit_logs) >= 1

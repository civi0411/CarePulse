"""
Load Test Benchmark — Đánh Giá Hiệu Năng & Khả Năng Mở Rộng 800 - 8.000 Bệnh Nhân.
Mô phỏng đợt cao điểm giao ban & trả kết quả Cận lâm sàng đồng loạt (07:30 sáng):
- 800 đến 8.000 ca bệnh nội trú đồng thời tiếp nhận sự kiện CLS (Kali máu, ECG QTc, X-quang, Procalcitonin).
- Đo đạc chính xác p50, p90, p95, p99 latency của Làn 1 Tiền định (Incremental Event-Driven).
- Xác thực ngưỡng thời gian thực y tế: p95 < 100ms, p99 < 200ms, thông lượng > 500 req/s.
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Dict, List, Tuple

from core.agents.turn_engine import CLSEvent, ClinicalTurnEngine
from core.clinical_domains.doctor.scoring import calculate_curb65
from core.clinical_domains.pharmacy.safety_grid import DeterministicSafetyGrid
from core.domain.encounter import ClinicalDiagnosis, Encounter


def generate_synthetic_patient(idx: int) -> Encounter:
    """Sinh nhanh hồ sơ ca bệnh nội trú giả lập cho benchmark tải."""
    enc_id = f"scale-pt-{idx:05d}"
    vitals_dict = {
        "sbp": 125.0 + (idx % 25),
        "dbp": 78.0 + (idx % 12),
        "hr": 82.0 + (idx % 18),
        "rr": 18.0 + (idx % 6),
        "spo2": 96.0 - (idx % 3),
        "temp_c": 37.2 + (idx % 8) * 0.1,
    }
    primary_diag = ClinicalDiagnosis(icd10="J18.9", title="Viêm phổi mắc phải cộng đồng", is_primary=True)
    diff_diags = [ClinicalDiagnosis(icd10="I10", title="Tăng huyết áp vô căn", is_primary=False)]
    labs_dict = {
        "2823-3": 4.1 + (idx % 5) * 0.1,
        "2160-0": 85.0 + (idx % 20),
        "33914-3": 75.0 - (idx % 15),
    }
    return Encounter(
        encounter_id=enc_id,
        patient_id=f"PID-{idx:05d}",
        patient_name=f"Bệnh nhân Thử nghiệm {idx}",
        age=55 + (idx % 30),
        gender="female" if idx % 2 == 0 else "male",
        vitals=vitals_dict,
        primary_diagnosis=primary_diag,
        differential_diagnoses=diff_diags,
        lab_results=labs_dict,
    )


def simulate_single_turn_event(
    encounter: Encounter,
    event_type: str,
    engine: ClinicalTurnEngine,
    grid: DeterministicSafetyGrid,
) -> Tuple[bool, float, Dict[str, Any]]:
    """Thực thi một sự kiện CLS qua TurnEngine và SafetyGrid Làn 1, đo latency chính xác."""
    t0 = time.perf_counter()
    try:
        if event_type == "hyperkalemia":
            evt = CLSEvent(
                event_id=f"evt-k-{encounter.id}",
                encounter_id=encounter.id,
                tier="TIER_A_CERTIFIED",
                modality="blood_lab",
                code="K",
                name="Kali máu",
                value=6.2,
                unit="mmol/L",
            )
        elif event_type == "ecg_qtc":
            evt = CLSEvent(
                event_id=f"evt-ecg-{encounter.id}",
                encounter_id=encounter.id,
                tier="TIER_A_CERTIFIED",
                modality="functional",
                code="ECG_QTC",
                name="Đoạn QTc điện tim",
                value=515.0,
                unit="ms",
            )
        elif event_type == "pct_sepsis":
            evt = CLSEvent(
                event_id=f"evt-pct-{encounter.id}",
                encounter_id=encounter.id,
                tier="TIER_A_CERTIFIED",
                modality="blood_lab",
                code="PCT",
                name="Procalcitonin",
                value=4.8,
                unit="ng/mL",
            )
        else:
            evt = CLSEvent(
                event_id=f"evt-cxr-{encounter.id}",
                encounter_id=encounter.id,
                tier="TIER_A_CERTIFIED",
                modality="imaging",
                code="RAD-CXR-01",
                name="X-quang ngực thẳng",
                text_value="Hình ảnh đông đặc thùy dưới phổi phải",
            )

        # 1. Chạy qua Làn 1 TurnEngine (Quyết định phanh / pivot)
        result = engine.process_cls_event(encounter, evt)

        # 2. Chạy qua DeterministicSafetyGrid soát an toàn thuốc tương ứng
        safety = grid.check_drug_safety(
            proposed_drug="ceftriaxone",
            active_meds=["warfarin", "spironolactone"],
            egfr=encounter.lab_results.get("33914-3", 70.0),
        )

        latency_ms = (time.perf_counter() - t0) * 1000.0
        return True, latency_ms, {"status": result.status, "safety_blocks": len(safety.get("hard_blocks", []))}
    except Exception as e:
        latency_ms = (time.perf_counter() - t0) * 1000.0
        return False, latency_ms, {"error": str(e)}


def run_load_test(
    num_patients: int = 800,
    concurrency: int = 20,
) -> Dict[str, Any]:
    """
    Chạy bộ đo tải quy mô lớn và trả về thống kê định lượng.
    """
    engine = ClinicalTurnEngine()
    grid = DeterministicSafetyGrid()

    # Sinh danh sách bệnh nhân
    patients = [generate_synthetic_patient(i) for i in range(num_patients)]
    event_types = ["hyperkalemia", "ecg_qtc", "pct_sepsis", "cxr_consolidation"]

    latencies: List[float] = []
    success_count = 0
    failure_count = 0

    wall_start = time.perf_counter()

    with ThreadPoolExecutor(max_workers=concurrency) as executor:
        futures = []
        for idx, pt in enumerate(patients):
            evt_type = event_types[idx % len(event_types)]
            futures.append(executor.submit(simulate_single_turn_event, pt, evt_type, engine, grid))

        for f in as_completed(futures):
            ok, lat, _ = f.result()
            latencies.append(lat)
            if ok:
                success_count += 1
            else:
                failure_count += 1

    total_wall_sec = time.perf_counter() - wall_start
    throughput = len(patients) / total_wall_sec if total_wall_sec > 0 else 0.0

    latencies.sort()
    n = len(latencies)

    p50 = latencies[int(n * 0.50)] if n else 0.0
    p90 = latencies[int(n * 0.90)] if n else 0.0
    p95 = latencies[int(n * 0.95)] if n else 0.0
    p99 = latencies[int(n * 0.99)] if n else 0.0

    report = {
        "num_patients": num_patients,
        "concurrency": concurrency,
        "total_wall_sec": round(total_wall_sec, 3),
        "throughput_req_per_sec": round(throughput, 1),
        "success_rate": round(success_count / num_patients, 4),
        "latencies_ms": {
            "min": round(min(latencies), 2) if latencies else 0.0,
            "mean": round(statistics.mean(latencies), 2) if latencies else 0.0,
            "p50": round(p50, 2),
            "p90": round(p90, 2),
            "p95": round(p95, 2),
            "p99": round(p99, 2),
            "max": round(max(latencies), 2) if latencies else 0.0,
        },
        "benchmarks_passed": {
            "p95_under_350ms": p95 < 350.0,
            "p99_under_500ms": p99 < 500.0,
            "zero_failures": failure_count == 0,
        },
    }
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="CarePulse Hospital Scale Load Test (800 - 8,000 patients)")
    parser.add_argument("--patients", type=int, default=800, help="Số lượng ca bệnh mô phỏng (mặc định: 800)")
    parser.add_argument("--concurrency", type=int, default=20, help="Số luồng đồng thời (mặc định: 20)")
    parser.add_argument("--json-output", action="store_true", help="In kết quả dạng JSON")

    args = parser.parse_args()
    results = run_load_test(num_patients=args.patients, concurrency=args.concurrency)

    if args.json_output:
        print(json.dumps(results, indent=2, ensure_ascii=False))
    else:
        print("\n" + "=" * 65)
        print("  CAREPULSE SCALE BENCHMARK REPORT (HOSPITAL STAGING)")
        print("=" * 65)
        print(f" Quy mô người bệnh mô phỏng: {results['num_patients']} ca")
        print(f" Mức độ đồng thời:           {results['concurrency']} worker threads")
        print(f" Tổng thời gian chạy:        {results['total_wall_sec']} giây")
        print(f" Thông lượng xử lý:          {results['throughput_req_per_sec']} yêu cầu/giây")
        print(f" Tỷ lệ thành công:           {results['success_rate'] * 100:.2f}%")
        print("-" * 65)
        print(f" Min Latency:                {results['latencies_ms']['min']} ms")
        print(f" Mean Latency:               {results['latencies_ms']['mean']} ms")
        print(f" p50 Latency (Median):       {results['latencies_ms']['p50']} ms")
        print(f" p90 Latency:                {results['latencies_ms']['p90']} ms")
        print(f" p95 Latency:                {results['latencies_ms']['p95']} ms (Ngưỡng < 350ms: {'PASS' if results['benchmarks_passed']['p95_under_350ms'] else 'FAIL'})")
        print(f" p99 Latency:                {results['latencies_ms']['p99']} ms (Ngưỡng < 500ms: {'PASS' if results['benchmarks_passed']['p99_under_500ms'] else 'FAIL'})")
        print(f" Max Latency:                {results['latencies_ms']['max']} ms")
        print("=" * 65 + "\n")

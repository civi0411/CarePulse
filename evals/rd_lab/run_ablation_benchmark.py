"""R&D Ablation Benchmark on real MIMIC-IV Demo & DDXPlus datasets (evals/rd_lab).

Measures 4 quantitative metrics:
1. DoubleFaultGuard + Orthogonal EVI Attribution on MIMIC-IV Demo admissions.
2. MAR-Intervention Decay (STALE_BY_INTERVENTION) detection on MIMIC-IV Demo labs & prescriptions.
3. HierarchicalMondrianConformalGate empirical coverage (>= 90%) and n_g < 30 pooling on DDXPlus.
4. 20-Run ClaimPlan Invariance across repeated builds.
"""
from __future__ import annotations

import ast
import csv
from datetime import datetime, timedelta, timezone
import gzip
import hashlib
import json
from pathlib import Path
import sys
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.agents.claim_plan import claim_plan_builder
from core.agents.council import (
    CrossSpecialtyOrchestrator,
    DoubleFaultGuard,
    HierarchicalMondrianConformalGate,
)
from core.domain.encounter import ClinicalDiagnosis, Encounter, MedicationAdministration
from core.domain.timeline import _compute_lab_freshness

BENCH_DIR = ROOT / "datasets" / "benchmarks"
MIMIC_DIR = BENCH_DIR / "mimic_demo"
DDX_PATH = BENCH_DIR / "external_datasets" / "patient_cases" / "release_test_patients"
OUT_JSON = ROOT / "evals" / "rd_lab" / "ablation_benchmark_report.json"


def _load_mimic_item_map() -> Dict[str, str]:
    item_map: Dict[str, str] = {}
    with gzip.open(MIMIC_DIR / "d_labitems.csv.gz", "rt", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            lbl = (row.get("label") or "").lower()
            if "potassium" in lbl:
                item_map[row["itemid"]] = "2823-3"
            elif "glucose" in lbl and "blood" in (row.get("fluid") or "").lower():
                item_map[row["itemid"]] = "2345-7"
            elif "creatinine" in lbl and "blood" in (row.get("fluid") or "").lower():
                item_map[row["itemid"]] = "2160-0"
            elif "white blood" in lbl or lbl == "wbc":
                item_map[row["itemid"]] = "6690-2"
            elif "lactate" in lbl and "blood" in (row.get("fluid") or "").lower():
                item_map[row["itemid"]] = "2524-7"
    return item_map


def run_mimic_ablation() -> Dict[str, Any]:
    item_to_loinc = _load_mimic_item_map()
    rx_by_hadm: Dict[str, List[Dict[str, str]]] = {}
    with gzip.open(MIMIC_DIR / "prescriptions.csv.gz", "rt", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            hadm = row.get("hadm_id") or ""
            drug = (row.get("drug") or "").strip()
            if hadm and drug:
                rx_by_hadm.setdefault(hadm, []).append({"drug": drug, "starttime": row.get("starttime") or ""})

    raw_abn_events = 0
    double_fault_checked = 0
    double_fault_passed = 0
    double_fault_evi_flagged = 0
    mar_decay_evaluated = 0
    mar_stale_by_intervention = 0

    labs_by_hadm: Dict[str, Dict[str, float]] = {}
    events_sample: List[Dict[str, Any]] = []
    with gzip.open(MIMIC_DIR / "labevents.csv.gz", "rt", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            loinc = item_to_loinc.get(row.get("itemid") or "")
            if not loinc:
                continue
            try:
                val = float(row["valuenum"])
            except (TypeError, ValueError):
                continue
            hadm = row.get("hadm_id") or ""
            if not hadm:
                continue
            labs_by_hadm.setdefault(hadm, {})[loinc] = val
            if (row.get("flag") or "").lower() == "abnormal":
                raw_abn_events += 1
                if len(events_sample) < 4000:
                    events_sample.append({"hadm": hadm, "loinc": loinc, "val": val, "charttime": row.get("charttime") or ""})

    for ev in events_sample:
        hadm = ev["hadm"]
        loinc = ev["loinc"]
        rx_list = rx_by_hadm.get(hadm, [])
        hadm_labs = labs_by_hadm.get(hadm, {})

        # 1. DoubleFaultGuard check (e.g., Corticoid + WBC or TMP-SMX + Creatinine)
        meds_low = [r["drug"].lower() for r in rx_list]
        if loinc == "6690-2" and any("predniso" in m for m in meds_low):
            double_fault_checked += 1
            ok, _ = DoubleFaultGuard.check_orthogonal_safety("methylprednisolone", "6690-2", hadm_labs)
            if ok:
                double_fault_passed += 1
            else:
                double_fault_evi_flagged += 1
        elif loinc == "2160-0" and any("sulfamethoxazole" in m or "bactrim" in m for m in meds_low):
            double_fault_checked += 1
            ok, _ = DoubleFaultGuard.check_orthogonal_safety("sulfamethoxazole-trimethoprim", "2160-0", hadm_labs)
            if ok:
                double_fault_passed += 1
            else:
                double_fault_evi_flagged += 1

        # 2. MAR-Intervention Decay evaluation when modifying drug was prescribed after/around lab time
        if loinc in ("2823-3", "2345-7", "2524-7", "2160-0") and ev["charttime"]:
            try:
                lab_dt = datetime.fromisoformat(ev["charttime"]).replace(tzinfo=timezone.utc)
            except ValueError:
                continue
            mar_entries = []
            for idx, r in enumerate(rx_list[:20]):
                if not r["starttime"]:
                    continue
                try:
                    rx_dt = datetime.fromisoformat(r["starttime"]).replace(tzinfo=timezone.utc)
                except ValueError:
                    continue
                if lab_dt < rx_dt <= (lab_dt + timedelta(hours=2)):
                    mar_entries.append(
                        MedicationAdministration(
                            administration_id=f"m-{hadm}-{idx}",
                            item_name=r["drug"],
                            status="completed",
                            valid_time=rx_dt.isoformat(),
                        )
                    )
            if mar_entries:
                mar_decay_evaluated += 1
                fresh = _compute_lab_freshness(loinc, lab_dt.isoformat(), lab_dt + timedelta(hours=2), mar_entries)
                if fresh["status"] == "STALE_BY_INTERVENTION":
                    mar_stale_by_intervention += 1

    return {
        "admissions_with_labs": len(labs_by_hadm),
        "raw_abnormal_lab_events": raw_abn_events,
        "double_fault_drug_lab_pairs_checked": double_fault_checked,
        "double_fault_orthogonally_validated": double_fault_passed,
        "double_fault_evi_workup_enforced": double_fault_evi_flagged,
        "mar_decay_candidate_events": mar_decay_evaluated,
        "mar_stale_by_intervention_detected": mar_stale_by_intervention,
    }


def run_ddxplus_conformal_benchmark(max_rows: int = 2000) -> Dict[str, Any]:
    rows: List[Dict[str, Any]] = []
    with open(DDX_PATH, "rt", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader):
            if i >= max_rows:
                break
            ddx_raw = ast.literal_eval(row["DIFFERENTIAL_DIAGNOSIS"])
            probs = {str(d): float(p) for d, p in ddx_raw}
            true_dx = str(row["PATHOLOGY"])
            age = int(float(row["AGE"] or 40))
            age_group = "PEDIATRIC" if age < 18 else ("ELDERLY" if age >= 65 else "ADULT")
            cluster = f"PATH_{hash(true_dx) % 12:02d}"
            rows.append({
                "syndrome_cluster": cluster,
                "age_group": age_group,
                "severity_tier": "MODERATE",
                "true_dx": true_dx,
                "probs": probs,
                "true_prob": probs.get(true_dx, 0.0),
            })

    mid = len(rows) // 2
    cal_rows, test_rows = rows[:mid], rows[mid:]
    gate = HierarchicalMondrianConformalGate(alpha=0.10)
    gate.fit_calibration(cal_rows)

    covered = 0
    abstained = 0
    pooled_count = 0
    lane1_untouched_all = True
    for r in test_rows:
        dec = gate.evaluate(
            r["probs"],
            syndrome_cluster=r["syndrome_cluster"],
            age_group=r["age_group"],
            severity_tier=r["severity_tier"],
        )
        if r["true_dx"] in dec.prediction_set:
            covered += 1
        if dec.abstain_diagnosis:
            abstained += 1
        if dec.pooled_to_parent:
            pooled_count += 1
        if not dec.lane1_safety_untouched:
            lane1_untouched_all = False

    n_test = max(len(test_rows), 1)
    return {
        "ddxplus_calibration_n": len(cal_rows),
        "ddxplus_test_n": len(test_rows),
        "empirical_coverage": round(covered / n_test, 4),
        "target_coverage": 0.90,
        "abstention_rate": round(abstained / n_test, 4),
        "hierarchical_pooling_rate": round(pooled_count / n_test, 4),
        "lane1_safety_untouched_100pct": lane1_untouched_all,
    }


def run_claimplan_invariance_20x() -> Dict[str, Any]:
    enc = Encounter(
        encounter_id="enc-bench-inv",
        patient_id="pt-bench-inv",
        patient_name="Bench",
        age=72,
        comorbidities=["I50.9", "E11.9", "N18.3"],
        vitals={"sbp": 88, "hr": 114, "spo2": 89},
        lab_results={"2160-0": 180.0, "33914-3": 34.0, "1988-5": 110.0},
        primary_diagnosis=ClinicalDiagnosis(icd10="J18.9", title="Viêm phổi nặng", is_primary=True),
    )
    orch = CrossSpecialtyOrchestrator()
    hashes = set()
    fact_counts = set()
    for _ in range(20):
        dec = orch.evaluate(enc, orphan_anomalies=["1975-2"])
        plan = dec.claim_plan or claim_plan_builder.build_from_evidence_bundle({"encounterId": enc.encounter_id, "fact_catalog": {}})
        digest = hashlib.sha256(json.dumps(plan.fact_catalog, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
        hashes.add(digest)
        fact_counts.add(len(plan.fact_catalog))
    return {
        "runs": 20,
        "unique_fact_catalog_hashes": len(hashes),
        "invariance_100pct": len(hashes) == 1,
        "fact_count": next(iter(fact_counts)),
    }


def main() -> None:
    report = {
        "mimic_iv_demo_ablation": run_mimic_ablation(),
        "ddxplus_conformal": run_ddxplus_conformal_benchmark(),
        "claim_plan_20_run_invariance": run_claimplan_invariance_20x(),
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()


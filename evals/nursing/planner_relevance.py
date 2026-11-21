"""Cosine của planner so với careplan.MIN_SEMANTIC_SCORE trên planner_relevance.jsonl, kèm điểm các ca ward.

Cần models/bge-m3-medical-vn-lora-v2-merged/ và data/nurse/. Chạy: uv run python evals/nursing/planner_relevance.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.clinical_domains.nursing.assistant import careplan
from core.clinical_domains.nursing.assistant.knowledge import cached_library
from core.clinical_domains.nursing.rag import get_nursing_care_service
from core.clinical_domains.nursing.ward import nursing
from core.clinical_domains.nursing.ward.service import ward

DATASET = Path(__file__).with_name("planner_relevance.jsonl")


def top_score(text: str, lib_ids: set[str]) -> float:
    """Cosine cao nhất trong các nhóm can thiệp CP03 M2 mà planner có thể nhận (cùng truy vấn với careplan)."""
    res = get_nursing_care_service().search(text, top_k=careplan.RETRIEVE_TOP_K, include_m1_support=False)
    scores = [h["semantic_score"] for h in res["ranked"]
              if (h.get("meta") or {}).get("chan_doan_id") in lib_ids and h["semantic_score"] is not None]
    return max(scores, default=0.0)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    lib_ids = {d["id"] for d in cached_library()}
    items = [json.loads(line) for line in DATASET.read_text(encoding="utf-8").splitlines() if line.strip()]
    t = careplan.MIN_SEMANTIC_SCORE

    rows = []
    for it in items:
        out = careplan.suggest(it["text"])
        rows.append({**it, "score": top_score(it["text"], lib_ids), "suggested": bool(out["diagnoses"]),
                     "process_ok": it.get("expect_process") in out["contexts"] if it.get("expect_process") else None})

    ind = [r for r in rows if r["label"] == "in_domain"]
    ood = [r for r in rows if r["label"] == "out_of_domain"]
    with_proc = [r for r in ind if r["process_ok"] is not None]
    print(f"Ngưỡng MIN_SEMANTIC_SCORE = {t}")
    print(f"Câu trong lĩnh vực có gợi ý:      {sum(r['suggested'] for r in ind)}/{len(ind)}")
    print(f"Đúng quy trình kỳ vọng:            {sum(r['process_ok'] for r in with_proc)}/{len(with_proc)}")
    print(f"Câu ngoài lĩnh vực bị từ chối:     {sum(not r['suggested'] for r in ood)}/{len(ood)}")
    lo_in, hi_ood = min(r["score"] for r in ind), max(r["score"] for r in ood)
    print(f"Cosine thấp nhất trong lĩnh vực:   {lo_in:.4f} (cách ngưỡng {lo_in - t:+.4f})")
    print(f"Cosine cao nhất ngoài lĩnh vực:    {hi_ood:.4f} (cách ngưỡng {hi_ood - t:+.4f})")

    print("\nChi tiết (cosine · nhãn · có gợi ý):")
    for r in sorted(rows, key=lambda r: r["score"]):
        print(f"  {r['score']:.4f}  {r['label']:<13} {'có' if r['suggested'] else 'không':<5} {r['text'][:70]}")

    print("\nCa ward minh họa (không gắn nhãn):")
    for c in ward.list_cases():
        text = nursing._describe(ward.case(c["id"]), ward.sheets[c["id"]])
        print(f"  {top_score(text, lib_ids):.4f}  {c['id']}  {text[:70]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

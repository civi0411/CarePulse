"""Tỉ lệ câu chuẩn CP03 M1 (đều là câu tra cứu) được Jev định tuyến về `lookup`; mục tiêu PRD gp1 §7 ≥ 90%.

Cần TYPESAFE_API_KEY. Chạy: uv run python evals/nursing/routing_accuracy.py
"""
from __future__ import annotations

import csv
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.clinical_domains.nursing.assistant.knowledge import CP03_DIR
from core.clinical_domains.nursing.routing import GENERAL, TaskRouter, load_routing_config
from core.clinical_domains.pharmacy.common import env
from core.infrastructure.governance.pii_redactor import pii_redactor

TARGET = 0.9
QUESTIONS = CP03_DIR / "m1_tra_cuu_quy_trinh" / "05_ca_kiem_thu" / "cau_hoi_chuan.csv"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = load_routing_config()
    if not any(env.get(k) for k in cfg.classifier.api_key_env):
        raise RuntimeError(f"Thiếu khóa gọi Jev ({', '.join(cfg.classifier.api_key_env)}): không đánh giá được")
    rows = list(csv.DictReader(QUESTIONS.open(encoding="utf-8-sig")))
    router = TaskRouter.from_config(cfg)
    routed = [router.route(pii_redactor.scrub(r["cau_hoi"]).text, GENERAL).task for r in rows]
    got = Counter(t.id if t else "clarify" for t in routed)
    acc = got["lookup"] / len(rows)
    print(f"Model {cfg.classifier.model}: {got['lookup']}/{len(rows)} câu về lookup = {acc:.1%} (mục tiêu ≥ {TARGET:.0%})")
    print(f"Phân bố: {dict(got)}")
    for r, t in zip(rows, routed):
        if not t or t.id != "lookup":
            print(f"  lệch: {t.id if t else 'clarify':<14} {pii_redactor.scrub(r['cau_hoi']).text[:80]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

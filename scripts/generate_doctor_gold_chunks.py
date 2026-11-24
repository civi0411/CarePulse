"""
Build Doctor Gold Chunks from Disease Cards for Hybrid RAG indexing.
"""
from __future__ import annotations

import json
from pathlib import Path
import yaml


def generate_chunks() -> None:
    cards_dir = Path("knowledge/doctor/disease_cards")
    out_dir = Path("data/doctor/gold")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "chunks.jsonl"

    chunks = []
    for p in sorted(cards_dir.glob("*.yaml")):
        d = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        icd = str(d.get("condition_icd10") or p.stem).strip().upper()
        name_vi = d.get("condition_name_vi", icd)
        name_en = d.get("condition_name_en", "")
        sid = d.get("source_id", "src-his-staging")
        spec = d.get("specialty", "Nội khoa")

        # Chunk 1: Diagnostic criteria & Prerequisite workup
        workup_lines = []
        for sec, items in d.get("prerequisite_workup", {}).items():
            if isinstance(items, list):
                for it in items:
                    name = it.get("name", "")
                    rat = it.get("rationale", "")
                    timing = it.get("timing", "")
                    workup_lines.append(f"- {name}: {rat} (Thời điểm: {timing})")

        diag_crit = d.get("mandatory_diagnostic_criteria", "")
        txt_dx = (
            f"Chẩn đoán: {name_vi} ({icd} - {name_en}). Chuyên khoa: {spec}.\n"
            f"Tiêu chuẩn chẩn đoán bắt buộc: {diag_crit}\n"
            f"Cận lâm sàng tiên quyết:\n" + "\n".join(workup_lines)
        )
        chunks.append({
            "chunk_id": f"chk-doc-{icd}-dx",
            "parent_id": f"card:{icd}",
            "doc_title": f"Hướng dẫn chẩn đoán và điều trị {name_vi} ({icd}) - Bộ Y tế",
            "section_title": "Tiêu chuẩn chẩn đoán & Cận lâm sàng tiên quyết",
            "text": txt_dx,
            "embed_text": f"{icd} | {name_vi} | {name_en} | {txt_dx}",
            "source_id": sid,
            "icd10": icd,
            "disease": name_vi,
            "specialty": spec,
            "doc_type": "guideline",
            "lang": "vi",
            "publisher": "Bộ Y tế Việt Nam",
        })

        # Chunk 2: Initial treatment & Medication orders
        tx_lines = []
        for opt in d.get("initial_treatment_options", []):
            d_name = opt.get("drug_name", "")
            dose = opt.get("dose", "")
            route = opt.get("route", "")
            freq = opt.get("frequency", "")
            line = opt.get("line", "")
            notes = opt.get("notes", "")
            tx_lines.append(f"- {d_name}: Liều {dose} {route} ({freq}). Ưu tiên: {line}. Ghi chú: {notes}")

        txt_tx = f"Phác đồ điều trị ban đầu cho {name_vi} ({icd}):\n" + "\n".join(tx_lines)
        chunks.append({
            "chunk_id": f"chk-doc-{icd}-tx",
            "parent_id": f"card:{icd}",
            "doc_title": f"Hướng dẫn chẩn đoán và điều trị {name_vi} ({icd}) - Bộ Y tế",
            "section_title": "Phác đồ điều trị ban đầu & Y lệnh dùng thuốc",
            "text": txt_tx,
            "embed_text": f"{icd} | {name_vi} | {name_en} | Phác đồ dùng thuốc | {txt_tx}",
            "source_id": sid,
            "icd10": icd,
            "disease": name_vi,
            "specialty": spec,
            "doc_type": "guideline",
            "lang": "vi",
            "publisher": "Bộ Y tế Việt Nam",
        })

    with open(out_file, "w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")

    print(f"Generated {len(chunks)} chunks in {out_file}")


if __name__ == "__main__":
    generate_chunks()


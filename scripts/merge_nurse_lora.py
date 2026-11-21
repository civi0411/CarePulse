"""Gộp adapter LoRA (doanbao/bge-m3-medical-vn-lora-v2) vào BAAI/bge-m3 một lần, lưu thành model đầy đủ.

Đọc:  models/bge-m3-medical-vn-lora-v2/   (adapter; model gốc lấy từ cache Hugging Face)
Ghi:  models/bge-m3-medical-vn-lora-v2-merged/   (gitignored; NurseEmbedder dùng mặc định)
Sau khi gộp, kiểm tra vector của model gộp trùng vector của model + adapter (cosine ≥ 0.999).

Cách chạy:
    uv run python scripts/merge_nurse_lora.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "models" / "bge-m3-medical-vn-lora-v2"
DST = ROOT / "models" / "bge-m3-medical-vn-lora-v2-merged"
PROBES = ["Người bệnh khó thở, ho khạc đờm, SpO2 89%", "Quy trình vệ sinh tay 5 thời điểm"]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    import json

    import numpy as np
    from peft import PeftModel
    from sentence_transformers import SentenceTransformer
    from transformers import AutoModel

    if not (SRC / "adapter_config.json").is_file():
        raise RuntimeError(f"Không thấy adapter LoRA tại {SRC}")
    st = SentenceTransformer(str(SRC), device="cpu")  # model gốc + adapter (tích hợp PEFT của transformers)
    if not st[0].auto_model.active_adapters():
        raise RuntimeError("Adapter LoRA không được nạp, không có gì để gộp")
    before = st.encode(PROBES, normalize_embeddings=True)

    base_id = json.loads((SRC / "adapter_config.json").read_text(encoding="utf-8"))["base_model_name_or_path"]
    merged_model = PeftModel.from_pretrained(AutoModel.from_pretrained(base_id), str(SRC)).merge_and_unload()
    st[0].model = merged_model  # giữ tokenizer, pooling, max_seq_length của pipeline cũ (auto_model chỉ đọc)
    st.save(str(DST))

    merged = SentenceTransformer(str(DST), device="cpu")
    after = merged.encode(PROBES, normalize_embeddings=True)
    cos = (np.asarray(before) * np.asarray(after)).sum(axis=1)
    if (DST / "adapter_config.json").exists() or cos.min() < 0.999:
        raise RuntimeError(f"Gộp LoRA không khớp (cosine={cos.tolist()})")
    print(f"Đã gộp -> {DST} (cosine với model + adapter: {cos.round(6).tolist()})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""
Tests for Wave 2: Deduplication & Clean knowledge/ (< 2.0 MB).
Kiểm tra:
1. 0 nhóm tệp trùng lặp MD5 trong toàn bộ thư mục knowledge/.
2. Thư mục knowledge/ có dung lượng gọn < 2.0 MB.
3. Không còn file chunks_*.jsonl trong knowledge/ (đã di chuyển sang data/nurse/gold/).
4. File knowledge/registry.yaml đạt version 3.0.0.
"""
import hashlib
import os
from collections import defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
KNOWLEDGE_DIR = ROOT / "knowledge"


def test_zero_md5_duplicates_in_knowledge():
    """Kiểm tra không còn bất kỳ nhóm file nào trùng lặp 100% MD5 trong knowledge/."""
    md5_map = defaultdict(list)
    for root, _, files in os.walk(KNOWLEDGE_DIR):
        for f in files:
            if f.startswith("."):
                continue
            path = Path(root) / f
            h = hashlib.md5(path.read_bytes()).hexdigest()
            md5_map[h].append(path.relative_to(KNOWLEDGE_DIR).as_posix())

    duplicates = {h: paths for h, paths in md5_map.items() if len(paths) > 1}
    assert len(duplicates) == 0, f"Phát hiện {len(duplicates)} nhóm file trùng lặp MD5: {duplicates}"


def test_knowledge_directory_size_under_2mb():
    """Kiểm tra tổng dung lượng thư mục knowledge/ < 2.0 MB (2,097,152 bytes)."""
    total_size = sum(
        f.stat().st_size
        for f in KNOWLEDGE_DIR.glob("**/*")
        if f.is_file() and not f.name.startswith(".")
    )
    assert total_size < 2.0 * 1024 * 1024, f"Dung lượng knowledge/ vượt 2.0 MB: {total_size / (1024*1024):.2f} MB"


def test_no_embedding_chunks_in_knowledge():
    """Kiểm tra toàn bộ 5 file chunks_*.jsonl đã rời khỏi knowledge/."""
    chunks = list(KNOWLEDGE_DIR.glob("**/chunks_*.jsonl"))
    assert len(chunks) == 0, f"Vẫn còn file chunk embedding trong knowledge/: {chunks}"


def test_knowledge_registry_version_3():
    """Kiểm tra registry.yaml đạt version 3.0.0 và khai báo đầy đủ các domain."""
    reg_file = KNOWLEDGE_DIR / "registry.yaml"
    assert reg_file.exists()
    data = yaml.safe_load(reg_file.read_text(encoding="utf-8"))
    assert data["version"] == "3.0.0"
    domains = data["domains"]
    assert "shared_standards" in domains
    assert "specialty_packs" in domains
    assert "doctor" in domains
    assert "pharmacist" in domains
    assert "nurse" in domains


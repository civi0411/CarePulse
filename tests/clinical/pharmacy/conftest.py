"""Kiểm thử module dược sĩ (core/clinical_domains/pharmacy). Embedding giả, Qdrant trong bộ nhớ: không cần GPU, mạng hay dữ liệu thật.

Cần nhóm thư viện [pharmacist] (uv sync --all-extras). Thiếu thì bỏ qua cả thư mục, không làm hỏng bộ test chung.
"""
import pytest

for _mod in ("qdrant_client", "lxml", "requests"):
    pytest.importorskip(_mod, reason="chưa cài nhóm thư viện [pharmacist]: uv sync --all-extras")

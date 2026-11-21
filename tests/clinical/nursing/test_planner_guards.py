"""Audit planner điều dưỡng, mục 1–3.

1. Planner từ chối khi không có căn cứ: chỉ nhận nhóm can thiệp có cosine ≥ MIN_SEMANTIC_SCORE.
2. Luật thẩm quyền ORDER_REQUIRED chỉ nạp từ authority_rules.yaml; thiếu/hỏng/rỗng → RuntimeError.
3. Tiêu chí an toàn đường truyền chỉ nạp từ invasive_device_safety.yaml; thiếu/hỏng/thiếu khóa → RuntimeError.
"""
import pytest
import yaml

import core.clinical_domains.nursing.rag as nursing_rag
from core.clinical_domains.nursing.assistant import careplan
from core.clinical_domains.nursing.assistant.knowledge import cached_library
from core.clinical_domains.nursing.rag.care_note_service import ClinicalDeviceConsistencyGuard, load_device_safety_rules
from core.clinical_domains.nursing.ward import nursing


# ------------------------------------------------------------------ 1. ngưỡng liên quan của planner
class _StubService:
    def __init__(self, hits):
        self.hits = hits

    def search(self, query, **kw):
        return {"ranked": self.hits}


def _hit(rank, chan_doan_id, score):
    return {"id": f"{chan_doan_id}.nh{rank}", "rank": rank, "semantic_score": score, "meta": {"chan_doan_id": chan_doan_id}}


@pytest.fixture
def library():
    lib = list(cached_library())
    return lib, [d["id"] for d in lib]


def test_planner_drops_hits_below_threshold(monkeypatch, library):
    lib, ids = library
    t = careplan.MIN_SEMANTIC_SCORE
    hits = [_hit(1, ids[0], t + 0.2), _hit(2, ids[1], t - 0.01), _hit(3, ids[2], None), _hit(4, ids[3], t)]
    monkeypatch.setattr(nursing_rag, "get_nursing_care_service", lambda: _StubService(hits))
    out = careplan.suggest("mô tả bất kỳ", lib)
    assert [d["id"] for d in out["diagnoses"]] == [ids[0], ids[3]]
    assert all(d["semanticScore"] >= t for d in out["diagnoses"])


def test_planner_refuses_when_nothing_relevant(monkeypatch, library):
    lib, ids = library
    hits = [_hit(i + 1, x, careplan.MIN_SEMANTIC_SCORE - 0.05) for i, x in enumerate(ids[:5])]
    monkeypatch.setattr(nursing_rag, "get_nursing_care_service", lambda: _StubService(hits))
    assert careplan.suggest("giá vàng hôm nay", lib) == {"facts": [], "diagnoses": [], "contexts": []}


@pytest.mark.parametrize("q", ["viết giúp tôi email xin nghỉ phép", "giá vàng hôm nay", "cách khai thuế thu nhập cá nhân"])
def test_real_index_refuses_out_of_domain(q):
    """Chạy trên chỉ mục thật trong data/nurse/ (cần model embedding cục bộ)."""
    assert careplan.suggest(q)["diagnoses"] == []


def test_real_index_keeps_clinical_description():
    out = careplan.suggest("nữ 70 tuổi, COPD đợt cấp, ho khạc đờm, khó thở, SpO2 89, lo lắng")
    assert out["diagnoses"] and "qt01" in out["contexts"]
    assert all(d["semanticScore"] >= careplan.MIN_SEMANTIC_SCORE for d in out["diagnoses"])


# ------------------------------------------------------------------ 2. luật thẩm quyền ORDER_REQUIRED
@pytest.fixture
def authority_file(monkeypatch, tmp_path):
    path = tmp_path / "authority_rules.yaml"
    monkeypatch.setattr(nursing, "AUTHORITY_RULES", path)
    nursing.order_required_rules.cache_clear()
    yield path
    nursing.order_required_rules.cache_clear()


def test_authority_rules_come_from_knowledge():
    nursing.order_required_rules.cache_clear()
    assert nursing.authority("Tiêm kháng sinh theo y lệnh")["authority"] == "ORDER_REQUIRED"
    assert nursing.authority("Xoay trở người bệnh mỗi 2 giờ")["authority"] == "AUTONOMOUS"


@pytest.mark.parametrize("content", [
    None,                                                       # tệp thiếu
    "order_required_patterns: [\n",                             # YAML hỏng
    "order_required_patterns: []\n",                            # danh sách rỗng
    "khac: 1\n",                                                # thiếu khóa
    "order_required_patterns:\n  - label: x\n",                 # mục thiếu pattern
    "order_required_patterns:\n  - label: x\n    pattern: '(['\n",  # regex sai
])
def test_broken_authority_rules_raise(authority_file, content):
    if content is not None:
        authority_file.write_text(content, encoding="utf-8")
    with pytest.raises(RuntimeError):
        nursing.authority("Tiêm kháng sinh")


# ------------------------------------------------------------------ 3. tiêu chí an toàn đường truyền
VALID_DEVICE_RULES = {
    "discontinuation_indicators": ["rút"],
    "device_indicators": ["kim luồn"],
    "reinsertion_indicators": ["đặt lại"],
    "warning_template": "Cảnh báo đường truyền",
}


def _device_root(tmp_path, data):
    d = tmp_path / "nurse" / "order_verification"
    d.mkdir(parents=True)
    if data is not None:
        (d / "invasive_device_safety.yaml").write_text(data if isinstance(data, str) else yaml.safe_dump(data, allow_unicode=True),
                                                       encoding="utf-8")
    load_device_safety_rules.cache_clear()
    return tmp_path


def test_device_guard_uses_knowledge_rules(tmp_path):
    root = _device_root(tmp_path, VALID_DEVICE_RULES)
    hist = [{"note": "đã rút kim luồn"}]
    assert ClinicalDeviceConsistencyGuard.check_warnings(hist, "theo dõi", ["chăm sóc kim luồn"], root) == ["Cảnh báo đường truyền"]
    assert ClinicalDeviceConsistencyGuard.check_warnings(hist, "đặt lại kim", ["chăm sóc kim luồn"], root) == []


@pytest.mark.parametrize("data", [
    None,                                                       # tệp thiếu
    "device_indicators: [\n",                                   # YAML hỏng
    "- rút\n",                                                  # không phải bảng khóa
    {k: v for k, v in VALID_DEVICE_RULES.items() if k != "device_indicators"},   # thiếu khóa
    {**VALID_DEVICE_RULES, "reinsertion_indicators": []},       # danh sách rỗng
    {**VALID_DEVICE_RULES, "warning_template": " "},            # mẫu cảnh báo rỗng
])
def test_broken_device_rules_raise_even_without_history(tmp_path, data):
    root = _device_root(tmp_path, data)
    with pytest.raises(RuntimeError):
        ClinicalDeviceConsistencyGuard.check_warnings([], "", [], root)

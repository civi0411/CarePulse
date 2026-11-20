"""Định tuyến chatbox điều dưỡng bằng mô hình ra quyết định: luật chấp nhận/hỏi lại, adapter Jev, hợp đồng danh mục.

Ngưỡng lấy từ config/nurse_routing.yaml, không viết cứng trong kiểm thử. Độ chính xác của mô hình thật chỉ đo
khi có TYPESAFE_API_KEY (bỏ qua trong CI).
"""
import csv
import json

import httpx
import pytest

from core.clinical_domains.nursing.assistant.agent import NurseAssistant
from core.clinical_domains.nursing.assistant.knowledge import CP03_DIR
from core.clinical_domains.nursing.routing import (
    CASE, GENERAL, ClassifierUnavailable, JevTaskClassifier, Prediction, TaskClassifier, TaskRouter, load_routing_config,
)
from core.clinical_domains.nursing.ward.chat import VIEW_MODULE, CaseTools
from core.clinical_domains.nursing.ward.service import WardService
from core.clinical_domains.pharmacy.common import env
from core.infrastructure.governance.pii_redactor import pii_redactor
from tests.conftest import MappingClassifier

CFG = load_routing_config()
D = CFG.decision


class StubClassifier(TaskClassifier):
    def __init__(self, result):
        self.result = result
        self.calls: list[tuple[str, tuple[str, ...]]] = []

    def predict(self, text, tasks):
        self.calls.append((text, tuple(t.id for t in tasks)))
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def _prediction(task_id, confidence=1.0, second=0.0, clear=1.0, runner_up=None):
    tasks = CFG.tasks_for(GENERAL)
    other = runner_up or next(t.id for t in tasks if t.id != task_id and t.clarifiable)
    probs = {t.id: 0.0 for t in tasks} | {task_id: confidence, other: second}
    return Prediction(task_id=task_id, confidence=confidence, probabilities=probs, clear_request=clear)


def _clarifiable(context):
    return [t for t in CFG.tasks_for(context) if t.clarifiable]


# ------------------------------------------------------------------ hợp đồng danh mục
def test_every_configured_task_has_a_handler():
    """Mỗi chức năng trong cấu hình phải chạy được tới câu trả lời (không lỗi, không rơi vào hỏi lại)."""
    mapping = {f"cau-{t.id}": t.id for t in CFG.tasks}
    agent = NurseAssistant(router=TaskRouter(CFG, MappingClassifier(mapping)))
    tools = CaseTools(WardService(), "ca-01")
    for task in CFG.tasks:
        context_tools = tools if CASE in task.contexts and GENERAL not in task.contexts else None
        events = list(agent.run(f"cau-{task.id}", case_tools=context_tools))
        assert not [e for e in events if e["type"] == "RUN_ERROR"], task.id
        answer = next(e["value"] for e in events if e.get("name") == "answer")
        assert answer["kind"] != "clarify", task.id
    assert {t.view for t in CFG.tasks if t.view} <= set(VIEW_MODULE)


def test_case_tasks_only_offered_with_a_case():
    assert all(t.view is None for t in CFG.tasks_for(GENERAL))
    assert any(t.view for t in CFG.tasks_for(CASE))


# ------------------------------------------------------------------ luật chấp nhận / hỏi lại
def test_accepts_confident_clear_prediction():
    target = _clarifiable(GENERAL)[0].id
    route = TaskRouter(CFG, StubClassifier(_prediction(target))).route("câu hỏi", GENERAL)
    assert route.task.id == target and route.confidence == 1.0


@pytest.mark.parametrize("kwargs", [
    {"confidence": D.min_confidence - 0.01, "second": 0.0},
    {"confidence": D.min_confidence + 0.01, "second": D.min_confidence + 0.01 - D.min_margin + 0.01},
    {"clear": D.min_clear_request - 0.01},
])
def test_clarifies_when_not_confident(kwargs):
    target = _clarifiable(GENERAL)[0].id
    route = TaskRouter(CFG, StubClassifier(_prediction(target, **kwargs))).route("câu hỏi", GENERAL)
    assert route.task is None and route.options


def test_clarifies_when_model_unavailable_or_picks_task_outside_context():
    unavailable = TaskRouter(CFG, StubClassifier(ClassifierUnavailable("timeout"))).route("câu hỏi", GENERAL)
    assert unavailable.task is None and [t.id for t in unavailable.options] == [t.id for t in _clarifiable(GENERAL)][: D.max_clarify_options]
    case_only = next(t.id for t in CFG.tasks if GENERAL not in t.contexts)
    outside = TaskRouter(CFG, StubClassifier(_prediction(case_only))).route("câu hỏi", GENERAL)
    assert outside.task is None


def test_clarify_options_ranked_by_probability_and_capped():
    options = _clarifiable(GENERAL)
    low_conf = Prediction(task_id=options[0].id, confidence=D.min_confidence - 0.01,
                          probabilities={t.id: i / 10 for i, t in enumerate(options)}, clear_request=1.0)
    route = TaskRouter(CFG, StubClassifier(low_conf)).route("câu hỏi", GENERAL)
    expected = [t.id for t in sorted(options, key=lambda t: -low_conf.probabilities[t.id])][: D.max_clarify_options]
    assert [t.id for t in route.options] == expected
    assert all(t.clarifiable for t in route.options)


def test_chosen_task_skips_model_only_when_valid_in_context():
    stub = StubClassifier(ClassifierUnavailable("not called"))
    router = TaskRouter(CFG, stub)
    chosen = _clarifiable(GENERAL)[0].id
    assert router.route("câu hỏi", GENERAL, chosen=chosen).task.id == chosen and not stub.calls
    case_only = next(t.id for t in _clarifiable(CASE) if GENERAL not in t.contexts)
    assert router.route("câu hỏi", GENERAL, chosen=case_only).task is None


def test_empty_text_never_reaches_model():
    stub = StubClassifier(ClassifierUnavailable("not called"))
    assert TaskRouter(CFG, stub).route("", GENERAL).task is None and not stub.calls


def test_model_sees_only_tasks_of_the_context():
    stub = StubClassifier(ClassifierUnavailable("x"))
    TaskRouter(CFG, stub).route("câu hỏi", GENERAL)
    assert stub.calls[0][1] == tuple(t.id for t in CFG.tasks_for(GENERAL))


# ------------------------------------------------------------------ adapter Jev (System One)
@pytest.fixture
def jev_key(monkeypatch):
    for name in CFG.classifier.api_key_env:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv(CFG.classifier.api_key_env[0], "test-jev-key")


def _jev(handler):
    return JevTaskClassifier(CFG.classifier, transport=httpx.MockTransport(handler))


def _ok_body(choice, tasks, noul=0.9):
    probs = {t.id: float(t.id == choice) for t in tasks}
    return {"model": CFG.classifier.model, "usage": {"input_tokens": 1, "output_tokens": 1}, "answers": {
        "task": {"type": "choice", "choice": choice, "confidence": 1.0, "probabilities": probs},
        "clear_request": {"type": "noul", "noul": noul}}}


def test_jev_request_shape_and_response_parsing(jev_key):
    tasks = CFG.tasks_for(GENERAL)
    sent = {}

    def handler(request: httpx.Request):
        sent.update(url=str(request.url), auth=request.headers["Authorization"], body=json.loads(request.content))
        return httpx.Response(200, json=_ok_body(tasks[1].id, tasks, noul=0.8))

    p = _jev(handler).predict("câu đã lọc", tasks)
    assert sent["url"] == CFG.classifier.endpoint and sent["auth"] == "Bearer test-jev-key"
    body = sent["body"]
    assert body["model"] == CFG.classifier.model and body["state"] == "câu đã lọc"
    assert body["questions"]["task"] == {"type": "choice", "instructions": CFG.classifier.task_instructions,
                                         "criteria": {t.id: t.description for t in tasks}}
    assert body["questions"]["clear_request"]["type"] == "noul"
    assert (p.task_id, p.confidence, p.clear_request) == (tasks[1].id, 1.0, 0.8)


@pytest.mark.parametrize("response", [
    httpx.Response(429, json={"detail": "rate limited"}),
    httpx.Response(529, json={"detail": "overloaded"}),
    httpx.Response(200, json={"answers": {}}),
    httpx.Response(200, text="not json"),
])
def test_jev_errors_become_unavailable(jev_key, response):
    with pytest.raises(ClassifierUnavailable):
        _jev(lambda request: response).predict("câu", CFG.tasks_for(GENERAL))


def test_jev_rejects_choice_outside_offered_tasks(jev_key):
    tasks = CFG.tasks_for(GENERAL)
    body = _ok_body(tasks[0].id, tasks)
    body["answers"]["task"]["choice"] = "khong-co-trong-danh-sach"
    with pytest.raises(ClassifierUnavailable, match="unknown_choice"):
        _jev(lambda request: httpx.Response(200, json=body)).predict("câu", tasks)


def test_jev_timeout_becomes_unavailable(jev_key):
    def handler(request):
        raise httpx.ReadTimeout("timeout", request=request)
    with pytest.raises(ClassifierUnavailable, match="ReadTimeout"):
        _jev(handler).predict("câu", CFG.tasks_for(GENERAL))


def test_jev_without_key_sends_nothing(monkeypatch):
    for name in CFG.classifier.api_key_env:
        monkeypatch.delenv(name, raising=False)
    calls = []
    with pytest.raises(ClassifierUnavailable, match="missing_api_key"):
        _jev(lambda request: calls.append(request) or httpx.Response(200)).predict("câu", CFG.tasks_for(GENERAL))
    assert calls == []


# ------------------------------------------------------------------ mô hình thật (chỉ khi có khóa)
ROUTING_ACCURACY_MIN = 0.9


@pytest.mark.skipif(not any(env.get(k) for k in CFG.classifier.api_key_env), reason="cần khóa TypeSafe để gọi Jev thật")
def test_real_jev_routes_cp03_questions_to_lookup():
    """Bộ câu hỏi chuẩn CP03 M1 đều là câu tra cứu quy trình: mô hình phải định tuyến về tra cứu."""
    path = CP03_DIR / "m1_tra_cuu_quy_trinh" / "05_ca_kiem_thu" / "cau_hoi_chuan.csv"
    rows = list(csv.DictReader(path.open(encoding="utf-8-sig")))
    router = TaskRouter.from_config()
    routed = [router.route(pii_redactor.scrub(r["cau_hoi"]).text, GENERAL).task for r in rows]
    hits = sum(1 for t in routed if t and t.id == "lookup")
    assert hits / len(rows) >= ROUTING_ACCURACY_MIN

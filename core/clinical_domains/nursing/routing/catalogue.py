"""Danh mục chức năng chatbox điều dưỡng và tham số định tuyến, nạp từ config/nurse_routing.yaml.

Thêm/bớt chức năng = sửa file cấu hình, không sửa mã hay bộ luật từ khóa.
"""
from __future__ import annotations

import functools
from dataclasses import dataclass
from pathlib import Path

import yaml

CONFIG_FILE = Path(__file__).resolve().parents[4] / "config" / "nurse_routing.yaml"
GENERAL, CASE = "general", "case"
CONTEXTS = (GENERAL, CASE)


@dataclass(frozen=True)
class Task:
    id: str
    label: str
    description: str
    contexts: tuple[str, ...]
    clarifiable: bool
    view: str | None = None   # chức năng đọc theo ca (CaseTools.answer); None = chức năng chatbox chung


@dataclass(frozen=True)
class ClassifierSettings:
    endpoint: str
    model: str
    api_key_env: tuple[str, ...]
    timeout_seconds: float
    task_instructions: str
    clear_request_instructions: str


@dataclass(frozen=True)
class DecisionSettings:
    min_confidence: float
    min_margin: float
    min_clear_request: float
    max_clarify_options: int


@dataclass(frozen=True)
class RoutingConfig:
    classifier: ClassifierSettings
    decision: DecisionSettings
    tasks: tuple[Task, ...]

    def tasks_for(self, context: str) -> tuple[Task, ...]:
        return tuple(t for t in self.tasks if context in t.contexts)


def _task(raw: dict) -> Task:
    task = Task(
        id=raw["id"], label=raw["label"], description=raw["description"],
        contexts=tuple(raw["contexts"]), clarifiable=bool(raw["clarifiable"]), view=raw.get("view"),
    )
    if not task.contexts or not set(task.contexts) <= set(CONTEXTS):
        raise ValueError(f"Chức năng '{task.id}': contexts phải thuộc {CONTEXTS}")
    return task


@functools.cache
def load_routing_config(path: Path = CONFIG_FILE) -> RoutingConfig:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    clf = raw["classifier"]
    tasks = tuple(_task(t) for t in raw["tasks"])
    ids = [t.id for t in tasks]
    if len(ids) != len(set(ids)):
        raise ValueError("Mã chức năng trong danh mục định tuyến bị trùng")
    return RoutingConfig(
        classifier=ClassifierSettings(
            endpoint=clf["endpoint"], model=clf["model"], api_key_env=tuple(clf["api_key_env"]),
            timeout_seconds=float(clf["timeout_seconds"]),
            task_instructions=clf["instructions"]["task"],
            clear_request_instructions=clf["instructions"]["clear_request"],
        ),
        decision=DecisionSettings(**raw["decision"]),
        tasks=tasks,
    )

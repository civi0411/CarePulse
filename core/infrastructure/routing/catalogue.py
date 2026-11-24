"""Danh mục chức năng chatbox và tham số định tuyến toàn viện, nạp từ config/routing.yaml.

Thêm/bớt chức năng = sửa file cấu hình, không sửa mã hay bộ luật từ khóa.
"""
from __future__ import annotations

import functools
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from core.domain.ports import ClinicalRole

CONFIG_DIR = Path(__file__).resolve().parents[3] / "config"
CONFIG_FILE = CONFIG_DIR / "routing.yaml"
FALLBACK_CONFIG_FILE = CONFIG_DIR / "nurse_routing.yaml"

GENERAL, CASE = "general", "case"
CONTEXTS = (GENERAL, CASE)
DEFAULT_ROLES = ("doctor_order", "doctor_drug", "nurse")


@dataclass(frozen=True)
class Task:
    id: str
    label: str
    description: str
    contexts: tuple[str, ...]
    clarifiable: bool
    view: str | None = None   # chức năng đọc theo ca (CaseTools.answer); None = chức năng chatbox chung
    roles: tuple[str, ...] = DEFAULT_ROLES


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

    def tasks_for(self, context: str, role: str | None = None) -> tuple[Task, ...]:
        matched_context = tuple(t for t in self.tasks if context in t.contexts)
        if not role:
            return matched_context
        norm_role = ClinicalRole.parse(role).value
        return tuple(t for t in matched_context if not t.roles or norm_role in t.roles)


def _task(raw: dict) -> Task:
    roles_raw = raw.get("roles")
    roles = tuple(roles_raw) if roles_raw else DEFAULT_ROLES
    task = Task(
        id=raw["id"],
        label=raw["label"],
        description=raw["description"],
        contexts=tuple(raw["contexts"]),
        clarifiable=bool(raw["clarifiable"]),
        view=raw.get("view"),
        roles=roles,
    )
    if not task.contexts or not set(task.contexts) <= set(CONTEXTS):
        raise ValueError(f"Chức năng '{task.id}': contexts phải thuộc {CONTEXTS}")
    return task


@functools.cache
def load_routing_config(path: Path | None = None) -> RoutingConfig:
    target_path = path
    if target_path is None:
        target_path = CONFIG_FILE if CONFIG_FILE.exists() else FALLBACK_CONFIG_FILE
    raw = yaml.safe_load(target_path.read_text(encoding="utf-8"))
    clf = raw["classifier"]
    tasks = tuple(_task(t) for t in raw["tasks"])
    ids = [t.id for t in tasks]
    if len(ids) != len(set(ids)):
        raise ValueError("Mã chức năng trong danh mục định tuyến bị trùng")
    return RoutingConfig(
        classifier=ClassifierSettings(
            endpoint=clf["endpoint"],
            model=clf["model"],
            api_key_env=tuple(clf["api_key_env"]),
            timeout_seconds=float(clf["timeout_seconds"]),
            task_instructions=clf["instructions"]["task"],
            clear_request_instructions=clf["instructions"]["clear_request"],
        ),
        decision=DecisionSettings(**raw["decision"]),
        tasks=tasks,
    )


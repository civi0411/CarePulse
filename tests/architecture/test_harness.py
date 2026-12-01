"""Harness Claude Code: hook chặn PHI và hook giữ ranh giới AGENTS.md hoạt động đúng."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists()), Path(__file__).resolve().parents[2])
HOOKS = ROOT / ".claude" / "hooks"


def run(hook: str, payload: dict) -> int:
    return subprocess.run([sys.executable, str(HOOKS / hook)], input=json.dumps(payload).encode("utf-8"),
                          capture_output=True).returncode


def write(path: str, content: str) -> dict:
    return {"tool_name": "Write", "tool_input": {"file_path": path, "content": content}}


def test_phi_guard_blocks_identifiers_outside_tests():
    # dữ liệu BỊA
    assert run("phi_guard.py", write("docs/x.md", "Bệnh nhân Trần Văn Bảy SĐT 0912345678")) == 2
    assert run("phi_guard.py", write("docs/x.md", "CCCD 012345678901")) == 2


def test_phi_guard_allows_tests_hashes_and_normal_text():
    assert run("phi_guard.py", write("tests/test_x.py", "0912345678")) == 0
    assert run("phi_guard.py", write("docs/x.md", '"sha256": "90fb0bfedf5ffdbb252015334810acc0c674530a9bec"')) == 0
    assert run("phi_guard.py", write("docs/x.md", "Quy trình vệ sinh tay 6 bước")) == 0


def test_boundary_guard_protects_human_only_zones():
    assert run("boundary_guard.py", write("core/domain/gates.py", "x")) == 2
    assert run("boundary_guard.py", write("config/gates.yaml", "x")) == 2
    assert run("boundary_guard.py", write("knowledge/nurse/cp03_database/README.md", "x")) == 2
    assert run("boundary_guard.py", write("knowledge/shared_standards/icd10.yaml", "x")) == 2
    assert run("boundary_guard.py", write("core/nurse_assistant/agent.py", "x")) == 0


def test_boundary_guard_shell_rules():
    bash = lambda c: {"tool_name": "Bash", "tool_input": {"command": c}}  # noqa: E731
    assert run("boundary_guard.py", bash("rm -rf knowledge/doctor")) == 2
    assert run("boundary_guard.py", bash("psql -c 'DELETE FROM domain_events'")) == 2
    assert run("boundary_guard.py", bash("git commit --no-verify -m x")) == 2
    assert run("boundary_guard.py", bash("cat knowledge/doctor/x.yaml")) == 0
    assert run("boundary_guard.py", bash("python s.py --check knowledge/nurse 2>&1 | tail; ls knowledge/nurse 2>/dev/null")) == 0
    assert run("boundary_guard.py", bash("echo x > knowledge/nurse/a.md")) == 2
    assert run("boundary_guard.py", bash("uv run pytest -q")) == 0

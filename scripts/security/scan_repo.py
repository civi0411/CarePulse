"""Quét bí mật và thông tin định danh người bệnh (PHI) trong repo (port từ gp1).

Dùng ở 2 nơi: hook pre-commit (`--staged`, chỉ file sắp commit) và CI (toàn bộ file git đang theo dõi).
Luật PHI dùng chung với .claude/hooks/phi_guard.py để chỉ có một định nghĩa.
Chạy: python scripts/security/scan_repo.py [--staged]
"""
import importlib.util
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("phi_guard", ROOT / ".claude" / "hooks" / "phi_guard.py")
phi_guard = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(phi_guard)

SECRETS = [
    ("khóa riêng", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}")),
    ("API key dạng sk-", re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_\-]{20,}")),
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b")),
    ("gán bí mật", re.compile(r"(?i)\b(?:api[_-]?key|secret|password|passwd|token)\s*[:=]\s*['\"][^'\"\s]{12,}['\"]")),
]
SKIP_SUFFIX = {".svg", ".png", ".jpg", ".ico", ".pdf", ".woff", ".woff2"}
SKIP_SECRET_SCAN = {"scripts/security/scan_repo.py"}  # chứa chính các mẫu regex


def files(staged: bool) -> list[str]:
    cmd = ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"] if staged else ["git", "ls-files"]
    out = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=True, encoding="utf-8").stdout
    return [f for f in out.splitlines() if f and Path(f).suffix.lower() not in SKIP_SUFFIX]


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    problems = []
    for f in files("--staged" in sys.argv):
        p = ROOT / f
        if not p.is_file():
            continue
        text = p.read_text(encoding="utf-8", errors="ignore")
        if f not in SKIP_SECRET_SCAN:
            problems += [f"{f}: có dấu hiệu {label}" for label, rx in SECRETS if rx.search(text)]
        name = Path(f).name
        if name == ".env" or (name.startswith(".env.") and name != ".env.example"):
            problems.append(f"{f}: không commit file .env")
        if not phi_guard.EXEMPT.search("/" + f):
            problems += [f"{f}: có dấu hiệu thông tin định danh ({h})" for h in sorted(set(phi_guard.find_phi(text)))]
    for msg in problems:
        print("CHẶN", msg, file=sys.stderr)
    if problems:
        print("Gỡ nội dung trên rồi commit lại. Dữ liệu bịa để kiểm thử bộ lọc đặt trong tests/.", file=sys.stderr)
        return 1
    print("Không phát hiện bí mật hay thông tin định danh.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

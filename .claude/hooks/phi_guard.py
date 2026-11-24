"""PreToolUse hook: chặn ghi thông tin định danh người bệnh (PHI) vào repo (Bất biến 4, port từ gp1).

Đọc JSON của Claude Code từ stdin. Nếu nội dung sắp ghi (Write/Edit) chứa số điện thoại, số CCCD,
mã người bệnh, ngày sinh hoặc họ tên sau "bệnh nhân/người bệnh" thì exit 2 để chặn.
Miễn trừ: thư mục tests/ (dữ liệu bịa để kiểm thử bộ lọc), chính các hook, file lock.
Chỉ dùng thư viện chuẩn để chạy được khi chưa có venv.
"""
import json
import re
import sys

EXEMPT = re.compile(r"(^|[\\/])tests[\\/]|[\\/]\.claude[\\/]hooks[\\/]|\.lock$|-lock\.json$")
RULES = [
    # số phải đứng riêng: không dính chữ/số hai bên (tránh bắt nhầm dãy số trong mã băm SHA-256, UUID)
    ("số điện thoại", re.compile(r"(?<![0-9A-Za-z])0\d{9,10}(?![0-9A-Za-z])")),
    ("số CCCD", re.compile(r"(?<![0-9A-Za-z\-_])\d{12}(?![0-9A-Za-z\-_])")),
    ("mã người bệnh", re.compile(r"(?:mã\s*(?:bn|nb|bệnh nhân|người bệnh|hồ sơ)|số bệnh án)\s*[:#]?\s*[A-Za-z]*\d[\w\-]*",
                                 re.IGNORECASE)),
    ("ngày sinh", re.compile(r"(?:sinh ngày|ngày sinh|dob)\s*:?\s*\d{1,2}[/\-.]\d{1,2}[/\-.]\d{2,4}", re.IGNORECASE)),
]
NAME = re.compile(r"(?:[Bb]ệnh nhân|[Nn]gười bệnh|\bBN|\bNB)\s+([^\W\d_]+(?:\s+[^\W\d_]+){1,3})")


def find_phi(text: str) -> list[str]:
    hits = [label for label, rx in RULES if rx.search(text)]
    for m in NAME.finditer(text):
        words = m.group(1).split()
        if (
            len(words) >= 2
            and all(w[0].isupper() for w in words[:2])
            and not any(w.isupper() and len(w) > 1 for w in words[:2])
        ):
            hits.append("họ tên")
            break
    return hits


def main() -> int:
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace"))  # Windows: tránh cp1252
    except json.JSONDecodeError:
        return 0
    inp = payload.get("tool_input") or {}
    path = inp.get("file_path", "")
    if EXEMPT.search(path):
        return 0
    text = "\n".join(str(inp.get(k, "")) for k in ("content", "new_string"))
    for e in inp.get("edits") or []:
        text += "\n" + str(e.get("new_string", ""))
    hits = find_phi(text)
    if hits:
        sys.stderr.reconfigure(encoding="utf-8")
        print(f"Chặn ghi {path}: nội dung có dấu hiệu thông tin định danh người bệnh ({', '.join(sorted(set(hits)))}). "
              "Không đưa PHI vào repo (AGENTS.md, Bất biến 4). Nếu là dữ liệu bịa để kiểm thử, đặt trong thư mục tests/.",
              file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

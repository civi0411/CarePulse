"""PreToolUse hook: giữ ranh giới "AI Agent tuyệt đối không được làm" trong AGENTS.md mục 2.

Chặn (exit 2) khi agent định:
- Ghi/sửa `core/domain/gates.py` hoặc `config/gates.yaml` (quy tắc Human Gates, Human Only).
- Ghi/sửa tri thức lâm sàng trong `knowledge/doctor|pharmacist|nurse/` (Human Curate Only)
  hoặc danh mục mã chuẩn trong `knowledge/shared_standards/` (cấm tự sinh mã LOINC/ICD-10/SNOMED/ATC).
- Chạy lệnh shell xóa/ghi đè các thư mục trên, hoặc UPDATE/DELETE/TRUNCATE trên Event Store (Bất biến 5).
- Chạy lệnh git bỏ qua hook (--no-verify).
Chỉ dùng thư viện chuẩn.
"""
import json
import re
import sys

PROTECTED = re.compile(
    r"(^|[\\/])(core[\\/]domain[\\/]gates\.py|config[\\/]gates\.yaml)$"
    r"|(^|[\\/])knowledge[\\/](doctor|pharmacist|nurse|shared_standards)[\\/]"
)
PROTECTED_SHELL = re.compile(
    r"(core[\\/]domain[\\/]gates\.py|config[\\/]gates\.yaml|knowledge[\\/](doctor|pharmacist|nurse|shared_standards))"
)
# Ghi ra file bằng ">"/">>" — trừ chuyển hướng luồng (2>&1) và bỏ log (>/dev/null, >$null, >nul)
SHELL_WRITE = re.compile(r"(\brm\b|\bmv\b|\bdel\b|Remove-Item|Move-Item|Set-Content|Out-File|\bsed\s+-i|\btee\b|git\s+(rm|mv|checkout\s+--|restore)"
                         r"|(?<![\d&>])>{1,2}(?!\s*(&|/dev/null|\$null|nul\b))\s*\S)",
                         re.IGNORECASE)
EVENT_MUTATION = re.compile(r"\b(UPDATE|DELETE\s+FROM|TRUNCATE)\b[^;]*\b(domain_events?|event_store|events|audit_log)\b", re.IGNORECASE)
NO_VERIFY = re.compile(r"git\b[^\n]*\s--no-verify\b")


def block(msg: str) -> int:
    sys.stderr.reconfigure(encoding="utf-8")
    print(msg, file=sys.stderr)
    return 2


def main() -> int:
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace"))
    except json.JSONDecodeError:
        return 0
    tool = payload.get("tool_name", "")
    inp = payload.get("tool_input") or {}

    if tool in {"Write", "Edit", "MultiEdit", "NotebookEdit"}:
        path = str(inp.get("file_path") or inp.get("notebook_path") or "")
        if PROTECTED.search(path):
            return block(f"Chặn ghi {path}: vùng Human Only theo AGENTS.md mục 2 (contracts / tri thức lâm sàng / mã chuẩn). "
                         "Đề xuất thay đổi cho chuyên gia y tế hoặc người phụ trách thay vì tự sửa.")
        return 0

    if tool in {"Bash", "PowerShell"}:
        cmd = str(inp.get("command", ""))
        if NO_VERIFY.search(cmd):
            return block("Chặn lệnh git có --no-verify: không bỏ qua hook pre-commit (quét bí mật, PHI).")
        if EVENT_MUTATION.search(cmd):
            return block("Chặn UPDATE/DELETE/TRUNCATE trên Event Store: chỉ được ghi thêm (AGENTS.md, Bất biến 5).")
        if PROTECTED_SHELL.search(cmd) and SHELL_WRITE.search(cmd):
            return block("Chặn lệnh shell ghi/xóa vào vùng Human Only (core/domain/gates.py, config/gates.yaml, knowledge/doctor|pharmacist|nurse|shared_standards).")
    return 0


if __name__ == "__main__":
    sys.exit(main())

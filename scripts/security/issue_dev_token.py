"""Cấp token Bearer cho tài khoản phát triển khi SSO chưa liên kết.

Cần biến môi trường CAREPULSE_AUTH_SECRET (tối thiểu 32 byte), trùng với backend.
Mỗi vai nên cấp cho một người dùng khác nhau: core từ chối một người xác nhận một dòng ở hai vai.

    python scripts/security/issue_dev_token.py --user bs-an --role doctor_order --ttl-hours 8
"""
import argparse
import sys

from core.domain.ports import Principal
from core.infrastructure.governance.identity import HmacTokenVerifier
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--user", required=True, help="Mã người dùng ghi vào nhật ký và ô xác nhận")
    parser.add_argument("--role", required=True, help="Vai được cấp, ví dụ doctor_order / doctor_drug / nurse")
    parser.add_argument("--ttl-hours", type=float, default=8.0)
    args = parser.parse_args()
    token = HmacTokenVerifier.from_env().issue(Principal(args.user, args.role), int(args.ttl_hours * 3600))
    print(token)


if __name__ == "__main__":
    main()

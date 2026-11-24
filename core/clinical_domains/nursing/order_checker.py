"""Module kiểm tra y lệnh thuốc cho điều dưỡng trước khi dùng thuốc.
Kế thừa tri thức từ CP03 (Thông tư 23/2011/TT-BYT & ISMP High-Alert / LASA).
"""
from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

_this_dir = Path(__file__).resolve()
_project_root = next((p for p in _this_dir.parents if (p / "knowledge").exists()), _this_dir.parents[3])
_base_k = _project_root / "knowledge"
_primary_k = _base_k / "pharmacist"
_fallback_k = _base_k / "nurse" / "order_verification"
_legacy_k = _base_k / "nursing" / "m3_order_verification"

KNOWLEDGE_ROOT = _primary_k if ((_primary_k / "high_alert_medications.csv").exists() or (_primary_k / "thuoc_nguy_co_cao.csv").exists()) else (
    _fallback_k if ((_fallback_k / "high_alert_medications.csv").exists() or (_fallback_k / "thuoc_nguy_co_cao.csv").exists()) else _legacy_k
)


def _read_csv(p: Path) -> List[Dict[str, str]]:
    if not p.exists():
        return []
    with open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def remove_accents(input_str: str) -> str:
    s = input_str.lower()
    patterns = {
        "[àáảãạăằắẳẵặâầấẩẫậ]": "a",
        "[èéẻẽẹêềếểễệ]": "e",
        "[ìíỉĩị]": "i",
        "[òóỏõọôồốổỗộơờớởỡợ]": "o",
        "[ùúủũụưừứửữự]": "u",
        "[ỳýỷỹỵ]": "y",
        "[đ]": "d",
    }
    for pat, rep in patterns.items():
        s = re.sub(pat, rep, s)
    return s.strip()


def tokenize(s: str) -> List[str]:
    return [w for w in re.split(r"[\s,;()/\-]+", remove_accents(s)) if w]


def _token_match(d_tok: str, r_tok: str) -> bool:
    if d_tok == r_tok:
        return True
    # Handle Vietnamese medical spelling vs INN (e.g. ceftriaxon vs ceftriaxone, morphin vs morphine)
    if d_tok.endswith("e") and d_tok[:-1] == r_tok:
        return True
    if r_tok.endswith("e") and r_tok[:-1] == d_tok:
        return True
    return False


class NurseOrderChecker:
    def __init__(self, data_dir: Optional[Path] = None):
        self.data_dir = data_dir or KNOWLEDGE_ROOT
        self.tieu_chi = _read_csv(self.data_dir / "order_audit_criteria.csv" if (self.data_dir / "order_audit_criteria.csv").exists() else self.data_dir / "tieu_chi.csv")
        self.thuoc_nguy_co_cao = _read_csv(self.data_dir / "high_alert_medications.csv" if (self.data_dir / "high_alert_medications.csv").exists() else self.data_dir / "thuoc_nguy_co_cao.csv")
        self.thuoc_de_nham = _read_csv(self.data_dir / "lasa_medications.csv" if (self.data_dir / "lasa_medications.csv").exists() else self.data_dir / "thuoc_de_nham.csv")

    def _contains_phrase(self, drug_name: str, phrase: str) -> bool:
        d_tokens = tokenize(drug_name)
        p_tokens = tokenize(phrase)
        if not p_tokens or len(p_tokens) > len(d_tokens):
            return False
        for i in range(len(d_tokens) - len(p_tokens) + 1):
            if all(_token_match(d_tokens[i + j], p_tokens[j]) for j in range(len(p_tokens))):
                return True
        return False

    def check_order(self, order: Dict[str, Any], all_orders: Optional[List[Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
        warnings: List[Dict[str, Any]] = []
        drug_name = order.get("thuoc") or order.get("drugName") or ""
        dose = order.get("lieu") or order.get("dosage") or ""
        route = order.get("duong_dung") or order.get("route") or ""
        rate = order.get("toc_do_truyen") or ""

        # 1. Kiểm tra Thuốc Nguy Cơ Cao (High Alert)
        for high_alert in self.thuoc_nguy_co_cao:
            active_ing = high_alert.get("hoat_chat", "")
            if active_ing and self._contains_phrase(drug_name, active_ing):
                warnings.append({
                    "tieu_chi_id": "tc008",
                    "nhom": "thuoc_nguy_co_cao",
                    "muc_do": "canh_bao_cao",
                    "noi_dung": f"Thuốc thuộc danh mục NGUY CƠ CAO ({high_alert.get('nhom')}). Yêu cầu thực hiện KIỂM TRA ĐỘC LẬP (Double Check) bởi 2 điều dưỡng trước khi dùng thuốc.",
                    "hoat_chat": active_ing,
                    "luu_y": high_alert.get("luu_y_dieu_duong", ""),
                    "nguon": high_alert.get("nguon_van_ban", "ISMP High-Alert Medications List"),
                })
                break

        # 2. Kiểm tra Thuốc Dễ Nhầm Lẫn (LASA)
        for lasa in self.thuoc_de_nham:
            name_a = lasa.get("ten_a", "")
            name_b = lasa.get("ten_b", "")
            if name_a and self._contains_phrase(drug_name, name_a):
                warnings.append({
                    "tieu_chi_id": "tc010",
                    "nhom": "thuoc_de_nham",
                    "muc_do": "can_xac_minh",
                    "noi_dung": f"Thuốc có tên/mặt nhìn DỄ NHẦM LẪN (LASA) với: {name_b}. Đối chiếu kỹ tên thuốc, nồng độ/hàm lượng trên bao bì với y lệnh gốc.",
                    "cap_nham": f"{name_a} ↔ {name_b}",
                    "nguon": lasa.get("nguon_van_ban", "ISMP Confused Drug Names List"),
                })
                break
            elif name_b and self._contains_phrase(drug_name, name_b):
                warnings.append({
                    "tieu_chi_id": "tc010",
                    "nhom": "thuoc_de_nham",
                    "muc_do": "can_xac_minh",
                    "noi_dung": f"Thuốc có tên/mặt nhìn DỄ NHẦM LẪN (LASA) với: {name_a}. Đối chiếu kỹ tên thuốc, nồng độ/hàm lượng trên bao bì với y lệnh gốc.",
                    "cap_nham": f"{name_b} ↔ {name_a}",
                    "nguon": lasa.get("nguon_van_ban", "ISMP Confused Drug Names List"),
                })
                break

        # 3. Kiểm tra thiếu liều hoặc đường dùng
        if not str(dose).strip():
            warnings.append({
                "tieu_chi_id": "tc001",
                "nhom": "du_truong",
                "muc_do": "can_xac_minh",
                "noi_dung": "Y lệnh chưa ghi liều dùng. Cần xác minh lại với bác sĩ trước khi chuẩn bị thuốc.",
                "nguon": "Thông tư 23/2011/TT-BYT",
            })
        if not str(route).strip():
            warnings.append({
                "tieu_chi_id": "tc003",
                "nhom": "du_truong",
                "muc_do": "can_xac_minh",
                "noi_dung": "Y lệnh chưa ghi đường dùng thuốc. Cần xác minh đường dùng với bác sĩ.",
                "nguon": "Thông tư 23/2011/TT-BYT",
            })

        # 4. Kiểm tra truyền tĩnh mạch thiếu tốc độ truyền
        route_clean = remove_accents(str(route))
        if "truyen" in route_clean and "tinh mach" in route_clean and not str(rate).strip():
            warnings.append({
                "tieu_chi_id": "tc006",
                "nhom": "du_truong",
                "muc_do": "can_xac_minh",
                "noi_dung": "Y lệnh truyền tĩnh mạch nhưng chưa ghi tốc độ truyền (giọt/phút hoặc ml/giờ). Bắt buộc xác minh tốc độ trước khi truyền dịch/thuốc.",
                "nguon": "Thông tư 23/2011/TT-BYT",
            })

        # 5. Kali Clorid đậm đặc tiêm truyền
        if self._contains_phrase(drug_name, "kali clorid") or self._contains_phrase(drug_name, "kcl"):
            if "tinh mach" in route_clean and not order.get("dung_moi_pha"):
                warnings.append({
                    "tieu_chi_id": "tc009",
                    "nhom": "thuoc_nguy_co_cao",
                    "muc_do": "canh_bao_cao",
                    "noi_dung": "CẢNH BÁO TỐI KHẨN: Kali Clorid đường tĩnh mạch chưa ghi dung môi pha. TUYỆT ĐỐI KHÔNG tiêm trực tiếp Kali Clorid đậm đặc. Phải pha loãng theo đúng hướng dẫn của Dược lâm sàng.",
                    "nguon": "ISMP High-Alert Potassium Chloride",
                })

        return warnings

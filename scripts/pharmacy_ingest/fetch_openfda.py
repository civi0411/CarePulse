"""Bước 1 (Bronze): tải nhãn thuốc từ openFDA về data/bronze/.

Chạy:  python -m core.clinical_domains.pharmacy.rag.ingest.fetch_openfda
Mỗi hoạt chất trong drugs.py lưu một file JSON gốc, kèm ngày tải và link trích dẫn.
Dữ liệu openFDA thuộc phạm vi công cộng (CC0).
"""
from __future__ import annotations

import json
import time
from datetime import date

import requests

from core.clinical_domains.pharmacy.rag import config
from core.clinical_domains.pharmacy.rag.drugs import DRUGS, Drug

API = "https://api.fda.gov/drug/label.json"


def dailymed_url(set_id: str) -> str:
    """Link trang nhãn trên DailyMed theo set_id. check_links.py kiểm lại từng link."""
    return f"https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid={set_id}"


def pick_label(results: list[dict], routes: tuple[str, ...] = (), n_parts: int = 1,
               generic: str = "") -> dict | None:
    """Chọn một nhãn đại diện cho hoạt chất.

    Ưu tiên: có mục liều, đúng đường dùng, đúng số thành phần, thuốc kê đơn,
    tên hoạt chất khớp đúng (tránh dạng phối hợp như viên sủi), nhiều mục, bản mới nhất.
    Lý do chỉ lấy một nhãn: một hoạt chất có hàng chục nhãn gần giống nhau,
    nạp hết thì kết quả tìm kiếm toàn bản trùng.
    """
    def score(r: dict) -> tuple:
        fda = r.get("openfda", {})
        exact = len(fda.get("substance_name", [])) == n_parts
        rx = "PRESCRIPTION" in " ".join(fda.get("product_type", [])).upper()
        has_dose = "dosage_and_administration" in r
        route_ok = not routes or bool(set(fda.get("route", [])) & set(routes))
        same_name = bool(generic) and (fda.get("generic_name") or [""])[0].strip().lower() == generic.lower()
        n_sections = sum(1 for k in config.LABEL_SECTIONS if k in r)
        return (has_dose, route_ok, exact, rx, same_name, n_sections, r.get("effective_time", ""))

    usable = [r for r in results if r.get("set_id")]
    return max(usable, key=score) if usable else None


def fetch(drug: Drug) -> dict | None:
    params = {"search": f'openfda.generic_name:"{drug.fda}"', "limit": 50}
    for attempt in range(3):
        resp = requests.get(API, params=params, timeout=60)
        if resp.status_code == 404:  # openFDA trả 404 khi không có kết quả
            return None
        if resp.status_code == 429:  # quá giới hạn tốc độ: chờ rồi thử lại
            time.sleep(5 * (attempt + 1))
            continue
        resp.raise_for_status()
        return pick_label(resp.json().get("results", []), drug.routes, len(drug.parts), drug.fda)
    resp.raise_for_status()
    return None


def main() -> None:
    config.BRONZE.mkdir(parents=True, exist_ok=True)
    missing = []
    for drug in DRUGS:
        label = fetch(drug)
        time.sleep(0.3)  # không có khoá API: giới hạn 240 lượt mỗi phút
        if label is None:
            missing.append(drug.key)
            print(f"[bỏ qua] {drug.key}: openFDA không có nhãn phù hợp")
            continue
        record = {
            "drug": drug.key,
            "retrieved_at": date.today().isoformat(),
            "url": dailymed_url(label["set_id"]),
            "label": label,
        }
        out = config.BRONZE / f"openfda_{drug.key}.json"
        out.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
        fda = label.get("openfda", {})
        brand = ", ".join(fda.get("brand_name", [])[:2])
        route = ", ".join(fda.get("route", []))
        print(f"[xong] {drug.key}: set_id={label['set_id']} ({brand}; {route}) -> {out.name}")
    if missing:
        print(f"Không có nhãn: {', '.join(missing)}")


if __name__ == "__main__":
    main()

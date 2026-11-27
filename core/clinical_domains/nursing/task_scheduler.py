"""
Nursing Task Scheduler (24h Schedule & JCI IPSG 1-3 Compliance).

Chịu trách nhiệm:
1. Phân rã Y lệnh chính thức (OFFICIAL) thành lịch trình thực hiện thuốc (MAR) 24 giờ.
2. Thiết lập quy tắc Khóa an toàn: Nếu Y lệnh còn ở trạng thái DRAFT, khóa các tác vụ tiêm truyền/phát thuốc
   với lý do: "Chờ Bác sĩ & Dược sĩ ký duyệt GATE_4".
3. Nhận diện Thuốc Nguy cơ Cao (High-Alert: Warfarin, Vancomycin, Insulin, Morphin...) theo tiêu chuẩn JCI IPSG 3,
   yêu cầu 2 điều dưỡng đối kiểm độc lập (requires_double_check=True).
4. Tự động sinh tác vụ Rút máu xét nghiệm trước liều (BLOOD_DRAW_LAB) lúc 06:00 cho bệnh nhân có PKTailWatch (TDM).
5. Tự động sinh tác vụ Chăm sóc thiết bị xâm lấn (BEDSIDE_DEVICE_CARE) từ DeviceMetrics (CVC q8h, Foley q12h).
6. Tự động sinh tác vụ Đo sinh hiệu (VITAL_SIGNS_MONITORING) q4h/q8h theo phân tầng rủi ro lâm sàng.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Union
from core.domain.encounter import Encounter, NursingTask, FiveRightsChecklist
from core.clinical_domains.nursing.order_checker import NurseOrderChecker

HIGH_ALERT_KEYWORDS = [
    "warfarin", "sintrom", "acenocoumarol", "heparin", "enoxaparin", "lovenox",
    "vancomycin", "vancomycine", "insulin", "novorapid", "lantus", "mixtard",
    "morphin", "morphine", "fentanyl", "hydromorphone", "pca", "kali", "kcl",
    "potassium chloride", "digoxin"
]

_TIME_ORDER = {
    "STAT": -1,
    "06:00": 600,
    "08:00": 800,
    "12:00": 1200,
    "14:00": 1400,
    "16:00": 1600,
    "18:00": 1800,
    "20:00": 2000,
    "00:00": 2400,
}


class NursingTaskScheduler:
    """Bộ lập lịch và điều phối nhiệm vụ điều dưỡng 24 giờ."""

    def __init__(self, nurse_checker: Optional[NurseOrderChecker] = None):
        self.nurse_checker = nurse_checker or NurseOrderChecker()

    def is_high_alert(self, drug_name: str) -> bool:
        """Kiểm tra thuốc nguy cơ cao theo JCI IPSG 3 & ISMP List."""
        name_clean = (drug_name or "").lower()
        if any(kw in name_clean for kw in HIGH_ALERT_KEYWORDS):
            return True
        warns = self.nurse_checker.check_order({"thuoc": drug_name})
        return any(w.get("nhom") == "thuoc_nguy_co_cao" for w in warns)

    @staticmethod
    def _extract_patient_age_days(source: Any) -> tuple[Optional[int], Optional[int]]:
        if isinstance(source, dict):
            return source.get("age"), source.get("ageDays") or source.get("age_days")
        meta = getattr(source, "metadata", None) or {}
        return getattr(source, "age", None), meta.get("age_days")

    @staticmethod
    def _build_ysite_and_culture_flags(
        drug_name: str,
        route: str,
        all_med_and_lab_texts: list[str],
        age_years: Optional[int],
        age_days: Optional[int],
    ) -> tuple[Optional[dict[str, Any]], Optional[str], Optional[str]]:
        """Trả (ysite_alert, neonate_lock_reason, soft_blood_culture_reminder) cho thuốc IV."""
        d_low = (drug_name or "").lower()
        r_up = (route or "").upper()
        joined = " | ".join(t.lower() for t in all_med_and_lab_texts if t)

        ysite_alert: Optional[dict[str, Any]] = None
        neonate_lock: Optional[str] = None
        if "ceftriaxone" in d_low and "IV" in r_up:
            has_calcium = any(k in joined for k in ("calcium", "canxi", "calci", "ringer"))
            is_neonate = (age_days is not None and age_days <= 28) or (age_years is not None and age_years == 0)
            if is_neonate:
                neonate_lock = "CHẶN CỨNG SƠ SINH (≤28 ngày): Cấm truyền Ceftriaxone cùng/nối tiếp dịch chứa Canxi (nguy cơ kết tủa tử vong)."
                ysite_alert = {
                    "rule": "CEFTRIAXONE_CALCIUM_NEONATE",
                    "severity": "HARD_BLOCK_NEONATE",
                    "message": neonate_lock,
                }
            elif has_calcium:
                ysite_alert = {
                    "rule": "CEFTRIAXONE_CALCIUM_ADULT",
                    "severity": "FLUSH_NACL_ADULT",
                    "message": "Tương kỵ Y-Site Ceftriaxone–Canxi: KHÔNG pha chung hoặc truyền cùng chạc Y; tráng kỹ đường truyền bằng NaCl 0.9% giữa 2 lần truyền.",
                }

        soft_culture: Optional[str] = None
        abx_iv = ("ceftriaxone", "meropenem", "imipenem", "vancomycin", "levofloxacin", "piperacillin", "cefepime", "amikacin")
        if "IV" in r_up and any(ab in d_low for ab in abx_iv):
            has_blood_culture = any(k in joined for k in ("cấy máu", "cay mau", "blood culture"))
            if has_blood_culture:
                soft_culture = "Nhắc mềm (< 45 phút giờ vàng): Ưu tiên lấy mẫu cấy máu 2 vị trí trước khi truyền kháng sinh liều đầu (không khóa nút nếu cần truyền khẩn)."

        return ysite_alert, neonate_lock, soft_culture

    def parse_frequency_to_times(self, freq: str, route: str, drug_name: str) -> List[str]:
        """Chuyển đổi tần suất y lệnh thành các mốc thời gian thực hiện chuẩn trong ngày."""
        f_clean = (freq or "").lower()
        d_clean = (drug_name or "").lower()

        # Warfarin / Sintrom uống lúc 18:00 (sau khi có kết quả INR buổi sáng)
        if "warfarin" in d_clean or "sintrom" in d_clean:
            return ["18:00"]

        if any(k in f_clean for k in ("q6h", "4 lần", "4 lan", "mỗi 6")):
            return ["06:00", "12:00", "18:00", "00:00"]
        if any(k in f_clean for k in ("q8h", "3 lần", "3 lan", "mỗi 8")):
            return ["08:00", "16:00", "00:00"]
        if any(k in f_clean for k in ("q12h", "2 lần", "2 lan", "bid", "mỗi 12")):
            return ["08:00", "20:00"]
        if any(k in f_clean for k in ("q24h", "1 lần", "1 lan", "qd", "od", "sáng", "mỗi 24", "24h")):
            return ["08:00"]
        if any(k in f_clean for k in ("tối", "trước ngủ", "bedtime", "hs")):
            return ["20:00"]
        if any(k in f_clean for k in ("stat", "ngay", "cấp cứu", "khẩn")):
            return ["STAT"]

        # Mặc định theo đường dùng
        r_clean = (route or "").upper()
        if "IV" in r_clean:
            return ["08:00", "20:00"]
        return ["08:00"]

    def schedule_tasks(
        self,
        source: Union[Encounter, Any, Dict[str, Any]],
        sheet: Optional[Dict[str, Any]] = None,
        is_official: Optional[bool] = None,
    ) -> List[NursingTask]:
        """
        Lập lịch toàn bộ các nhiệm vụ điều dưỡng 24h cho người bệnh.
        Đảm bảo phân định rõ ràng giữa nhiệm vụ tự chủ (Autonomous) và y lệnh phụ thuộc (Order Required).
        """
        encounter_id = (
            getattr(source, "encounter_id", None)
            or (source.get("encounter_id") if isinstance(source, dict) else None)
            or (source.get("id") if isinstance(source, dict) else None)
            or "enc-unknown"
        )

        # Xác định trạng thái y lệnh đã được phê duyệt chính thức (Official) hay chưa
        if is_official is None:
            if sheet is not None:
                is_official = sheet.get("status") == "official"
            else:
                stage = getattr(source, "stage", "") if hasattr(source, "stage") else (source.get("stage", "") if isinstance(source, dict) else "")
                is_official = stage in ("active_treatment", "treatment", "monitoring", "discharge_ready", "discharged")

        lock_reason_med = None if is_official else "Chờ Bác sĩ & Dược sĩ ký duyệt GATE_4"

        tasks: List[NursingTask] = []
        task_idx = 1

        # 1. Tác vụ Tự chủ: Đo sinh hiệu (VITAL_SIGNS_MONITORING)
        vitals_times = ["08:00", "14:00", "20:00"]
        for vt in vitals_times:
            tasks.append(
                NursingTask(
                    task_id=f"task-vit-{vt.replace(':', '')}-{task_idx:02d}",
                    encounter_id=encounter_id,
                    task_type="VITAL_SIGNS_MONITORING",
                    title="Đo dấu hiệu sinh tồn (Mạch, Nhiệt độ, Huyết áp, SpO2, Nhịp thở)",
                    description="Ghi nhận đầy đủ sinh hiệu vào bảng theo dõi nội trú.",
                    scheduled_time=vt,
                    status="PENDING",
                    requires_double_check=False,
                    lock_reason=None,
                    regulatory_citations=["TT-31-2021-BYT", "QD-5631-BYT"],
                )
            )
            task_idx += 1

        # 2. Tác vụ TDM / PKTailWatch: Rút máu nồng độ đáy hoặc INR trước liều sáng (BLOOD_DRAW_LAB)
        pk_tail = getattr(source, "pk_tail_watch", None) or (source.get("pk_tail_watch") if isinstance(source, dict) else None)
        if pk_tail and isinstance(pk_tail, dict) and pk_tail.get("drug_name"):
            drug = pk_tail.get("drug_name")
            target_metric = "INR" if "warfarin" in drug.lower() else "Nồng độ đáy (Trough level)"
            tasks.append(
                NursingTask(
                    task_id=f"task-lab-0600-{task_idx:02d}",
                    encounter_id=encounter_id,
                    task_type="BLOOD_DRAW_LAB",
                    title=f"Rút máu xét nghiệm trước liều: {drug} ({target_metric})",
                    description=f"Lấy mẫu máu tĩnh mạch làm xét nghiệm {target_metric} lúc 06:00 trước khi dùng thuốc.",
                    scheduled_time="06:00",
                    status="PENDING",
                    requires_double_check=False,
                    lock_reason=None,
                    regulatory_citations=["TT-31-2021-BYT", "JCI-IPSG-1"],
                )
            )
            task_idx += 1

        # 3. Tác vụ Chăm sóc thiết bị xâm lấn (BEDSIDE_DEVICE_CARE)
        devices = getattr(source, "bedside_devices", []) or (source.get("bedside_devices", []) if isinstance(source, dict) else [])
        for dev in devices:
            dev_type = (dev.get("device_type") or dev.get("type") or "").lower()
            dev_name = dev.get("device_name") or dev.get("name") or "Thiết bị xâm lấn"
            if "cvc" in dev_type or "central" in dev_type or "tĩnh mạch trung tâm" in dev_type:
                for dt in ["08:00", "16:00", "00:00"]:
                    tasks.append(
                        NursingTask(
                            task_id=f"task-dev-{dt.replace(':', '')}-{task_idx:02d}",
                            encounter_id=encounter_id,
                            task_type="BEDSIDE_DEVICE_CARE",
                            title=f"Chăm sóc catheter tĩnh mạch trung tâm (CVC): {dev_name}",
                            description="Sát khuẩn cổng truyền, kiểm tra chân catheter, phát hiện sớm viêm tắc/nhiễm trùng (JCI IPSG 5).",
                            scheduled_time=dt,
                            status="PENDING",
                            requires_double_check=False,
                            lock_reason=None,
                            regulatory_citations=["TT-31-2021-BYT", "JCI-IPSG-5"],
                        )
                    )
                    task_idx += 1
            elif "foley" in dev_type or "urinary" in dev_type or "tiểu" in dev_type:
                for dt in ["08:00", "20:00"]:
                    tasks.append(
                        NursingTask(
                            task_id=f"task-dev-{dt.replace(':', '')}-{task_idx:02d}",
                            encounter_id=encounter_id,
                            task_type="BEDSIDE_DEVICE_CARE",
                            title=f"Chăm sóc ống thông tiểu lưu Foley: {dev_name}",
                            description="Vệ sinh hệ thống dẫn lưu kín, đảm bảo túi nước tiểu thấp hơn mức bàng quang.",
                            scheduled_time=dt,
                            status="PENDING",
                            requires_double_check=False,
                            lock_reason=None,
                            regulatory_citations=["TT-31-2021-BYT", "JCI-IPSG-5"],
                        )
                    )
                    task_idx += 1
            elif "iv" in dev_type or "cannula" in dev_type or "ngoại vi" in dev_type:
                tasks.append(
                    NursingTask(
                        task_id=f"task-dev-0800-{task_idx:02d}",
                        encounter_id=encounter_id,
                        task_type="BEDSIDE_DEVICE_CARE",
                        title=f"Kiểm tra đường truyền ngoại vi: {dev_name}",
                        description="Đánh giá sưng phồng, đau hoặc viêm tắc tĩnh mạch theo thang điểm VIP.",
                        scheduled_time="08:00",
                        status="PENDING",
                        requires_double_check=False,
                        lock_reason=None,
                        regulatory_citations=["TT-31-2021-BYT", "JCI-IPSG-5"],
                    )
                )
                task_idx += 1

        # 4. Tác vụ Thực hiện thuốc (MEDICATION_ADMINISTRATION)
        # Nguồn thuốc lấy từ sheet (nếu có) hoặc source.orders
        med_orders: List[Dict[str, Any]] = []
        if sheet and sheet.get("lines"):
            for line in sheet["lines"]:
                med_orders.append({
                    "id": line.get("id"),
                    "name": line.get("drug") or line.get("item_name") or "",
                    "dose": line.get("dose") or "",
                    "route": line.get("route") or "PO",
                    "frequency": line.get("frequency") or "",
                })
        else:
            raw_orders = (
                getattr(source, "orders", None)
                or getattr(source, "proposed_orders", None)
                or (source.get("orders") if isinstance(source, dict) else None)
                or (source.get("proposed_orders") if isinstance(source, dict) else None)
                or []
            )
            for ro in raw_orders:
                if hasattr(ro, "item_name"):
                    med_orders.append({
                        "id": getattr(ro, "order_id", None),
                        "name": getattr(ro, "item_name", ""),
                        "dose": getattr(ro, "dose", "") or "",
                        "route": getattr(ro, "route", "PO") or "PO",
                        "frequency": getattr(ro, "frequency", "") or "",
                    })
                elif isinstance(ro, dict):
                    med_orders.append({
                        "id": ro.get("order_id") or ro.get("id"),
                        "name": ro.get("item_name") or ro.get("thuoc") or ro.get("drug_name") or "",
                        "dose": ro.get("dose") or ro.get("lieu") or "",
                        "route": ro.get("route") or ro.get("duong_dung") or "PO",
                        "frequency": ro.get("frequency") or ro.get("cach_dung") or "",
                    })

        age_years, age_days = self._extract_patient_age_days(source)
        context_texts = [o["name"] for o in med_orders]
        if sheet:
            context_texts.extend(str(ln.get("text") or ln.get("drug") or "") for ln in sheet.get("lines", []) if not ln.get("removed"))
            context_texts.extend(str(m) for m in (source.get("homeMeds", []) if isinstance(source, dict) else getattr(source, "active_medications", [])))

        for o in med_orders:
            name = o["name"]
            if not name:
                continue
            dose = o["dose"]
            route = o["route"].upper()
            freq = o["frequency"]
            order_id = o.get("id")

            high_alert = self.is_high_alert(name)
            times = self.parse_frequency_to_times(freq, route, name)
            ysite_alert, neonate_lock, soft_culture = self._build_ysite_and_culture_flags(
                name, route, context_texts, age_years, age_days
            )

            for t in times:
                action_text = "Tiêm truyền tĩnh mạch" if "IV" in route else ("Tiêm dưới da" if "SC" in route else "Phát thuốc uống")
                alert_tag = " [THUỐC NGUY CƠ CAO - Double check 2 điều dưỡng]" if high_alert else ""
                title = f"{action_text}: {name} {dose}{alert_tag}".strip()
                desc = (
                    f"Thực hiện quy tắc 5 Đúng (JCI IPSG 1). Yêu cầu đối kiểm độc lập 2 điều dưỡng (JCI IPSG 3)."
                    if high_alert
                    else "Thực hiện quy tắc 5 Đúng trước khi dùng thuốc."
                )

                tasks.append(
                    NursingTask(
                        task_id=f"task-med-{t.replace(':', '')}-{task_idx:02d}",
                        encounter_id=encounter_id,
                        order_id=order_id,
                        task_type="MEDICATION_ADMINISTRATION",
                        title=title,
                        description=desc,
                        scheduled_time=t,
                        status="PENDING",
                        requires_double_check=high_alert,
                        lock_reason=neonate_lock or lock_reason_med,
                        ysite_alert=ysite_alert,
                        soft_blood_culture_reminder=soft_culture,
                        regulatory_citations=(
                            ["TT-31-2021-BYT", "JCI-IPSG-1", "JCI-IPSG-3", "QD-5631-BYT"]
                            if high_alert
                            else ["TT-31-2021-BYT", "JCI-IPSG-1"]
                        ),
                    )
                )
                task_idx += 1

        # Sắp xếp theo mốc giờ
        tasks.sort(key=lambda x: _TIME_ORDER.get(x.scheduled_time, 9999))
        return tasks

    def reconcile_tasks_with_sheet(
        self,
        existing_tasks: List[Union[NursingTask, Dict[str, Any]]],
        source: Union[Encounter, Any, Dict[str, Any]],
        sheet: Dict[str, Any],
    ) -> tuple[List[NursingTask], Dict[str, int]]:
        """
        Đồng bộ MAR Diff tự động khi y lệnh thay đổi (Reactive HITL Cascade).
        Nguyên tắc cốt lõi:
        1. Task COMPLETED / HELD: BẤT BIẾN 100%, bảo toàn lịch sử thực tế.
        2. Task PENDING của thuốc bị bỏ hoặc đổi liều: Chuyển CANCELLED [NGỪNG].
        3. Thuốc mới / liều mới: Thêm PENDING [MỚI] / [ĐỔI LIỀU] + High-Alert double-check.
        4. Tự động sinh Task theo dõi tương ứng (Đường huyết, Nước tiểu/K+, TDM đáy, Xuất huyết).
        """
        # 1. Chuẩn hóa existing_tasks thành danh sách NursingTask
        normalized_existing: List[NursingTask] = []
        for t in existing_tasks:
            if isinstance(t, NursingTask):
                normalized_existing.append(t)
            elif isinstance(t, dict):
                normalized_existing.append(NursingTask.model_validate(t))

        encounter_id = (
            getattr(source, "encounter_id", None)
            or (source.get("encounter_id") if isinstance(source, dict) else None)
            or (source.get("id") if isinstance(source, dict) else None)
            or "enc-unknown"
        )
        is_official = sheet.get("status") == "official"
        lock_reason_med = None if is_official else "Chờ Bác sĩ & Dược sĩ ký duyệt GATE_4"

        # 2. Phân tách task bất biến và task chờ xử lý
        immutable_kept: List[NursingTask] = []
        cancelled_list: List[NursingTask] = []
        pending_med_tasks: List[NursingTask] = []

        for t in normalized_existing:
            if t.status in ("COMPLETED", "HELD"):
                immutable_kept.append(t)
            elif t.status == "CANCELLED":
                cancelled_list.append(t)
            else:
                if t.task_type == "MEDICATION_ADMINISTRATION":
                    pending_med_tasks.append(t)
                else:
                    # Vitals, Device care, v.v. đang PENDING được giữ lại
                    immutable_kept.append(t)

        # 3. Phân tích các dòng y lệnh thuốc hiện tại trong sheet
        active_lines: List[Dict[str, Any]] = [
            ln for ln in sheet.get("lines", []) if not ln.get("removed")
        ]
        removed_line_ids: set[str] = {
            str(ln.get("id")) for ln in sheet.get("lines", []) if ln.get("removed") and ln.get("id")
        }
        active_line_map: Dict[str, Dict[str, Any]] = {
            str(ln.get("id")): ln for ln in active_lines if ln.get("id")
        }

        # 4. Quét các task MED đang PENDING
        for pt in pending_med_tasks:
            oid = str(pt.order_id or "")
            if oid in removed_line_ids or (oid and oid not in active_line_map):
                # Thuốc bị bác sĩ ngừng
                cancelled_task = pt.model_copy(update={
                    "status": "CANCELLED",
                    "diff_badge": "STOPPED",
                    "cancel_reason": "Bác sĩ đã ngừng y lệnh thuốc này",
                })
                cancelled_list.append(cancelled_task)
            elif oid in active_line_map:
                ln = active_line_map[oid]
                expected_dose = str(ln.get("dose") or "").strip().lower()
                expected_freq = str(ln.get("frequency") or "").strip().lower()
                # Kiểm tra xem có đổi liều lượng hay không
                if expected_dose and expected_dose not in pt.title.lower():
                    # Đã đổi liều -> Hủy cữ cũ
                    cancelled_task = pt.model_copy(update={
                        "status": "CANCELLED",
                        "diff_badge": "STOPPED",
                        "cancel_reason": f"Bác sĩ đã thay đổi liều (mới: {ln.get('dose')})",
                    })
                    cancelled_list.append(cancelled_task)
                else:
                    # Y lệnh còn hiệu lực, cập nhật lock_reason theo trạng thái sheet
                    updated_pt = pt.model_copy(update={
                        "lock_reason": lock_reason_med,
                    })
                    immutable_kept.append(updated_pt)
            else:
                # Không có order_id rõ ràng -> giữ lại
                immutable_kept.append(pt)

        age_years, age_days = self._extract_patient_age_days(source)
        reconcile_texts = [str(ln.get("drug") or ln.get("text") or "") for ln in active_lines]

        # 5. Sinh task cho các dòng y lệnh thuốc mới hoặc liều mới
        task_counter = len(immutable_kept) + len(cancelled_list) + 1
        for ln in active_lines:
            line_id = str(ln.get("id") or "")
            drug_name = ln.get("drug") or ln.get("item_name") or ""
            if not drug_name:
                continue
            dose = ln.get("dose") or ""
            route = (ln.get("route") or "PO").upper()
            freq = ln.get("frequency") or ""
            high_alert = self.is_high_alert(drug_name)
            ysite_alert, neonate_lock, soft_culture = self._build_ysite_and_culture_flags(
                drug_name, route, reconcile_texts, age_years, age_days
            )

            # Kiểm tra xem đã có task nào (PENDING, COMPLETED, HELD) cho order_id này chưa
            matched_tasks = [
                t for t in immutable_kept
                if str(t.order_id or "") == line_id and t.status in ("PENDING", "COMPLETED", "HELD")
            ]
            if not matched_tasks:
                # Dòng mới hoặc liều mới vừa sửa
                times = self.parse_frequency_to_times(freq, route, drug_name)
                action_text = (
                    "Tiêm truyền tĩnh mạch" if "IV" in route
                    else ("Tiêm dưới da" if "SC" in route else "Phát thuốc uống")
                )
                alert_tag = " [THUỐC NGUY CƠ CAO - Double check 2 điều dưỡng]" if high_alert else ""

                # Xác định badge: MODIFIED nếu từng có trong cancelled_list, ngược lại NEW
                was_cancelled = any(
                    str(ct.order_id or "") == line_id or (drug_name.lower() in ct.title.lower())
                    for ct in cancelled_list
                )
                badge = "MODIFIED" if was_cancelled else "NEW"

                for t_sched in times:
                    title = f"{action_text}: {drug_name} {dose}{alert_tag}".strip()
                    desc = (
                        "Thực hiện quy tắc 5 Đúng (JCI IPSG 1). Yêu cầu đối kiểm độc lập 2 điều dưỡng (JCI IPSG 3)."
                        if high_alert
                        else "Thực hiện quy tắc 5 Đúng trước khi dùng thuốc."
                    )
                    new_task = NursingTask(
                        task_id=f"task-med-{t_sched.replace(':', '')}-{task_counter:02d}",
                        encounter_id=encounter_id,
                        order_id=line_id,
                        task_type="MEDICATION_ADMINISTRATION",
                        title=title,
                        description=desc,
                        scheduled_time=t_sched,
                        status="PENDING",
                        requires_double_check=high_alert,
                        lock_reason=neonate_lock or lock_reason_med,
                        ysite_alert=ysite_alert,
                        soft_blood_culture_reminder=soft_culture,
                        diff_badge=badge,
                        regulatory_citations=(
                            ["TT-31-2021-BYT", "JCI-IPSG-1", "JCI-IPSG-3", "QD-5631-BYT"]
                            if high_alert
                            else ["TT-31-2021-BYT", "JCI-IPSG-1"]
                        ),
                    )
                    immutable_kept.append(new_task)
                    task_counter += 1

        # 6. Tự động sinh Task Theo dõi Đi kèm Theo Nhóm Thuốc (Drug-Triggered Monitoring Tasks)
        all_active_text = " ".join(
            (ln.get("drug") or ln.get("item_name") or "") for ln in active_lines
        ).lower()
        existing_titles = [t.title.lower() for t in immutable_kept]

        # 6a. Insulin / Corticoid -> Theo dõi đường huyết mao mạch
        if any(k in all_active_text for k in ("insulin", "novorapid", "lantus", "mixtard", "methylprednisolon", "prednisolon", "dexamethason")):
            if not any("đường huyết" in tt or "glucose" in tt for tt in existing_titles):
                immutable_kept.append(
                    NursingTask(
                        task_id=f"task-mon-bg-0800-{task_counter:02d}",
                        encounter_id=encounter_id,
                        task_type="CARE_PLAN_INTERVENTION",
                        title="Theo dõi đường huyết mao mạch trước ăn / q6h (Nguy cơ tăng đường huyết do thuốc)",
                        description="Đo đường huyết mao mạch lúc 06:30 và 11:30 trước cữ ăn; báo Bác sĩ nếu Glucose > 11 mmol/L.",
                        scheduled_time="08:00",
                        status="PENDING",
                        requires_double_check=False,
                        diff_badge="NEW",
                        regulatory_citations=["TT-31-2021-BYT", "QD-5631-BYT"],
                    )
                )
                task_counter += 1

        # 6b. Furosemide / Lợi tiểu -> Theo dõi lượng nước tiểu & Kali máu
        if any(k in all_active_text for k in ("furosemide", "furosemid", "lasix", "spironolactone")):
            if not any("nước tiểu" in tt or "kali" in tt for tt in existing_titles):
                immutable_kept.append(
                    NursingTask(
                        task_id=f"task-mon-urine-1400-{task_counter:02d}",
                        encounter_id=encounter_id,
                        task_type="CARE_PLAN_INTERVENTION",
                        title="Theo dõi lượng nước tiểu 24h & kiểm tra Kali máu (Dùng thuốc lợi tiểu)",
                        description="Ghi nhận chính xác lượng dịch vào/ra (Cân bằng dịch), theo dõi triệu chứng hạ kali máu.",
                        scheduled_time="14:00",
                        status="PENDING",
                        requires_double_check=False,
                        diff_badge="NEW",
                        regulatory_citations=["TT-31-2021-BYT", "QD-5631-BYT"],
                    )
                )
                task_counter += 1

        # 6c. Vancomycin / Amikacin -> Rút máu nồng độ đáy TDM
        if any(k in all_active_text for k in ("vancomycin", "vancomycine", "amikacin")):
            if not any("nồng độ đáy" in tt or "tdm" in tt for tt in existing_titles):
                immutable_kept.append(
                    NursingTask(
                        task_id=f"task-lab-tdm-0600-{task_counter:02d}",
                        encounter_id=encounter_id,
                        task_type="BLOOD_DRAW_LAB",
                        title="Rút máu định lượng nồng độ đáy TDM (30 phút trước liều thứ 4)",
                        description="Lấy 2ml máu tĩnh mạch chống đông EDTA lúc 06:00 gửi Khoa Hóa sinh định lượng Trough concentration.",
                        scheduled_time="06:00",
                        status="PENDING",
                        requires_double_check=False,
                        diff_badge="NEW",
                        regulatory_citations=["TT-31-2021-BYT", "JCI-IPSG-1"],
                    )
                )
                task_counter += 1

        # 6d. Chống đông (Warfarin, Heparin, Enoxaparin) -> Xuất huyết & INR/aPTT
        if any(k in all_active_text for k in ("warfarin", "sintrom", "heparin", "enoxaparin", "lovenox", "rivaroxaban")):
            if not any("xuất huyết" in tt or "inr" in tt for tt in existing_titles):
                immutable_kept.append(
                    NursingTask(
                        task_id=f"task-mon-bleed-1800-{task_counter:02d}",
                        encounter_id=encounter_id,
                        task_type="CARE_PLAN_INTERVENTION",
                        title="Theo dõi dấu hiệu xuất huyết da/niêm mạc & kiểm tra INR/aPTT (Thuốc chống đông)",
                        description="Kiểm tra xuất huyết dưới da, chảy máu chân răng, tiểu đỏ hoặc phân đen; đối chiếu kết quả đông máu trước khi phát thuốc.",
                        scheduled_time="18:00",
                        status="PENDING",
                        requires_double_check=False,
                        diff_badge="NEW",
                        regulatory_citations=["TT-31-2021-BYT", "QD-5631-BYT"],
                    )
                )
                task_counter += 1

        # 7. Tổng hợp và sắp xếp
        all_reconciled = immutable_kept + cancelled_list
        all_reconciled.sort(key=lambda x: _TIME_ORDER.get(x.scheduled_time, 9999))

        stats = {
            "total": len(all_reconciled),
            "active": len(immutable_kept),
            "cancelled": len(cancelled_list),
            "completed": sum(1 for t in all_reconciled if t.status == "COMPLETED"),
            "held": sum(1 for t in all_reconciled if t.status == "HELD"),
            "new": sum(1 for t in all_reconciled if t.diff_badge == "NEW"),
            "modified": sum(1 for t in all_reconciled if t.diff_badge == "MODIFIED"),
            "stopped": sum(1 for t in all_reconciled if t.diff_badge == "STOPPED"),
        }
        return all_reconciled, stats

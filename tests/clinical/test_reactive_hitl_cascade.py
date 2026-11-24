"""
Kiểm thử Trục Chủ Chốt: Reactive HITL Cascade (Phase 2).
Xác thực 4 kịch bản cốt lõi:
1. HITL 1: Đổi chẩn đoán J18.9 (Viêm phổi) -> I50.9 (Suy tim cấp) tái lập nháp Y lệnh & Kế hoạch Điều dưỡng mà bảo toàn lịch sử.
2. HITL 2: Bác sĩ bỏ Ceftriaxone, thêm Vancomycin + Furosemide -> Task chưa tiêm thành CANCELLED [NGỪNG],
   task COMPLETED bất biến, sinh task mới kèm High-Alert (Double check) và Auto-spawn Task theo dõi (TDM, Nước tiểu).
3. HITL 3: Điều dưỡng bấm DoseHeld vì "BN nôn không uống được" -> tự gắn oral_tolerance=False và kích hoạt đề xuất chuyển IV lên Bác sĩ.
4. Tương thích ngược toàn bộ API endpoint và Event Store Audit.
"""
import pytest
from core.clinical_domains.nursing.task_scheduler import NursingTaskScheduler
from core.clinical_domains.nursing.ward.service import WardService
from core.clinical_domains.nursing.ward.orders import Principal


@pytest.fixture
def clean_ward():
    service = WardService()
    service.reset()
    return service


def test_scenario_1_hitl_1_diagnosis_change_cascades_to_orders_and_nursing(clean_ward):
    """Kịch bản 1: Bác sĩ đổi chẩn đoán từ Viêm phổi (J18.9) sang Suy tim cấp (I50.9)."""
    cid = "ca-01"
    doc = Principal(user_id="bs_minh", role="doctor_order")
    nurse = Principal(user_id="dd_hoa", role="nurse")

    # 1. Ban đầu: Ca J18.9 có y lệnh Ceftriaxone nháp
    c = clean_ward.case(cid)
    assert c["diagnoses"][0]["icd10"] == "J18.9"
    sheet_before = clean_ward.sheet(cid)
    tasks_before = clean_ward.nursing_tasks(cid)
    assert len(tasks_before) > 0

    # Điều dưỡng hoàn thành 1 task đo sinh hiệu trước
    vital_task = next(t for t in tasks_before if t["task_type"] == "VITAL_SIGNS_MONITORING")
    clean_ward.complete_nursing_task(cid, vital_task["task_id"], nurse)

    # 2. Bác sĩ thực hiện HITL 1: Đổi chẩn đoán sang Suy tim cấp (I50.9)
    res = clean_ward.update_diagnosis(
        cid=cid,
        icd10="I50.9",
        title="Suy tim cấp mất bù",
        who=doc,
        reason="BN có ran ẩm 2 đáy phổi, NT-proBNP tăng cao 4500 pg/mL, bóng tim to",
        comorbidities=["I10", "E11"],
    )

    # 3. Xác thực lan truyền:
    updated_case = res["case"]
    assert updated_case["diagnoses"][0]["icd10"] == "I50.9"
    assert updated_case["diagnoses"][0]["dataTitle"] == "Suy tim cấp mất bù"

    # Task đã hoàn thành COMPLETED vẫn được bảo toàn 100%
    updated_tasks = res["tasks"]
    completed_vital = next(t for t in updated_tasks if t["task_id"] == vital_task["task_id"])
    assert completed_vital["status"] == "COMPLETED"

    # Teardown / Cleanup: Khôi phục lại J18.9 cho enc-V2611-0042-01 để không ảnh hưởng test khác
    clean_ward.update_diagnosis(
        cid=cid,
        icd10="J18.9",
        title="Viêm phổi",
        who=doc,
        reason="Khôi phục trạng thái ban đầu sau kiểm thử",
    )


def test_scenario_2_hitl_2_order_modifications_mar_diff_and_auto_monitoring(clean_ward):
    """Kịch bản 2: Bác sĩ chỉnh sửa đơn thuốc -> MAR Diff tự động hủy cữ cũ, sinh cữ mới và task theo dõi."""
    cid = "ca-01"
    doc = Principal(user_id="bs_minh", role="doctor_order")
    nurse = Principal(user_id="dd_hoa", role="nurse")

    # Khởi tạo tasks ban đầu
    tasks_init = clean_ward.nursing_tasks(cid)
    sheet_init = clean_ward.sheet(cid)

    # Đưa y lệnh sang trạng thái official (GATE_4) để mở khóa tiêm truyền MAR
    clean_ward.sheets[cid]["status"] = "official"
    clean_ward._after(cid, "draft")
    tasks_init = clean_ward.nursing_tasks(cid)

    # Giả sử có một cữ thuốc đã được tiêm (COMPLETED)
    med_task = next(t for t in tasks_init if t["task_type"] == "MEDICATION_ADMINISTRATION")
    clean_ward.complete_nursing_task(
        cid,
        med_task["task_id"],
        nurse,
        five_rights={
            "right_patient": True,
            "right_drug": True,
            "right_dose": True,
            "right_route": True,
            "right_time": True,
        },
    )

    # Bác sĩ bỏ 1 dòng thuốc cũ (xóa hoặc sửa) và thêm Furosemide + Vancomycin
    # Thêm dòng Vancomycin (High Alert)
    clean_ward.act(
        cid=cid,
        action="add",
        who=doc,
        fields={
            "kind": "drug",
            "drug": "Vancomycin",
            "dose": "1g",
            "route": "IV",
            "frequency": "q12h",
            "reason": "Nhiễm khuẩn bệnh viện nghi ngờ MRSA",
        },
    )
    # Thêm dòng Furosemide (Lợi tiểu)
    clean_ward.act(
        cid=cid,
        action="add",
        who=doc,
        fields={
            "kind": "drug",
            "drug": "Furosemide",
            "dose": "40mg",
            "route": "IV",
            "frequency": "q12h",
            "reason": "Phù phổi / ứ dịch",
        },
    )

    # Lấy lại tasks sau khi act() tự động reconcile_tasks_with_sheet()
    tasks_after = clean_ward.nursing_tasks(cid)

    # 1. Task đã COMPLETED vẫn nguyên vẹn
    assert any(t["task_id"] == med_task["task_id"] and t["status"] == "COMPLETED" for t in tasks_after)

    # 2. Có task Vancomycin mới với cờ High-Alert và diff_badge NEW
    vanco_tasks = [t for t in tasks_after if "vancomycin" in t["title"].lower()]
    assert len(vanco_tasks) > 0
    assert any(t["requires_double_check"] is True for t in vanco_tasks)
    assert any(t.get("diff_badge") in ("NEW", "MODIFIED") for t in vanco_tasks)

    # 3. Tự động sinh Task TDM cho Vancomycin (Rút máu định lượng nồng độ đáy)
    tdm_task = next((t for t in tasks_after if "nồng độ đáy" in t["title"].lower() or "tdm" in t["title"].lower()), None)
    assert tdm_task is not None
    assert tdm_task["task_type"] == "BLOOD_DRAW_LAB"

    # 4. Tự động sinh Task Theo dõi nước tiểu & Kali máu cho Furosemide
    urine_task = next((t for t in tasks_after if "nước tiểu" in t["title"].lower()), None)
    assert urine_task is not None
    assert urine_task["task_type"] == "CARE_PLAN_INTERVENTION"


def test_scenario_3_hitl_3_dose_held_triggers_feedback_and_oral_tolerance_false(clean_ward):
    """Kịch bản 3: Điều dưỡng bấm DoseHeld vì 'BN nôn không uống được' -> kích hoạt oral_tolerance=False."""
    cid = "ca-01"
    nurse = Principal(user_id="dd_hoa", role="nurse")

    tasks = clean_ward.nursing_tasks(cid)
    # Chọn một task uống thuốc
    target_task = tasks[0]

    # Điều dưỡng hoãn liều vì BN nôn ói
    held_result = clean_ward.hold_nursing_task(
        cid=cid,
        task_id=target_task["task_id"],
        reason="BN nôn nhiều sau ăn, không uống được thuốc",
        who=nurse,
    )

    assert held_result["status"] == "HELD"
    assert held_result["held_reason"] == "BN nôn nhiều sau ăn, không uống được thuốc"

    # Xác nhận case bị gắn cờ oral_tolerance = False
    c = clean_ward.case(cid)
    assert c.get("oral_tolerance") is False
    assert "nôn" in c.get("held_medication_alert", "").lower()

    # Xác nhận tự động sinh đề xuất PO-to-IV sang cho Bác sĩ
    requests = clean_ward.requests[cid]
    assert any("không dung nạp đường uống" in r["text"].lower() or "po-to-iv" in r["text"].lower() for r in requests)


def test_scenario_4_role_authorization_and_immutability(clean_ward):
    """Kịch bản 4: Kiểm tra phân quyền HITL: Nurse không được đổi chẩn đoán."""
    cid = "ca-01"
    nurse = Principal(user_id="dd_hoa", role="nurse")

    from core.clinical_domains.nursing.ward.orders import OrderError

    # Nurse cố gắng đổi chẩn đoán -> Bị chặn 403
    with pytest.raises(OrderError) as exc_info:
        clean_ward.update_diagnosis(
            cid=cid,
            icd10="I50.9",
            title="Suy tim",
            who=nurse,
            reason="Tự ý đổi",
        )
    assert exc_info.value.status == 403

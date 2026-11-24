"""
CarePulse Live Clinical Decision Trace
Trực tiếp thực thi và in toàn bộ chuỗi quyết định lâm sàng 3 đầu ra cốt lõi.
"""
from pprint import pprint
from core.clinical_domains.doctor.hybrid_pipeline import get_hybrid_pipeline, FilterContext

pipeline = get_hybrid_pipeline()

ctx = FilterContext(
    patient_id="PATIENT-DEMO-01",
    age=68,
    sex="M",
    is_pregnant=False,
    comorbidities=["Suy tim sung huyết (Heart Failure - I50)", "Bệnh thận mạn giai đoạn 3 (CKD - N18)"],
    active_meds=["Warfarin", "Furosemide"],
    allergies=["Penicillin"],
    symptoms=["symp-fever", "symp-cough", "symp-purulent-sputum", "symp-pleuritic-chest-pain", "symp-dyspnea"],
    vitals={"sbp": 95, "dbp": 60, "rr": 28, "spo2": 91, "temp": 39.0, "hr": 110},
    lab_results={"bun": 9.5, "creatinine": 150.0, "egfr": 42.0, "wbc": 14.8, "crp": 85.0, "lactate": 1.6}
)

res = pipeline.execute_diagnostic_pipeline(ctx)

print("\n==================== 1. CHẨN ĐOÁN LÂM SÀNG & DDX ====================")
print("Chẩn đoán chính (Primary Dx):", res["primary_diagnosis"]["icd10"], "-", res["primary_diagnosis"]["title"])
print("Độ tin cậy (Probability):", res["primary_diagnosis"].get("probability"), "| Raw Score:", res["primary_diagnosis"].get("raw_score"))
print("\nTop 5 Chẩn đoán phân biệt (Differential Diagnoses):")
for d in res["differential_diagnoses"]:
    print(f"  * [{d['icd10']}] {d.get('name_vi', d.get('title'))}: Xác suất={d.get('probability')}, Triệu chứng khớp={d.get('matched_symptoms')}")

print("\n==================== 2. PHÁN ĐOÁN LUỒNG ĐIỀU TRỊ (DISPOSITION) ====================")
print("Luồng điều trị đề xuất:", res["disposition"]["recommendation"])
print("Phân tầng độ nặng:", res["disposition"]["severity_tier"])
print("Điểm CURB-65:", res["curb65"]["score"], "| Diễn giải:", res["curb65"]["recommendation"])
print("Lý giải lâm sàng:", res["disposition"]["primary_justification"])
print("Tiêu chí nhập viện thỏa mãn:")
for c in res["disposition"]["admission_criteria_met"]:
    print(f"  - {c}")

print("\n==================== 3. Y LỆNH TIÊN QUYẾT (PREREQUISITE ORDERS) ====================")
orders = res["prerequisite_orders"]
print("\n--- A. CẬN LÂM SÀNG BẮT BUỘC TRƯỚC ĐIỀU TRỊ (MANDATORY WORKUP) ---")
for w in orders["workup_orders"]:
    flag = " [BẮT BUỘC TRƯỚC KHÁNG SINH]" if w.get("pre_medication_mandatory") else ""
    print(f"  * [{w.get('priority', 'STAT')}] {w.get('name')} (LOINC: {w.get('loinc', 'N/A')}){flag}")
    if w.get("rationale"):
        print(f"    -> Lý giải chuyên môn: {w.get('rationale')}")

print("\n--- B. DƯỢC LÝ KINH NGHIỆM ĐÃ QUA LƯỚI AN TOÀN TIỀN ĐỊNH ---")
for t in orders["treatment_orders"]:
    print(f"  * {t.get('drug_generic')}: Liều {t.get('dose', '')} | Đường dùng {t.get('route', '')} | Tần suất {t.get('frequency', '')}")
    if t.get("reason"):
        print(f"    -> Lý do chọn/thay thế: {t.get('reason')}")
    if t.get("safety_warnings"):
        for sw in t.get("safety_warnings"):
            print(f"    -> Cảnh báo giám sát: {sw.get('message', sw)}")

print("\n--- C. DANH MỤC THUỐC BỊ CHẶN ĐỨNG (VETOED DRUGS) ---")
for v in orders["vetoed_drugs"]:
    print(f"  * [VETO CHẶN CỨNG] Thuốc: {v['drug']}")
    for r in v["reasons"]:
        print(f"    -> Vi phạm an toàn: {r}")

print("\n--- D. THAY THẾ PHÁC ĐỒ AN TOÀN (REGIMEN SUBSTITUTIONS) ---")
for a in orders["safety_alerts"]:
    print(f"  * [{a.get('type')}] {a.get('message', '')}")

print("\n--- E. Y LỆNH CHĂM SÓC & GIÁM SÁT ĐIỀU DƯỠNG ---")
pprint(orders["nursing_orders"])


print("\n\n#####################################################################")
print("### CA 2: SẢN PHỤ 29 TUỔI MANG THAI 32 TUẦN - TIỀN SẢN GIẬT NẶNG ###")
print("#####################################################################")

ctx_preg = FilterContext(
    patient_id="PATIENT-PREG-02",
    age=29,
    sex="F",
    is_pregnant=True,
    trimester=3,
    comorbidities=["Đái tháo đường thai kỳ (O24.4)"],
    active_meds=["Insulin NPH"],
    allergies=[],
    symptoms=["symp-headache", "symp-edema-lower-extremities", "symp-hypertension"],
    vitals={"sbp": 160, "dbp": 105, "rr": 18, "spo2": 99, "temp": 36.8, "hr": 88},
    lab_results={"creatinine": 88.0, "platelets": 175.0, "alt": 32.0, "ast": 35.0, "glucose": 7.2}
)

res_preg = pipeline.execute_diagnostic_pipeline(ctx_preg)

print("\n==================== 1. CHẨN ĐOÁN LÂM SÀNG & DDX ====================")
print("Chẩn đoán chính (Primary Dx):", res_preg["primary_diagnosis"]["icd10"], "-", res_preg["primary_diagnosis"]["title"])
print("Độ tin cậy (Probability):", res_preg["primary_diagnosis"].get("probability"), "| Raw Score:", res_preg["primary_diagnosis"].get("raw_score"))

print("\n==================== 2. PHÁN ĐOÁN LUỒNG ĐIỀU TRỊ (DISPOSITION) ====================")
print("Luồng điều trị đề xuất:", res_preg["disposition"]["recommendation"])
print("Phân tầng độ nặng:", res_preg["disposition"]["severity_tier"])
print("Lý giải lâm sàng:", res_preg["disposition"]["primary_justification"])

print("\n==================== 3. Y LỆNH TIÊN QUYẾT (PREREQUISITE ORDERS) ====================")
orders_preg = res_preg["prerequisite_orders"]
print("--- A. CẬN LÂM SÀNG BẮT BUỘC TRƯỚC ĐIỀU TRỊ ---")
for w in orders_preg["workup_orders"]:
    print(f"  * [{w.get('priority', 'STAT')}] {w.get('name')} (LOINC: {w.get('loinc', 'N/A')}) -> {w.get('rationale')}")

print("\n--- B. DƯỢC LÝ KINH NGHIỆM ĐÃ QUA LƯỚI AN TOÀN ---")
for t in orders_preg["treatment_orders"]:
    print(f"  * {t.get('drug_generic')}: Liều {t.get('dose', '')} | Đường {t.get('route', '')} | Tần suất {t.get('frequency', '')}")

print("\n--- C. CẢNH BÁO AN TOÀN SẢN KHOA ---")
for a in orders_preg["safety_alerts"]:
    print(f"  * [{a.get('type')}] {a.get('message', '')}")

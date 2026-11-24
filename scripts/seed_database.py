"""Database Seeding & Synchronization Script for CarePulse.

Populates relational databases from SSOT source files:
1. data/patients/patients.db:
   - DDL: data/patients/schema.sql
   - Source: data/patients/seeds/clinical_cases.json
   - Tables: patients, encounters, patient_vitals, patient_labs, patient_diagnoses, clinical_orders
2. data/pharmacist/formulary.db:
   - DDL: data/pharmacist/formulary_schema.sql
   - Sources: knowledge/shared_standards/drug_catalogue.yaml,
              data/pharmacist/lookup/bhyt_tt20_2022.json,
              data/pharmacist/lookup/qd5948_ccd.json
   - Tables: hospital_formulary, bhyt_reimbursement, qd5948_contraindications
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
import sqlite3
import sys
import yaml

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("DatabaseSeeder")

REPO_ROOT = Path(__file__).resolve().parents[1]
PATIENTS_DIR = REPO_ROOT / "data" / "patients"
PATIENTS_DB_PATH = PATIENTS_DIR / "patients.db"
PATIENTS_SCHEMA_PATH = PATIENTS_DIR / "schema.sql"
CLINICAL_CASES_PATH = PATIENTS_DIR / "seeds" / "clinical_cases.json"

PHARMACIST_DIR = REPO_ROOT / "data" / "pharmacist"
FORMULARY_DB_PATH = PHARMACIST_DIR / "formulary.db"
FORMULARY_SCHEMA_PATH = PHARMACIST_DIR / "formulary_schema.sql"
DRUG_CATALOGUE_PATH = REPO_ROOT / "knowledge" / "shared_standards" / "drug_catalogue.yaml"
BHYT_PATH = PHARMACIST_DIR / "lookup" / "bhyt_tt20_2022.json"
CCD_PATH = PHARMACIST_DIR / "lookup" / "qd5948_ccd.json"


def seed_patients_db() -> int:
    """Build and populate data/patients/patients.db."""
    logger.info(f"--- Seeding Patients Database: {PATIENTS_DB_PATH} ---")
    if not PATIENTS_SCHEMA_PATH.exists():
        logger.error(f"Schema not found: {PATIENTS_SCHEMA_PATH}")
        return 0

    if not CLINICAL_CASES_PATH.exists():
        logger.error(f"Clinical cases seed not found: {CLINICAL_CASES_PATH}")
        return 0

    with open(CLINICAL_CASES_PATH, "r", encoding="utf-8") as f:
        cases_data = json.load(f)

    with open(PATIENTS_SCHEMA_PATH, "r", encoding="utf-8") as f:
        schema_sql = f.read()

    PATIENTS_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(PATIENTS_DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.executescript(schema_sql)

    patients_inserted = 0
    encounters_inserted = 0
    vitals_inserted = 0
    labs_inserted = 0
    diagnoses_inserted = 0
    orders_inserted = 0
    mars_inserted = 0
    care_notes_inserted = 0

    cursor = conn.cursor()

    for p in cases_data.get("patients", []):
        pid = p["patient_id"]
        chronic_json = json.dumps(p.get("chronic_conditions", []), ensure_ascii=False)
        allergies_json = json.dumps(p.get("known_allergies", []), ensure_ascii=False)
        meds_json = json.dumps(p.get("home_medications", []), ensure_ascii=False)

        cursor.execute("""
            INSERT OR REPLACE INTO patients (
                patient_id, national_id_hash, full_name, dob_year, gender, blood_type,
                chronic_conditions, known_allergies, home_medications
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            pid,
            p.get("national_id_hash"),
            p.get("full_name"),
            p.get("dob_year", 1960),
            p.get("gender", "male"),
            p.get("blood_type", "O+"),
            chronic_json,
            allergies_json,
            meds_json,
        ))
        patients_inserted += 1

        for enc in p.get("encounters", []):
            eid = enc["encounter_id"]
            enc_data_json = json.dumps(enc, ensure_ascii=False)
            admitted_at = enc.get("admitted_at") or "2026-11-18T08:00:00+07:00"
            discharged_at = enc.get("discharged_at")
            enc_type = enc.get("encounter_type", "inpatient")
            stage = enc.get("stage", "intake")
            t_day = enc.get("treatment_day", 1)

            cursor.execute("""
                INSERT OR REPLACE INTO encounters (
                    encounter_id, patient_id, patient_name, age, gender,
                    ward_id, bed_number, encounter_type, admitted_at, discharged_at,
                    current_stage, treatment_day, attending_physician, primary_nurse,
                    gate_status, data_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                eid,
                pid,
                p.get("full_name"),
                2026 - p.get("dob_year", 1960),
                p.get("gender", "male"),
                enc.get("department") or enc.get("room"),
                enc.get("bed"),
                enc_type,
                admitted_at,
                discharged_at,
                stage,
                t_day,
                enc.get("attending_physician", "BS. Trưởng ca"),
                enc.get("primary_nurse", "ĐD. Trưởng ca"),
                json.dumps(enc.get("gate_status", {}), ensure_ascii=False),
                enc_data_json,
            ))
            encounters_inserted += 1

            # Vitals
            vitals = enc.get("vitals", {})
            if vitals:
                cursor.execute("""
                    INSERT INTO patient_vitals (
                        encounter_id, temp, hr, sbp, dbp, rr, spo2
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    eid,
                    vitals.get("temp"),
                    vitals.get("hr"),
                    vitals.get("sbp"),
                    vitals.get("dbp"),
                    vitals.get("rr"),
                    vitals.get("spo2"),
                ))
                vitals_inserted += 1

            # Labs
            labs_dict = enc.get("labs", {})
            for loinc, l_data in labs_dict.items():
                if isinstance(l_data, dict):
                    cursor.execute("""
                        INSERT INTO patient_labs (
                            encounter_id, loinc_code, test_name, value, unit, flag
                        ) VALUES (?, ?, ?, ?, ?, ?)
                    """, (
                        eid,
                        loinc,
                        l_data.get("name", loinc),
                        float(l_data.get("value", 0.0)),
                        l_data.get("unit", ""),
                        l_data.get("flag", "normal"),
                    ))
                    labs_inserted += 1
                elif isinstance(l_data, (int, float)):
                    cursor.execute("""
                        INSERT INTO patient_labs (
                            encounter_id, loinc_code, test_name, value, unit, flag
                        ) VALUES (?, ?, ?, ?, ?, ?)
                    """, (
                        eid,
                        loinc,
                        loinc,
                        float(l_data),
                        "",
                        "normal",
                    ))
                    labs_inserted += 1

            # Diagnoses
            for d in enc.get("diagnoses", []):
                cursor.execute("""
                    INSERT INTO patient_diagnoses (
                        encounter_id, icd10_code, title, is_primary, probability, source_id
                    ) VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    eid,
                    d.get("icd10", "UNKNOWN"),
                    d.get("title", ""),
                    1 if d.get("is_primary") else 0,
                    float(d.get("probability", 1.0)),
                    d.get("source_id", "src-by-cap-2020"),
                ))
                diagnoses_inserted += 1

            # Orders
            # Orders
            for ord_item in enc.get("orders", []):
                oid = ord_item.get("id") or f"ord-{eid}-{orders_inserted+1}"
                order_type = ord_item.get("order_type") or ord_item.get("kind", "medication")
                item_name = ord_item.get("item_name") or ord_item.get("drug") or ord_item.get("item", "")
                is_active = ord_item.get("status") == "active" or ord_item.get("is_verified", False) is True
                order_status = "GATE4_SIGNED" if is_active else "DRAFT"
                cursor.execute("""
                    INSERT OR REPLACE INTO clinical_orders (
                        order_id, encounter_id, order_type, item_name, dosage, route,
                        frequency, instructions, status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    oid,
                    eid,
                    order_type,
                    item_name,
                    ord_item.get("dose", ""),
                    ord_item.get("route", ""),
                    ord_item.get("frequency", ""),
                    ord_item.get("instructions") or ord_item.get("note", ""),
                    order_status,
                ))
                orders_inserted += 1

                # 7. Medication Administration Records (MAR 24h) for inpatient active orders
                if enc_type in ("inpatient", "emergency") and is_active and order_type == "medication":
                    date_prefix = admitted_at[:10] if len(admitted_at) >= 10 else "2026-11-18"
                    scheduled_1 = f"{date_prefix}T08:00:00+07:00"
                    admin_1 = f"{date_prefix}T08:05:00+07:00"
                    cursor.execute("""
                        INSERT INTO medication_administration_records (
                            order_id, scheduled_time, administered_time, nurse_id, status_5_rights, actual_dose, notes
                        ) VALUES (?, ?, ?, ?, 'PASSED', ?, 'Đã thực hiện đúng y lệnh 5 Đúng, người bệnh dung nạp tốt.')
                    """, (
                        oid,
                        scheduled_1,
                        admin_1,
                        enc.get("primary_nurse", "ĐD. Nguyễn Thị Mai"),
                        ord_item.get("dose", "1 liều"),
                    ))
                    mars_inserted += 1

            # 8. Nursing Care Notes (Mẫu số 09/BV-01) for Inpatient Encounters
            if enc_type == "inpatient":
                date_prefix = admitted_at[:10] if len(admitted_at) >= 10 else "2026-11-18"
                if eid == "enc-V2611-0042-01":
                    cursor.execute("""
                        INSERT OR REPLACE INTO nursing_care_notes (
                            note_id, encounter_id, shift_date, shift_type, nurse_name,
                            dien_bien_benh, can_thiep_cham_soc, danh_gia_luong_gia
                        ) VALUES (?, ?, ?, 'morning', ?, ?, ?, ?)
                    """, (
                        f"note-{eid}-d1-m",
                        eid,
                        date_prefix,
                        "ĐD. Nguyễn Thị Mai",
                        "Người bệnh tỉnh, tiếp xúc tốt. Còn sốt 38.2°C, ho khạc đờm vàng đục lượng vừa, tức ngực phải khi ho sâu, khó thở nhẹ khi gắng sức, SpO2 96% khí phòng.",
                        "Thực hiện thuốc tiêm Ceftriaxone 1g IV chậm qua catheter tĩnh mạch lúc 08:05 (đảm bảo 5 Đúng). Đo dấu hiệu sinh tồn. Hướng dẫn thở chúm môi và ho khạc đờm hiệu quả. Hỗ trợ tư thế nằm đầu cao 30-45 độ.",
                        "Sau tiêm thuốc không có dấu hiệu dị ứng hay phản vệ. Người bệnh đỡ khó thở hơn, đờm khạc dễ hơn. Tiếp tục theo dõi thân nhiệt và hô hấp ca chiều.",
                    ))
                    cursor.execute("""
                        INSERT OR REPLACE INTO nursing_care_notes (
                            note_id, encounter_id, shift_date, shift_type, nurse_name,
                            dien_bien_benh, can_thiep_cham_soc, danh_gia_luong_gia
                        ) VALUES (?, ?, ?, 'afternoon', ?, ?, ?, ?)
                    """, (
                        f"note-{eid}-d1-a",
                        eid,
                        date_prefix,
                        "ĐD. Trần Văn Bình",
                        "Người bệnh tỉnh, nhiệt độ hạ 37.6°C, thở êm 19 l/p, SpO2 97%. Đỡ mệt, ăn được 1/2 bát cháo loãng.",
                        "Truyền Levofloxacin 500mg/100ml IV nhỏ giọt tĩnh mạch 60 giọt/phút lúc 14:10 theo y lệnh. Kiểm tra vị trí kim luồn không sưng đau. Động viên người bệnh uống nhiều nước ấm.",
                        "Hết chai truyền, người bệnh êm, không rét run, sinh hiệu ổn định.",
                    ))
                    care_notes_inserted += 2
                elif eid == "enc-V2611-0211-01":  # ca-06
                    cursor.execute("""
                        INSERT OR REPLACE INTO nursing_care_notes (
                            note_id, encounter_id, shift_date, shift_type, nurse_name,
                            dien_bien_benh, can_thiep_cham_soc, danh_gia_luong_gia
                        ) VALUES (?, ?, ?, 'morning', ?, ?, ?, ?)
                    """, (
                        f"note-{eid}-d1-m",
                        eid,
                        date_prefix,
                        "ĐD. Lê Thị Lan",
                        "Người bệnh 78 tuổi, tỉnh, kêu đau nhiều hai khớp gối khi cử động (VAS 6/10), hạn chế đi lại. Không phù ngoại biên, tim loạn nhịp hoàn toàn (rung nhĩ), SpO2 96%.",
                        "Cho uống Paracetamol 500mg lúc 08:00 sau ăn. Chườm ấm hai khớp gối, hướng dẫn bài tập vận động nhẹ tại giường. Đánh giá nguy cơ ngã (Thang Morse 55 điểm - Nguy cơ cao): kéo thanh chắn giường 2 bên, gắn chuông gọi điều dưỡng trong tầm với.",
                        "Sau dùng thuốc 1 giờ điểm đau giảm xuống VAS 4/10. Người bệnh an tâm nghỉ ngơi trên giường có thanh chắn an toàn.",
                    ))
                    care_notes_inserted += 1
                else:
                    cursor.execute("""
                        INSERT OR REPLACE INTO nursing_care_notes (
                            note_id, encounter_id, shift_date, shift_type, nurse_name,
                            dien_bien_benh, can_thiep_cham_soc, danh_gia_luong_gia
                        ) VALUES (?, ?, ?, 'morning', ?, ?, ?, ?)
                    """, (
                        f"note-{eid}-d1-m",
                        eid,
                        date_prefix,
                        enc.get("primary_nurse", "ĐD. Trưởng ca"),
                        f"Người bệnh tỉnh, tiếp xúc tốt, sinh hiệu ổn định. Đang điều trị nội trú theo dõi sát.",
                        f"Thực hiện y lệnh thuốc theo lịch MAR 24h, kiểm tra vị trí tiêm/truyền. Hướng dẫn chế độ dinh dưỡng và nghỉ ngơi.",
                        "Người bệnh hợp tác tốt, chưa ghi nhận phản ứng bất thường.",
                    ))
                    care_notes_inserted += 1

    conn.commit()
    conn.close()

    logger.info(
        f"Patients DB Seeded Successfully: {patients_inserted} patients, {encounters_inserted} encounters, "
        f"{vitals_inserted} vitals, {labs_inserted} labs, {diagnoses_inserted} diagnoses, {orders_inserted} orders, "
        f"{mars_inserted} MARs, {care_notes_inserted} care notes."
    )
    return encounters_inserted


def seed_formulary_db() -> int:
    """Build and populate data/pharmacist/formulary.db."""
    logger.info(f"--- Seeding Formulary Database: {FORMULARY_DB_PATH} ---")
    if not FORMULARY_SCHEMA_PATH.exists():
        logger.error(f"Formulary schema not found: {FORMULARY_SCHEMA_PATH}")
        return 0

    with open(FORMULARY_SCHEMA_PATH, "r", encoding="utf-8") as f:
        schema_sql = f.read()

    FORMULARY_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(FORMULARY_DB_PATH)
    conn.executescript(schema_sql)
    cursor = conn.cursor()

    drugs_inserted = 0
    bhyt_inserted = 0
    ccd_inserted = 0

    # 1. Hospital Formulary from drug_catalogue.yaml
    if DRUG_CATALOGUE_PATH.exists():
        with open(DRUG_CATALOGUE_PATH, "r", encoding="utf-8") as f:
            cat_data = yaml.safe_load(f) or {}

        for d in cat_data.get("drugs", []):
            d_key = d.get("key", "")
            gen_name = d.get("generic_name", d_key)
            atc = d.get("atc_code", "UNKNOWN")
            brands = d.get("brand_names", [gen_name])
            routes = d.get("routes", ["ORAL"])
            is_high_alert = 1 if d_key in ("warfarin", "heparin", "insulin", "enoxaparin", "potassium-chloride") else 0

            for brand in brands:
                drug_id = f"DRUG-{atc}-{brand.upper()[:6]}"
                cursor.execute("""
                    INSERT OR REPLACE INTO hospital_formulary (
                        drug_id, brand_name, generic_name, atc_code, dosage_form,
                        strength, route, is_high_alert, is_active
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)
                """, (
                    drug_id,
                    brand.title(),
                    gen_name,
                    atc,
                    "Viên / Lọ tiêm",
                    "Tiêu chuẩn",
                    ", ".join(routes),
                    is_high_alert,
                ))
                drugs_inserted += 1

    # 2. BHYT Reimbursement from bhyt_tt20_2022.json
    if BHYT_PATH.exists():
        with open(BHYT_PATH, "r", encoding="utf-8") as f:
            bhyt_data = json.load(f)
        for row in bhyt_data.get("rows", []):
            if isinstance(row, dict) and "name" in row:
                cursor.execute("""
                    INSERT INTO bhyt_reimbursement (
                        atc_code, generic_name, hospital_rank_eligibility, reimbursement_rate, clinical_conditions
                    ) VALUES (?, ?, ?, ?, ?)
                """, (
                    row.get("group", "UNKNOWN"),
                    row.get("name", ""),
                    "Hạng Đặc biệt, I, II, III",
                    1.0,
                    f"Trang {row.get('page', 0)} TT20/2022/TT-BYT",
                ))
                bhyt_inserted += 1

    # 3. Contraindicated combinations from qd5948_ccd.json
    if CCD_PATH.exists():
        with open(CCD_PATH, "r", encoding="utf-8") as f:
            ccd_data = json.load(f)
        for pair in ccd_data.get("pairs", []):
            if isinstance(pair, dict) and "a" in pair and "b" in pair:
                pair_id = f"CCD-{pair.get('stt', ccd_inserted+1):03d}"
                cursor.execute("""
                    INSERT OR REPLACE INTO qd5948_contraindications (
                        pair_id, drug_a, drug_b, severity_level, clinical_consequence, action_required
                    ) VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    pair_id,
                    pair.get("a"),
                    pair.get("b"),
                    "CONTRAINDICATED",
                    pair.get("consequence", "Tương tác nguy hiểm"),
                    pair.get("management", "DO_NOT_COMBINE"),
                ))
                ccd_inserted += 1

    conn.commit()
    conn.close()

    logger.info(
        f"Formulary DB Seeded Successfully: {drugs_inserted} drugs, {bhyt_inserted} BHYT records, {ccd_inserted} contraindications."
    )
    return drugs_inserted


def main() -> None:
    seed_patients_db()
    seed_formulary_db()
    logger.info("All Databases Seeded and Organized Cleanly in data/!")


if __name__ == "__main__":
    main()

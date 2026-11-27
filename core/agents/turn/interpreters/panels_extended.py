"""6 Extended IPanelInterpreter Plugins completing the 10-Panel Clinical Lab & Imaging Suite."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from core.agents.turn.interpreters.base import IPanelInterpreter, PanelInterpretation


def _pick(labs: Dict[str, float], *keys: str) -> Optional[float]:
    for k in keys:
        if k in labs:
            return labs[k]
    return None


class HepaticBiliaryInterpreter(IPanelInterpreter):
    """Panel 5: Gan mật (R-ratio hủy tế bào vs ứ mật, Child-Pugh / MELD proxy)."""

    @property
    def panel_id(self) -> str:
        return "PANEL_HEPATIC_BILIARY"

    @property
    def panel_name_vi(self) -> str:
        return "Panel Gan mật (R-ratio / Suy tế bào gan / Ứ mật)"

    def can_handle(self, labs: Dict[str, float]) -> bool:
        return any(k in labs for k in ("alt", "1742-6", "ast", "1920-8", "alp", "bilirubin", "1975-2", "nh3"))

    def interpret(self, labs: Dict[str, float], patient_context: Optional[Dict[str, Any]] = None) -> PanelInterpretation:
        alt = _pick(labs, "alt", "1742-6")
        ast = _pick(labs, "ast", "1920-8")
        alp = _pick(labs, "alp", "6768-6")
        bili = _pick(labs, "bilirubin", "1975-2")
        nh3 = _pick(labs, "nh3", "ammonia")

        calcs: Dict[str, Any] = {}
        syndromes: List[str] = []
        findings: List[str] = []
        severity = "NORMAL"

        if alt is not None and alp is not None and alp > 0:
            # ULN chuẩn tham chiếu: ALT 40 U/L, ALP 120 U/L
            r_ratio = round((alt / 40.0) / (alp / 120.0), 2)
            calcs["r_ratio"] = r_ratio
            if r_ratio >= 5.0:
                syndromes.append("HEPATOCELLULAR_INJURY")
                findings.append(f"Tổn thương hủy tế bào gan (R-ratio = {r_ratio} >= 5.0, ALT={alt} U/L).")
                severity = "CRITICAL" if alt >= 400.0 else "WARNING"
            elif r_ratio <= 2.0:
                syndromes.append("CHOLESTATIC_PATTERN")
                findings.append(f"Kiểu ứ mật (R-ratio = {r_ratio} <= 2.0, ALP={alp} U/L) — siêu âm đường mật.")
                severity = "WARNING"
            else:
                syndromes.append("MIXED_HEPATIC_INJURY")
                findings.append(f"Tổn thương gan hỗn hợp (R-ratio = {r_ratio}).")
                severity = "WARNING"

        if bili is not None and bili >= 51.0:
            severity = "WARNING" if severity == "NORMAL" else severity
            findings.append(f"Tăng Bilirubin toàn phần rõ ({bili} µmol/L) — lưu ý chỉnh liều thuốc chuyển hóa qua gan.")

        wh_raw = (patient_context or {}).get("west_haven_grade")
        west_haven = int(wh_raw) if isinstance(wh_raw, (int, float)) else (_pick(labs, "west_haven_grade"))

        if west_haven is not None and west_haven >= 1:
            if west_haven >= 2:
                severity = "CRITICAL"
            else:
                severity = "WARNING" if severity == "NORMAL" else severity
            syndromes.append(f"HEPATIC_ENCEPHALOPATHY_WH_{int(west_haven)}")
            findings.append(
                f"Bệnh não gan phân độ lâm sàng West Haven độ {int(west_haven)} — khởi trị Lactulose/Rifaximin theo AASLD."
            )

        if nh3 is not None:
            if nh3 >= 80.0:
                severity = "WARNING" if severity == "NORMAL" else severity
                syndromes.append("HYPERAMMONEMIA_NOTE")
                findings.append(
                    f"Amoniac máu tăng ({nh3} µmol/L) — theo AASLD không dùng NH3 đơn độc để chấm độ nặng; đánh giá lâm sàng theo West Haven (0–4)."
                )
            elif nh3 < 50.0 and west_haven is not None and west_haven >= 1:
                findings.append(
                    f"NH3 không tăng ({nh3} µmol/L < 50) dù nghi ngờ rối loạn tri giác — theo AASLD cần tìm nguyên nhân khác ngoài bệnh não gan."
                )

        if ast is not None and alt is not None and ast > 2 * max(alt, 1.0) and ast > 120.0:
            findings.append("Tỷ lệ AST/ALT > 2: gợi ý viêm gan do rượu hoặc tổn thương cơ/thiếu máu gan.")

        return PanelInterpretation(
            panel_id=self.panel_id,
            panel_name_vi=self.panel_name_vi,
            detected_syndromes=syndromes,
            severity=severity,
            calculations=calcs,
            clinical_findings=findings or ["Men gan và Bilirubin hiện chưa ghi nhận rối loạn đặc hiệu."],
            source_id="src-clinical-kg",
        )


class CardiacSepsisInterpreter(IPanelInterpreter):
    """Panel 6: Tim mạch & Nhiễm khuẩn (Động học hs-cTnT, NT-proBNP, WBC ↔ PCT vs Corticoid)."""

    @property
    def panel_id(self) -> str:
        return "PANEL_CARDIAC_SEPSIS"

    @property
    def panel_name_vi(self) -> str:
        return "Panel Tim mạch & Dấu ấn Nhiễm khuẩn"

    def can_handle(self, labs: Dict[str, float]) -> bool:
        return any(k in labs for k in ("troponin", "49563-0", "nt_probnp", "33762-6", "pct", "33959-8", "crp", "1988-5"))

    def interpret(self, labs: Dict[str, float], patient_context: Optional[Dict[str, Any]] = None) -> PanelInterpretation:
        trop = _pick(labs, "troponin", "hs_ctnt", "49563-0")
        trop_prev = _pick(labs, "troponin_prev", "hs_ctnt_0h")
        bnp = _pick(labs, "nt_probnp", "33762-6")
        pct = _pick(labs, "pct", "33959-8")
        wbc = _pick(labs, "wbc", "6690-2")

        calcs: Dict[str, Any] = {}
        syndromes: List[str] = []
        findings: List[str] = []
        severity = "NORMAL"

        if trop is not None and trop >= 14.0:
            severity = "CRITICAL" if trop >= 52.0 else "WARNING"
            if trop_prev is not None and trop_prev > 0:
                delta_pct = round(abs(trop - trop_prev) / trop_prev * 100.0, 1)
                calcs["troponin_delta_pct"] = delta_pct
                if delta_pct >= 20.0:
                    syndromes.append("ACUTE_MYOCARDIAL_INJURY_DYNAMIC")
                    findings.append(f"Động học Troponin thay đổi {delta_pct}% (>= 20%) — phù hợp tổn thương cơ tim cấp (ACS).")
                else:
                    syndromes.append("CHRONIC_MYOCARDIAL_INJURY")
                    findings.append(f"Troponin tăng ổn định (delta {delta_pct}% < 20%) — cân nhắc tổn thương mạn/suy thận.")
            else:
                syndromes.append("ELEVATED_TROPONIN")
                findings.append(f"Troponin T tăng ({trop} ng/L) — cần làm lại mẫu thứ 2 sau 1–3h để đánh giá động học.")

        if bnp is not None and bnp >= 300.0:
            severity = "WARNING" if severity == "NORMAL" else severity
            syndromes.append("ACUTE_HEART_FAILURE_BIOMARKER")
            findings.append(f"NT-proBNP tăng ({bnp} pg/mL) — ủng hộ suy tim sung huyết / quá tải thất.")

        if pct is not None:
            if pct >= 2.0:
                severity = "CRITICAL"
                syndromes.append("BACTERIAL_SEPSIS_LIKELY")
                findings.append(f"Procalcitonin >= 2.0 ng/mL ({pct}): nguy cơ cao nhiễm khuẩn huyết vi khuẩn.")
            elif pct < 0.25 and wbc is not None and wbc >= 12.0:
                syndromes.append("LEUKOCYTOSIS_LOW_PCT")
                findings.append(f"WBC tăng ({wbc} G/L) nhưng PCT thấp ({pct} ng/mL): kiểm tra nhiễu Corticoid (demargination) trước khi leo thang kháng sinh.")

        return PanelInterpretation(
            panel_id=self.panel_id,
            panel_name_vi=self.panel_name_vi,
            detected_syndromes=syndromes,
            severity=severity,
            calculations=calcs,
            clinical_findings=findings or ["Dấu ấn tim mạch và nhiễm khuẩn hiện chưa vượt ngưỡng nguy hiểm."],
            source_id="SRC_ESC_ACS_2023" if "ACUTE_MYOCARDIAL_INJURY_DYNAMIC" in syndromes else "src-clinical-kg",
        )


class ImmunologyTumorInterpreter(IPanelInterpreter):
    """Panel 7: Miễn dịch & Dấu ấn Viêm hệ thống (SLE Flare, HLH Ferritin, Autoimmune)."""

    @property
    def panel_id(self) -> str:
        return "PANEL_IMMUNOLOGY_TUMOR"

    @property
    def panel_name_vi(self) -> str:
        return "Panel Miễn dịch & Viêm Hệ thống (SLE / HLH)"

    def can_handle(self, labs: Dict[str, float]) -> bool:
        return any(k in labs for k in ("ferritin", "c3", "c4", "anti_dsdna", "ana", "rf", "anti_ccp"))

    def interpret(self, labs: Dict[str, float], patient_context: Optional[Dict[str, Any]] = None) -> PanelInterpretation:
        ferritin = _pick(labs, "ferritin")
        c3 = _pick(labs, "c3")
        c4 = _pick(labs, "c4")
        dsdna = _pick(labs, "anti_dsdna")

        syndromes: List[str] = []
        findings: List[str] = []
        severity = "NORMAL"

        if ferritin is not None and ferritin >= 2000.0:
            severity = "CRITICAL"
            syndromes.append("POSSIBLE_HLH_MAS")
            findings.append(f"Ferritin tăng rất cao ({ferritin} ng/mL >= 2000) — tầm soát Hội chứng thực bào máu (HLH/MAS).")

        if ((c3 is not None and c3 < 0.8) or (c4 is not None and c4 < 0.15)) and (dsdna is not None and dsdna > 15.0):
            severity = "WARNING" if severity == "NORMAL" else severity
            syndromes.append("ACTIVE_SLE_FLARE")
            findings.append("Giảm bổ thể (C3/C4) kèm tăng anti-dsDNA: gợi ý đợt bùng phát Lupus (SLE Flare).")

        return PanelInterpretation(
            panel_id=self.panel_id,
            panel_name_vi=self.panel_name_vi,
            detected_syndromes=syndromes,
            severity=severity,
            clinical_findings=findings or ["Chỉ số miễn dịch chưa ghi nhận bùng phát hệ thống."],
            source_id="src-clinical-kg",
        )


class MicrobiologyWiscaInterpreter(IPanelInterpreter):
    """Panel 8: Vi sinh & Kháng sinh đồ (MDRO Alert, ESBL/CRE/MRSA)."""

    @property
    def panel_id(self) -> str:
        return "PANEL_MICROBIOLOGY_WISCA"

    @property
    def panel_name_vi(self) -> str:
        return "Panel Vi sinh & Đề kháng Kháng sinh (AST / MDRO)"

    def can_handle(self, labs: Dict[str, float]) -> bool:
        return any(k in labs for k in ("esbl_positive", "cre_positive", "mrsa_positive", "blood_culture_positive"))

    def interpret(self, labs: Dict[str, float], patient_context: Optional[Dict[str, Any]] = None) -> PanelInterpretation:
        syndromes: List[str] = []
        findings: List[str] = []
        severity = "NORMAL"

        if labs.get("cre_positive", 0) > 0:
            severity = "CRITICAL"
            syndromes.append("CRE_MDRO_DETECTED")
            findings.append("Phát hiện vi khuẩn kháng Carbapenem (CRE) — cách ly tiếp xúc và hội chẩn AMS QĐ 5631.")
        if labs.get("mrsa_positive", 0) > 0:
            severity = "WARNING" if severity == "NORMAL" else severity
            syndromes.append("MRSA_DETECTED")
            findings.append("Phát hiện tụ cầu kháng Methicillin (MRSA) — cân nhắc phủ Vancomycin/Linezolid theo MIC.")
        if labs.get("esbl_positive", 0) > 0:
            severity = "WARNING" if severity == "NORMAL" else severity
            syndromes.append("ESBL_DETECTED")
            findings.append("Phát hiện vi khuẩn sinh ESBL — tránh Cephalosporin thế hệ 3 đơn độc.")
        if labs.get("blood_culture_positive", 0) > 0:
            severity = "CRITICAL"
            syndromes.append("BACTEREMIA_CONFIRMED")
            findings.append("Cấy máu dương tính — không xuống thang PO sớm khi chưa sạch nguồn nhiễm.")

        return PanelInterpretation(
            panel_id=self.panel_id,
            panel_name_vi=self.panel_name_vi,
            detected_syndromes=syndromes,
            severity=severity,
            clinical_findings=findings or ["Chưa ghi nhận tác nhân đa kháng (MDRO) trên dữ liệu số."],
            source_id="S-BYT-5631-2020",
        )


class ImagingFunctionalInterpreter(IPanelInterpreter):
    """Panel 9: Chẩn đoán Hình ảnh & Thăm dò Chức năng (ECG QTc, LVEF, Hô hấp ký FEV1)."""

    @property
    def panel_id(self) -> str:
        return "PANEL_IMAGING_FUNCTIONAL"

    @property
    def panel_name_vi(self) -> str:
        return "Panel CĐHA & Thăm dò Chức năng (ECG QTc / Echo / Hô hấp ký)"

    def can_handle(self, labs: Dict[str, float]) -> bool:
        return any(k in labs for k in ("qtc_ms", "qtc", "lvef", "fev1_fvc", "nihss"))

    def interpret(self, labs: Dict[str, float], patient_context: Optional[Dict[str, Any]] = None) -> PanelInterpretation:
        qtc = _pick(labs, "qtc_ms", "qtc")
        lvef = _pick(labs, "lvef")
        fev1_fvc = _pick(labs, "fev1_fvc")
        nihss = _pick(labs, "nihss")

        syndromes: List[str] = []
        findings: List[str] = []
        severity = "NORMAL"

        if qtc is not None and qtc >= 500.0:
            severity = "CRITICAL"
            syndromes.append("PROLONGED_QTC_TORSADES_RISK")
            findings.append(f"QTc kéo dài nguy hiểm ({qtc} ms >= 500 ms) — chặn thuốc kéo dài QT (Fluoroquinolone/Macrolide/Ondansetron).")
        if lvef is not None and lvef < 40.0:
            severity = "WARNING" if severity == "NORMAL" else severity
            syndromes.append("HFrEF_REDUCED_EF")
            findings.append(f"Phân suất tống máu giảm (LVEF = {lvef}% < 40%) — thận trọng bù dịch tốc độ nhanh.")
        if fev1_fvc is not None and fev1_fvc < 0.70:
            syndromes.append("AIRFLOW_OBSTRUCTION")
            findings.append(f"Rối loạn thông khí tắc nghẽn (FEV1/FVC = {fev1_fvc} < 0.70).")
        if nihss is not None and nihss >= 6.0:
            severity = "CRITICAL"
            syndromes.append("MODERATE_SEVERE_STROKE_NIHSS")
            findings.append(f"Điểm NIHSS = {nihss} (>= 6) — đánh giá cửa sổ lấy huyết khối cơ học.")

        return PanelInterpretation(
            panel_id=self.panel_id,
            panel_name_vi=self.panel_name_vi,
            detected_syndromes=syndromes,
            severity=severity,
            clinical_findings=findings or ["Thông số CĐHA/thăm dò chức năng trong ngưỡng theo dõi."],
            source_id="src-clinical-kg",
        )


class PathologyCytologyInterpreter(IPanelInterpreter):
    """Panel 10: Giải phẫu bệnh & Tế bào học (`FIND_PATH_*` / Ki-67 / Ác tính)."""

    @property
    def panel_id(self) -> str:
        return "PANEL_PATHOLOGY_CYTOLOGY"

    @property
    def panel_name_vi(self) -> str:
        return "Panel Giải phẫu bệnh & Tế bào học"

    def can_handle(self, labs: Dict[str, float]) -> bool:
        return any(k in labs for k in ("ki67_pct", "malignancy_positive", "necrosis_positive"))

    def interpret(self, labs: Dict[str, float], patient_context: Optional[Dict[str, Any]] = None) -> PanelInterpretation:
        syndromes: List[str] = []
        findings: List[str] = []
        severity = "NORMAL"

        if labs.get("malignancy_positive", 0) > 0:
            severity = "CRITICAL"
            syndromes.append("HISTOPATHOLOGY_MALIGNANCY")
            findings.append("Giải phẫu bệnh xác nhận tế bào ác tính — kích hoạt hội chẩn Ung bướu đa chuyên khoa (MDT Tumor Board).")
        ki67 = _pick(labs, "ki67_pct")
        if ki67 is not None and ki67 >= 20.0:
            severity = "WARNING" if severity == "NORMAL" else severity
            findings.append(f"Chỉ số tăng sinh Ki-67 cao ({ki67}% >= 20%).")

        return PanelInterpretation(
            panel_id=self.panel_id,
            panel_name_vi=self.panel_name_vi,
            detected_syndromes=syndromes,
            severity=severity,
            clinical_findings=findings or ["Chưa ghi nhận bất thường giải phẫu bệnh."],
            source_id="src-clinical-kg",
        )


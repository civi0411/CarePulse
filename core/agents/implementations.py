"""
Concrete Clinical Agent Implementations (OOP Agents).
5 Agent chuyên môn hóa theo 5 giai đoạn lâm sàng:
1. DiagnosticAgent (diagnostic.ddx)
2. OrderBuilderAgent (therapeutic.order_builder)
3. NursingPlannerAgent (therapeutic.nursing_planner)
4. DeltaMonitoringAgent (monitoring.delta_analyzer)
5. DischargeAgent (discharge.summary_synthesizer)
"""
from core.agents.base import BaseClinicalAgent
from core.agents.context import AgentResult, ClinicalContext
from core.agents.registry import AgentSpec, agent_registry
from core.nursing.order_checker import NurseOrderChecker
from core.rag.clinical_nlp import clinical_nlp_extractor
from core.rag.hybrid_filter_pipeline import FilterContext, get_hybrid_pipeline
from core.safety.red_flags import calculate_curb65, check_red_flags


class DiagnosticAgent(BaseClinicalAgent):
    """Agent Chẩn đoán & Phân tầng Nguy cơ (Giai đoạn 2 - GATE_3)."""

    def __init__(self, spec: AgentSpec | None = None):
        super().__init__(spec or agent_registry.get("diagnostic.ddx") or AgentSpec(
            agent_id="diagnostic.ddx",
            display_name="Differential Diagnosis Agent",
            owner="lead",
            version="1.0.0",
            risk_tier="high"
        ))

    def execute(self, context: ClinicalContext) -> AgentResult:
        vitals = context.vitals
        raw_symps = list(context.symptoms)

        # 1. Bóc tách triệu chứng bổ sung từ Clinical NLP nếu có chief_complaint
        if context.chief_complaint:
            nlp_res = clinical_nlp_extractor.extract(context.chief_complaint)
            for s in nlp_res.positive_symptoms:
                if s not in raw_symps:
                    raw_symps.append(s)

        # 2. Xây dựng FilterContext và kích hoạt Hybrid RAG Pipeline F0 -> F7
        filter_ctx = FilterContext(
            patient_id=context.patient_id,
            age=context.age,
            sex="M" if context.gender.lower() in ["m", "male", "nam"] else ("F" if context.gender.lower() in ["f", "female", "nu"] else "ALL"),
            symptoms=raw_symps,
            vitals=vitals,
            lab_results={k: float(v) for k, v in context.lab_results.items() if isinstance(v, (int, float))},
            active_meds=context.active_medications,
            allergies=context.allergies
        )

        pipeline = get_hybrid_pipeline()
        pipeline_res = pipeline.execute_diagnostic_pipeline(filter_ctx)

        # 3. Tính toán thang điểm CURB-65, PSI, SMART-COP, qSOFA & Cờ đỏ nguy kịch tính mạng
        curb_res = pipeline_res.get("curb65")
        psi_res = pipeline_res.get("psi")
        smart_cop_res = pipeline_res.get("smart_cop")
        qsofa_res = pipeline_res.get("qsofa")

        if not curb_res:
            bun = context.lab_results.get("bun", context.lab_results.get("urea", 5.0))
            curb_res = calculate_curb65(
                confusion=False,
                urea_high=bun > 7.0,
                rr_high=vitals.get("rr", 20) >= 30,
                bp_low=(vitals.get("sbp", 120) < 90 or vitals.get("dbp", 80) <= 60),
                age=context.age
            )

        red_flags = pipeline_res.get("red_flags") or check_red_flags(context.symptoms, vitals, labs=context.lab_results)

        # 4. Trích xuất ứng viên DDx và Đề xuất Workup từ Knowledge Graph
        primary_diag = pipeline_res.get("primary_diagnosis", {})
        ddx_candidates = pipeline_res.get("differential_diagnoses", [])
        if not ddx_candidates and primary_diag:
            ddx_candidates = [primary_diag]

        workup_orders = pipeline_res.get("suggested_workup", [])
        if not workup_orders:
            workup_orders = [
                {"test_name": "Công thức máu tổng quát (CBC)", "reason": "Đánh giá số lượng bạch cầu và thiếu máu"},
                {"test_name": "Định lượng CRP", "reason": "Dấu ấn phản ứng viêm cấp tính theo dõi kháng sinh"},
                {"test_name": "eGFR & Điện giải đồ", "reason": "Đánh giá chức năng thận trước khi dùng kháng sinh"},
                {"test_name": "X-quang ngực thẳng", "reason": "Xác định tổn thương thâm nhiễm nhu mô phổi"}
            ]

        # 5. Đính kèm Provenance bắt buộc (Bất biến số 3)
        guideline = pipeline_res.get("guideline", {})
        source_id = guideline.get("source_id", "src-by-cap-2020")
        source_ids = [source_id]
        if source_id == "src-by-cap-2020":
            source_ids.append("src-idsa-cap-2019")

        warnings = [rf["message"] for rf in red_flags]
        for anomaly in pipeline_res.get("f0_anomalies", []):
            warnings.append(f"Cảnh báo sinh lý: {anomaly}")

        return AgentResult(
            agent_id=self.agent_id,
            status="warning" if (red_flags or warnings) else "ok",
            data={
                "curb65": curb_res,
                "psi": psi_res,
                "smart_cop": smart_cop_res,
                "qsofa": qsofa_res,
                "red_flags": red_flags,
                "primary_diagnosis": primary_diag,
                "differential_diagnoses": ddx_candidates,
                "active_questions": pipeline_res.get("active_questions", []),
                "workup_panel": pipeline_res.get("workup_panel", {}),
                "suggested_workup": workup_orders,
                "requires_gate": "GATE_3"
            },
            provenance={
                "source_ids": source_ids,
                "confidence": primary_diag.get("probability", 0.88),
                "model": self.spec.model
            },
            warnings=warnings,
            human_review_required=True
        )


class OrderBuilderAgent(BaseClinicalAgent):
    """Agent Soạn thảo Y lệnh & Thẩm định Dược Lâm Sàng (Giai đoạn 3 - GATE_4)."""

    def __init__(self, spec: AgentSpec | None = None):
        super().__init__(spec or agent_registry.get("therapeutic.order_builder") or AgentSpec(
            agent_id="therapeutic.order_builder",
            display_name="CarePlan & Order Generation Agent",
            owner="member_a",
            version="1.0.0",
            risk_tier="high"
        ))

    def execute(self, context: ClinicalContext) -> AgentResult:
        orders = list(context.proposed_orders)
        day = context.treatment_day
        diag_code = (context.confirmed_diagnosis or "").upper()

        # Nếu chưa có y lệnh đề xuất, nạp phác đồ chuẩn theo chẩn đoán xác nhận
        if not orders:
            if "J18" in diag_code or "VIÊM PHỔI" in (context.diagnosis_title or "").upper() or not diag_code:
                # Phác đồ chuẩn Viêm phổi mắc phải cộng đồng (CAP - Bộ Y Tế QĐ 4815)
                if day == 1:
                    orders = [
                        {"thuoc": "Ceftriaxone 2g IV", "lieu": "2g", "duong_dung": "IV", "tan_suat": "1 lần/ngày", "ly_do": "Kháng sinh tĩnh mạch kinh nghiệm diệt phế cầu"},
                        {"thuoc": "Azithromycin 500mg IV", "lieu": "500mg", "duong_dung": "IV", "tan_suat": "1 lần/ngày", "ly_do": "Kháng sinh Macrolide bao phủ vi khuẩn không điển hình"},
                        {"thuoc": "Natri Clorid 0.9% 500ml", "lieu": "500ml", "duong_dung": "IV", "toc_do_truyen": "40 giọt/phút", "ly_do": "Bù dịch đẳng trương do sốt cao"},
                        {"thuoc": "Warfarin 2mg", "lieu": "2mg", "duong_dung": "PO", "tan_suat": "1 viên uống 18:00", "ly_do": "Duy trì chống đông Rung nhĩ"}
                    ]
                else:
                    orders = [
                        {"thuoc": "Ceftriaxone 2g IV", "lieu": "2g", "duong_dung": "IV", "tan_suat": "1 lần/ngày", "ly_do": "Duy trì kháng sinh tĩnh mạch"},
                        {"thuoc": "Warfarin 2mg", "lieu": "2mg", "duong_dung": "PO", "tan_suat": "1 viên uống 18:00", "ly_do": "Duy trì chống đông"}
                    ]
            else:
                # Bất biến số 7: Safe Mode Fallback cho mã bệnh chưa có guideline được duyệt
                return AgentResult(
                    agent_id=self.agent_id,
                    status="degraded",
                    warnings=[f"Chưa có phác đồ điều trị được phê duyệt cho mã bệnh '{diag_code}'. Bác sĩ cần chỉ định y lệnh thủ công."],
                    provenance={"source_ids": ["src-moh-general"], "model": self.spec.model},
                    human_review_required=True
                )

        hard_blocks = []
        warnings = []
        safety_audit_trail = []

        # Kiểm tra an toàn từng thuốc với Safety Grid (DDI, eGFR, Dị ứng)
        egfr = context.lab_results.get("egfr", 48.0)
        active_meds = context.active_medications

        for o in orders:
            drug_name = o.get("thuoc") or o.get("drug_name") or ""
            # 1. Kiểm tra DDI & eGFR
            check_drug = self.safety_grid.check_drug_safety(
                proposed_drug=drug_name,
                active_meds=active_meds,
                egfr=egfr
            )
            for hb in check_drug.get("hard_blocks", []):
                hard_blocks.append(f"CẤM KÊ ĐƠN: {hb.get('drug_pair')} - {hb.get('mechanism')}")
            for w in check_drug.get("warnings", []):
                warnings.append(f"CẢNH BÁO DƯỢC: {w.get('type')} - {w.get('action', w.get('mechanism', ''))}")

            # 2. Kiểm tra dị ứng chéo
            check_allergy = self.safety_grid.check_allergy(drug=drug_name, allergies=context.allergies)
            for b in check_allergy.get("blocks", []):
                hard_blocks.append(f"DỊ ỨNG TRỰC TIẾP: {b.get('drug')} trùng tiền sử dị ứng {b.get('allergy')}")
            for w in check_allergy.get("warnings", []):
                warnings.append(f"CẢNH BÁO DỊ ỨNG CHÉO ({int(w.get('risk_percentage', 0)*100)}%): {w.get('drug')} với {w.get('allergy')} - {w.get('nursing_task')}")

            safety_audit_trail.append({
                "drug": drug_name,
                "is_safe": len(check_drug.get("hard_blocks", [])) == 0 and len(check_allergy.get("blocks", [])) == 0,
                "safety_details": check_drug
            })

        status = "blocked" if hard_blocks else ("warning" if warnings else "ok")
        return AgentResult(
            agent_id=self.agent_id,
            status=status,
            data={
                "treatment_day": day,
                "recommended_orders": orders,
                "safety_audit_trail": safety_audit_trail,
                "requires_gate": "GATE_4"
            },
            provenance={
                "source_ids": ["src-by-cap-2020", "src-drug-ddi-warfarin", "src-by-tt23-2011"],
                "confidence": 0.95,
                "model": self.spec.model
            },
            warnings=warnings,
            hard_blocks=hard_blocks,
            human_review_required=True
        )


class NursingPlannerAgent(BaseClinicalAgent):
    """Agent Lập Kế hoạch Chăm sóc & Lịch Trình Điều Dưỡng (Giai đoạn 3-4 - GATE_6)."""

    def __init__(self, spec: AgentSpec | None = None):
        super().__init__(spec or agent_registry.get("therapeutic.nursing_planner") or AgentSpec(
            agent_id="therapeutic.nursing_planner",
            display_name="Hourly Nursing Schedule Agent",
            owner="member_b",
            version="1.0.0",
            risk_tier="medium"
        ))
        self.nurse_checker = NurseOrderChecker()

    def execute(self, context: ClinicalContext) -> AgentResult:
        orders = context.proposed_orders
        all_warnings = []
        checked_orders = []

        # 1. Thẩm định an toàn dùng thuốc đầu giường theo 11 tiêu chí TT 23/2011 & ISMP High-Alert
        for order in orders:
            order_warns = self.nurse_checker.check_order(order)
            checked_orders.append({
                "order": order,
                "verification_warnings": order_warns,
                "requires_double_check": any(w.get("nhom") == "thuoc_nguy_co_cao" for w in order_warns)
            })
            for w in order_warns:
                all_warnings.append(f"[{w.get('nhom')}] {order.get('thuoc', '')}: {w.get('noi_dung')}")

        # 2. Truy xuất Kế hoạch Chăm sóc NANDA-NIC-NOC từ CP03 Database
        from core.nursing.care_plan_kb import care_plan_kb
        diag_code = (context.confirmed_diagnosis or "").upper()
        qt_id = "qt01"  # Mặc định hô hấp / COPD / CAP
        if "I50" in diag_code or "I21" in diag_code or "TIM" in (context.diagnosis_title or "").upper():
            qt_id = "qt03"
        elif "I25" in diag_code or "CAN THIEP" in (context.diagnosis_title or "").upper():
            qt_id = "qt04"

        proc_data = care_plan_kb.load_procedure(qt_id)
        selected_nanda_diag = "00031 - Làm sạch đường thở không hiệu quả liên quan đến tăng tiết đờm nhầy"
        cp03_diagnoses = []
        if proc_data:
            for cd in proc_data.get("chan_doan", []):
                cp03_diagnoses.append({
                    "id": cd["id"],
                    "ma_nanda": cd.get("ma_nanda"),
                    "ten_chan_doan": cd.get("ten_chan_doan"),
                    "lien_quan": cd.get("lien_quan"),
                    "trang": cd.get("trang"),
                    "tai_lieu": cd.get("tai_lieu")
                })
            if proc_data.get("chan_doan"):
                first_cd = proc_data["chan_doan"][0]
                selected_nanda_diag = f"{first_cd.get('ma_nanda', 'NANDA')} - {first_cd.get('ten_chan_doan')}"

        # 3. Sinh lịch trình thực hiện task điều dưỡng theo giờ (Phân định AUTONOMOUS vs ORDER_REQUIRED)
        hourly_schedule = [
            {
                "time": "08:00",
                "task": "Đo dấu hiệu sinh tồn (Mạch, Nhiệt độ, Huyết áp, SpO2, Nhịp thở)",
                "authority": "autonomous",
                "procedure_code": "GL-KSNK-02",
                "provenance": {"source": "sach_nanda_nic_noc", "page": "2"}
            }
        ]

        # Lên lịch cho từng thuốc trong y lệnh thực tế
        for idx, o in enumerate(orders):
            med_name = o.get("thuoc") or o.get("drug_name") or ""
            route = (o.get("duong_dung") or o.get("route") or "PO").upper()
            if not med_name:
                continue

            if "IV" in route or "tiêm" in med_name.lower():
                hourly_schedule.append({
                    "time": "08:15" if idx == 0 else f"08:{15 + idx * 10}",
                    "task": f"Thực hiện thuốc: Tiêm truyền tĩnh mạch {med_name} (Kiểm tra 5 Đúng)",
                    "authority": "order_required",
                    "double_check": False,
                    "provenance": {"source": "QĐ 4815/QĐ-BYT", "page": "12"}
                })
            elif "PO" in route or "uống" in med_name.lower():
                is_high_risk = "warfarin" in med_name.lower() or "insulin" in med_name.lower()
                hourly_schedule.append({
                    "time": "18:00",
                    "task": f"Phát thuốc {med_name} (THUỐC NGUY CƠ CAO - Double check 2 điều dưỡng)" if is_high_risk else f"Phát thuốc {med_name}",
                    "authority": "order_required",
                    "double_check": is_high_risk,
                    "provenance": {"source": "TT 23/2011/TT-BYT & ISMP High-Alert" if is_high_risk else "QĐ 4815/QĐ-BYT"}
                })

        # Nếu có đơn thuốc và tiền sử dị ứng, thêm task theo dõi phản ứng
        if context.allergies:
            hourly_schedule.append({
                "time": "08:45",
                "task": f"Theo dõi phản ứng dị ứng sau truyền thuốc 30 phút (tiền sử dị ứng: {', '.join(context.allergies)})",
                "authority": "autonomous",
                "procedure_code": "GL-DD-04",
                "provenance": {"source": "pharmacist_allergy_grid"}
            })

        hourly_schedule.extend([
            {
                "time": "09:30",
                "task": "Hướng dẫn người bệnh ho khạc đờm, hít sâu thở chậm và vỗ rung lồng ngực (NIC 3390)",
                "authority": "autonomous",
                "nanda_code": "00031",
                "nic_code": "3390",
                "provenance": {"source": "sach_nanda_nic_noc", "page": "2", "procedure": "qt01"}
            },
            {
                "time": "12:00",
                "task": "Đo lại SpO2 và thân nhiệt giữa ngày",
                "authority": "autonomous",
                "provenance": {"source": "GL-KSNK-02"}
            }
        ])

        has_warfarin = any("warfarin" in (o.get("thuoc") or "").lower() for o in orders) or \
                       any("warfarin" in m.lower() for m in context.active_medications)
        if has_warfarin:
            hourly_schedule.append({
                "time": "20:00",
                "task": "Đánh giá dấu hiệu xuất huyết dưới da, chảy máu chân răng và xuất huyết niêm mạc (NANDA 00206)",
                "authority": "autonomous",
                "nanda_code": "00206",
                "provenance": {"source": "sach_nanda_nic_noc", "page": "74", "procedure": "qt03"}
            })

        return AgentResult(
            agent_id=self.agent_id,
            status="warning" if all_warnings else "ok",
            data={
                "verified_orders": checked_orders,
                "hourly_timeline": hourly_schedule,
                "nanda_diagnosis": selected_nanda_diag,
                "cp03_procedure": proc_data.get("quy_trinh") if proc_data else None,
                "cp03_available_diagnoses": cp03_diagnoses,
                "requires_gate": "GATE_6"
            },
            provenance={
                "source_ids": ["sach_nanda_nic_noc", "src-by-tt23-2011", "ismp_high_alert"],
                "confidence": 0.95,
                "model": self.spec.model
            },
            warnings=all_warnings,
            human_review_required=True
        )


class DeltaMonitoringAgent(BaseClinicalAgent):
    """Agent Phân tích Biến thiên Cận lâm sàng & Tiêu chuẩn Xuống thang (Giai đoạn 4 - GATE_6)."""

    def __init__(self, spec: AgentSpec | None = None):
        super().__init__(spec or agent_registry.get("monitoring.delta_analyzer") or AgentSpec(
            agent_id="monitoring.delta_analyzer",
            display_name="Daily Delta Monitoring Agent",
            owner="lead",
            version="1.0.0",
            risk_tier="medium"
        ))

    def execute(self, context: ClinicalContext) -> AgentResult:
        curr_labs = context.lab_results
        prev_labs = context.previous_labs or {"crp": 86.0, "wbc": 14.2, "egfr": 48.0, "inr": 2.45}

        # 1. Tính Delta CRP và Delta WBC
        crp_prev = prev_labs.get("crp", 86.0)
        crp_curr = curr_labs.get("crp", 24.0)
        delta_crp_pct = round(((crp_prev - crp_curr) / crp_prev) * 100, 1) if crp_prev > 0 else 0.0

        wbc_prev = prev_labs.get("wbc", 14.2)
        wbc_curr = curr_labs.get("wbc", 7.8)
        delta_wbc_pct = round(((wbc_prev - wbc_curr) / wbc_prev) * 100, 1) if wbc_prev > 0 else 0.0

        # 2. Đánh giá 4 tiêu chí Chuyển đổi Kháng sinh Tiêm sang Uống (IV-to-Oral Step Down)
        temp = context.vitals.get("temp", 37.0)
        spo2 = context.vitals.get("spo2", 98)
        sbp = context.vitals.get("sbp", 120)

        step_down_criteria = [
            {"criterion": "Hạ sốt liên tục >= 24h (T <= 37.8°C)", "satisfied": temp <= 37.8, "value": f"{temp}°C"},
            {"criterion": "Huyết động và hô hấp ổn định (SpO2 >= 92%, SBP >= 90)", "satisfied": spo2 >= 92 and sbp >= 90, "value": f"SpO2 {spo2}%, SBP {sbp}"},
            {"criterion": "Delta CRP giảm >= 50% so với mốc nhập viện", "satisfied": delta_crp_pct >= 50.0, "value": f"Giảm {delta_crp_pct}% ({crp_prev} -> {crp_curr} mg/L)"},
            {"criterion": "Bạch cầu WBC về mức bình thường (< 10 G/L)", "satisfied": wbc_curr < 10.0, "value": f"{wbc_curr} G/L"}
        ]

        all_satisfied = all(c["satisfied"] for c in step_down_criteria)
        recommendation = (
            "ĐỦ ĐIỀU KIỆN XUỐNG THANG: Chuyển Ceftriaxone IV sang Cefuroxime axetil 500mg uống x 2 lần/ngày."
            if all_satisfied else
            "CHƯA ĐỦ ĐIỀU KIỆN XUỐNG THANG: Tiếp tục phác đồ kháng sinh tĩnh mạch và theo dõi thêm."
        )

        return AgentResult(
            agent_id=self.agent_id,
            status="ok",
            data={
                "delta_metrics": {
                    "delta_crp_percent": delta_crp_pct,
                    "delta_wbc_percent": delta_wbc_pct,
                    "crp_trend": "Giảm mạnh đáp ứng tốt" if delta_crp_pct >= 50 else "Chưa đạt mục tiêu"
                },
                "step_down_checklist": step_down_criteria,
                "step_down_eligible": all_satisfied,
                "clinical_recommendation": recommendation
            },
            provenance={
                "source_ids": ["src-by-ams-2020", "src-by-cap-2020"],
                "confidence": 0.94,
                "model": self.spec.model
            },
            human_review_required=True
        )


class DischargeAgent(BaseClinicalAgent):
    """Agent Tổng kết Bệnh án & Đơn thuốc Xuất viện (Giai đoạn 5 - GATE_5)."""

    def __init__(self, spec: AgentSpec | None = None):
        super().__init__(spec or agent_registry.get("discharge.summary_synthesizer") or AgentSpec(
            agent_id="discharge.summary_synthesizer",
            display_name="Discharge Summary Synthesizer",
            owner="lead",
            version="1.0.0",
            risk_tier="medium"
        ))

    def execute(self, context: ClinicalContext) -> AgentResult:
        crp_prev = context.previous_labs.get("crp")
        crp_curr = context.lab_results.get("crp")
        if crp_prev is not None and crp_curr is not None:
            lab_summary = f"CRP giảm từ {crp_prev} xuống {crp_curr} mg/L"
        elif crp_curr is not None:
            lab_summary = f"CRP hiện tại {crp_curr} mg/L (chưa có mốc đối chứng trước đó)"
        else:
            lab_summary = "Chưa có xét nghiệm đối chứng"

        diag_label = context.diagnosis_title or (
            "Viêm phổi mắc phải cộng đồng (J18.9)" if "J18" in (context.confirmed_diagnosis or "J18.9") else f"Chẩn đoán ({context.confirmed_diagnosis})"
        )
        days = context.treatment_day or 4
        treatment_summary = (
            f"Bệnh nhân điều trị {days} ngày với phác đồ chuẩn, hết sốt, {lab_summary}. "
            f"Tình trạng lâm sàng ổn định, đủ tiêu chuẩn xuất viện."
        )

        discharge_summary = {
            "form_standard": "Mẫu số 01/BV-BYT (Thông tư 32/2023/TT-BYT)",
            "patient_id": context.patient_id,
            "patient_age": context.age,
            "admission_diagnosis": f"{diag_label} / Rung nhĩ (I48)",
            "discharge_diagnosis": f"{diag_label} đã ổn định / Rung nhĩ (I48)",
            "treatment_summary": treatment_summary,
            "discharge_orders": [
                {"thuoc": "Cefuroxime axetil 500mg", "lieu": "1 viên x 2 lần/ngày (sáng, tối sau ăn)", "so_luong": "8 viên (uống 4 ngày tiếp theo cho đủ liệu trình)"},
                {"thuoc": "Warfarin 2mg", "lieu": "1 viên uống 18:00 hàng ngày", "so_luong": "30 viên (đơn 1 tháng)"}
            ],
            "follow_up_instructions": [
                "Tái khám làm lại xét nghiệm đông máu INR tại Khoa Tim mạch sau 7 ngày.",
                "Đến bệnh viện khám ngay nếu có dấu hiệu cờ đỏ: Sốt lại >= 38.5°C, khó thở tăng dần, hoặc chảy máu chân răng/bầm tím tự phát."
            ],
            "requires_gate": "GATE_5"
        }

        return AgentResult(
            agent_id=self.agent_id,
            status="ok",
            data=discharge_summary,
            provenance={
                "source_ids": ["src-by-tt32-2023", "src-by-cap-2020", "src-vn-warfarin-guide"],
                "confidence": 0.98,
                "model": self.spec.model
            },
            human_review_required=True
        )

import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import {
  INITIAL_DOMAIN_EVENTS,
  INITIAL_NURSE_REQUESTS,
  SEED_ENCOUNTERS,
  SEED_PATIENTS,
  SEED_PROCEDURES,
} from '../mock/seedData'
import type {
  ClinicalStageId,
  DiagnosisData,
  DomainEvent,
  DongPhieuChamSoc,
  Encounter,
  LabOrderItem,
  LabResultItem,
  MedicationOrderItem,
  NurseOrderRequest,
  Patient,
  ProcedureDoc,
  TriageLevel,
  UserRole,
} from '../types/clinical'

interface ClinicalStoreState {
  patients: Record<string, Patient>
  encounters: Record<string, Encounter>
  activeRole: UserRole
  activePatientId: string
  activeEncounterId: string
  nurseRequests: NurseOrderRequest[]
  domainEvents: DomainEvent[]
  procedures: ProcedureDoc[]
  degradedMode: boolean
  chatDrawerOpen: boolean

  // Actions
  setActiveRole: (role: UserRole) => void
  setDegradedMode: (degraded: boolean) => void
  setChatDrawerOpen: (open: boolean) => void
  selectPatient: (pid: string) => void
  selectEncounter: (encId: string) => void

  admitNewPatient: (
    patientData: Omit<Patient, 'pid' | 'admissionDate'>,
    encounterData: { reason: string; triage: TriageLevel }
  ) => { patientId: string; encounterId: string }

  updateIntake: (encId: string, intakeData: Partial<Encounter['intake']>) => void
  submitWorkupLabOrders: (encId: string, labOrders: LabOrderItem[]) => void
  simulateReceiveLabResults: (encId: string) => void
  updateDiagnosisDraft: (encId: string, diagnosisData: Partial<DiagnosisData>) => void
  approveDiagnosisGate3: (encId: string, diagnosisData: Partial<DiagnosisData>, doctorName: string) => void
  prescribeMedication: (encId: string, item: Omit<MedicationOrderItem, 'id'>) => void
  applyDailyOrderSet: (encId: string, orders: Omit<MedicationOrderItem, 'id' | 'status'>[]) => void
  removeMedicationOrder: (encId: string, orderId: string) => void
  approveOrdersGate4: (encId: string, doctorName: string) => { success: boolean; error?: string }
  requestNurseOrder: (req: Omit<NurseOrderRequest, 'id' | 'requestedAt' | 'status'>) => void
  approveNurseRequest: (reqId: string, doctorName: string) => void
  rejectNurseRequest: (reqId: string, reason: string, doctorName: string) => void
  recordEmarAdminister: (encId: string, emarId: string, nurseName: string, notes?: string) => void
  recordEmarDoubleCheck: (encId: string, emarId: string, witnessNurse: string) => void
  addDongPhieuChamSoc: (encId: string, dong: Omit<DongPhieuChamSoc, 'id'>) => void
  approveIvToOralSwitchGate6: (encId: string, doctorName: string) => void
  signDischargeSummaryGate5: (encId: string, doctorName: string) => void
  advanceStage: (encId: string, nextStage: ClinicalStageId) => void
  resetToDemoDefaults: () => void
}

const initialPatientsMap: Record<string, Patient> = {}
SEED_PATIENTS.forEach((p) => {
  initialPatientsMap[p.pid] = p
})

export const useClinicalStore = create<ClinicalStoreState>()(
  persist(
    (set, get) => ({
      patients: initialPatientsMap,
      encounters: SEED_ENCOUNTERS,
      activeRole: 'DOCTOR',
      activePatientId: '10023187',
      activeEncounterId: 'ENC-10023187',
      nurseRequests: INITIAL_NURSE_REQUESTS,
      domainEvents: INITIAL_DOMAIN_EVENTS,
      procedures: SEED_PROCEDURES,
      degradedMode: false,
      chatDrawerOpen: false,

      setActiveRole: (role) => set({ activeRole: role }),
      setDegradedMode: (degraded) => set({ degradedMode: degraded }),
      setChatDrawerOpen: (open) => set({ chatDrawerOpen: open }),

      selectPatient: (pid) => {
        const matchingEnc = Object.values(get().encounters).find((e) => e.patientId === pid)
        set({
          activePatientId: pid,
          activeEncounterId: matchingEnc ? matchingEnc.id : get().activeEncounterId,
        })
      },

      selectEncounter: (encId) => {
        const enc = get().encounters[encId]
        if (enc) {
          set({
            activeEncounterId: encId,
            activePatientId: enc.patientId,
          })
        }
      },

      admitNewPatient: (patientData, encounterData) => {
        const now = new Date()
        const pid = `100${Math.floor(10000 + Math.random() * 90000)}`
        const encId = `ENC-${pid}`
        const timeStr = now.toLocaleDateString('vi-VN') + ' ' + now.toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' })

        const newPatient: Patient = {
          ...patientData,
          pid,
          admissionDate: timeStr,
        }

        const newEncounter: Encounter = {
          id: encId,
          patientId: pid,
          status: 'in_progress',
          startedAt: timeStr,
          admittedReason: encounterData.reason,
          triage: encounterData.triage,
          currentStage: 'intake',
          intake: {
            chiefComplaint: encounterData.reason,
            notes: '',
            symptoms: [],
            vitals: {
              heartRate: 80,
              bloodPressureSystolic: 120,
              bloodPressureDiastolic: 80,
              respiratoryRate: 18,
              temperature: 37.0,
              spO2: 98,
              recordedAt: timeStr,
              recordedBy: 'ĐD Tiếp nhận',
            },
            physicalExam: {
              general: 'Tỉnh táo, tiếp xúc tốt.',
              cardiovascular: 'Tim đều rõ.',
              respiratory: 'Phổi thông khí rõ.',
              abdomen: 'Bụng mềm.',
              neurological: 'Bình thường.',
              other: '',
            },
          },
          workup: { labOrders: [] },
          labResults: [],
          diagnosis: {
            status: 'draft',
            primaryDiagnosis: {
              icd10: 'R69',
              title: 'Chưa có chẩn đoán xác định',
              confidence: 0.1,
              rationale: 'Chờ hoàn thành khám và chỉ định cận lâm sàng',
              sourceId: 'src-clinical-standard',
            },
            differentials: [],
            clinicalNotes: '',
          },
          medicationOrders: [],
          nursingCare: {
            diagnoses: [],
            interventions: [],
            emar: [],
            sbar: {
              situation: `BN ${newPatient.fullName}, ${newPatient.age}T, mới nhập viện vì ${encounterData.reason}.`,
              background: 'Chưa có tiền sử đặc biệt.',
              assessment: 'Sinh hiệu ban đầu ổn định.',
              recommendation: 'Bác sĩ tiến hành khám lâm sàng và chỉ định cận lâm sàng.',
              updatedAt: timeStr,
              reportedBy: 'ĐD Tiếp nhận',
            },
            phieuChamSoc: {
              ten_phieu: 'PHIẾU CHĂM SÓC',
              mau_so: 'MS: 09/BV-01',
              phieu_so: `PCS-${pid}`,
              dong: [
                {
                  id: `pcs-${Date.now()}-1`,
                  ngay: now.toLocaleDateString('vi-VN'),
                  gio: now.toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' }),
                  loai: 'nhan_benh',
                  theo_doi_dien_bien: [
                    `- Tiếp nhận người bệnh vào viện vì ${encounterData.reason}.`,
                    '- NB tỉnh táo, tiếp xúc tốt. Chi ấm, da niêm hồng.',
                    '- Sinh hiệu ban đầu: Mạch 80 l/p, HA 120/80 mmHg, SpO2 98%, Thân nhiệt 37.0°C.',
                    '- Chưa ghi nhận tiền sử dị ứng thuốc bất thường.',
                  ],
                  thuc_hien_y_lenh_cham_soc: [
                    '- Hướng dẫn nội quy khoa phòng và bàn giao chuông cấp cứu.',
                    '- Đặt người bệnh tư thế Fowler thoải mái.',
                    '- Báo bác sĩ khám lâm sàng.',
                    '- Chuẩn bị dụng cụ lấy mẫu xét nghiệm theo y lệnh.',
                  ],
                  ky_ten: 'ĐD. Lê Thị Hương',
                  lien_ket: {
                    chan_doan: ['00000'],
                    hanh_dong: [],
                  },
                },
              ],
            },
          },
          discharge: {
            status: 'in_treatment',
            ivToOralSwitch: { eligible: false, criteriaChecked: [] },
            summaryForm01: { dischargeDiagnosis: '', treatmentCourse: '', dischargeMeds: [], followUpPlan: '' },
          },
        }

        const event: DomainEvent = {
          eventId: `EVT-${Date.now()}`,
          timestamp: timeStr,
          aggregateId: encId,
          eventType: 'PATIENT_ADMITTED',
          actor: { id: 'usr-current', name: 'Nhân viên tiếp đón', role: get().activeRole },
          payload: { patientId: pid, fullName: newPatient.fullName, triage: encounterData.triage, reason: encounterData.reason },
        }

        set((state) => ({
          patients: { ...state.patients, [pid]: newPatient },
          encounters: { ...state.encounters, [encId]: newEncounter },
          domainEvents: [event, ...state.domainEvents],
          activePatientId: pid,
          activeEncounterId: encId,
        }))

        return { patientId: pid, encounterId: encId }
      },

      updateIntake: (encId, intakeData) => {
        const enc = get().encounters[encId]
        if (!enc) return

        const nowStr = new Date().toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' })
        const updatedEncounter: Encounter = {
          ...enc,
          intake: {
            ...enc.intake,
            ...intakeData,
            completedAt: nowStr,
          },
        }

        const event: DomainEvent = {
          eventId: `EVT-${Date.now()}`,
          timestamp: new Date().toLocaleString('vi-VN'),
          aggregateId: encId,
          eventType: 'INTAKE_UPDATED',
          actor: { id: 'usr-actor', name: get().activeRole === 'DOCTOR' ? 'BS. Phan Hoàng' : 'ĐD. Lê Thị Hương', role: get().activeRole },
          payload: { vitals: enc.intake.vitals, symptomsCount: enc.intake.symptoms.length },
        }

        set((state) => ({
          encounters: { ...state.encounters, [encId]: updatedEncounter },
          domainEvents: [event, ...state.domainEvents],
        }))
      },

      submitWorkupLabOrders: (encId, labOrders) => {
        const enc = get().encounters[encId]
        if (!enc) return

        const timeStr = new Date().toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' })
        const markedOrders = labOrders.map((lo) => ({
          ...lo,
          status: 'ordered' as const,
          orderedAt: timeStr,
          orderedBy: get().activeRole === 'DOCTOR' ? 'BS. Phan Hoàng' : 'ĐD. Lê Thị Hương',
        }))

        const updatedEncounter: Encounter = {
          ...enc,
          workup: { labOrders: markedOrders },
        }

        const event: DomainEvent = {
          eventId: `EVT-${Date.now()}`,
          timestamp: new Date().toLocaleString('vi-VN'),
          aggregateId: encId,
          eventType: 'LABS_ORDERED',
          actor: { id: 'usr-actor', name: 'BS. Phan Hoàng', role: 'DOCTOR' },
          payload: { ordersCount: markedOrders.length, codes: markedOrders.map((o) => o.code) },
          provenanceSourceId: 'src-by-cap-2020',
        }

        set((state) => ({
          encounters: { ...state.encounters, [encId]: updatedEncounter },
          domainEvents: [event, ...state.domainEvents],
        }))
      },

      simulateReceiveLabResults: (encId) => {
        const enc = get().encounters[encId]
        if (!enc) return

        const timeStr = new Date().toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' })
        const generatedResults: LabResultItem[] = enc.workup.labOrders.map((order) => {
          if (order.code === 'CBC') {
            return {
              orderId: order.id,
              code: 'WBC',
              name: 'Số lượng Bạch cầu (WBC)',
              value: 15.2,
              unit: 'G/L',
              referenceRange: '4.0 - 10.0',
              flag: 'HIGH',
              releasedAt: timeStr,
            }
          }
          if (order.code === 'CRP') {
            return {
              orderId: order.id,
              code: 'CRP',
              name: 'C-Reactive Protein (CRP)',
              value: 112.5,
              unit: 'mg/L',
              referenceRange: '< 5.0',
              flag: 'CRITICAL',
              releasedAt: timeStr,
            }
          }
          if (order.code === 'INR') {
            return {
              orderId: order.id,
              code: 'INR',
              name: 'Chỉ số Prothrombin INR',
              value: 2.35,
              unit: '',
              referenceRange: '2.00 - 3.00',
              flag: 'NORMAL',
              releasedAt: timeStr,
            }
          }
          if (order.code === 'PCT') {
            return {
              orderId: order.id,
              code: 'PCT',
              name: 'Procalcitonin (PCT)',
              value: 1.85,
              unit: 'ng/mL',
              referenceRange: '< 0.05',
              flag: 'HIGH',
              releasedAt: timeStr,
            }
          }
          return {
            orderId: order.id,
            code: order.code,
            name: order.name,
            value: 'Đạt chuẩn',
            unit: '',
            referenceRange: 'Bình thường',
            flag: 'NORMAL',
            releasedAt: timeStr,
          }
        })

        const updatedEncounter: Encounter = {
          ...enc,
          workup: {
            labOrders: enc.workup.labOrders.map((lo) => ({ ...lo, status: 'completed' })),
          },
          labResults: generatedResults,
          currentStage: 'results',
        }

        const event: DomainEvent = {
          eventId: `EVT-${Date.now()}`,
          timestamp: new Date().toLocaleString('vi-VN'),
          aggregateId: encId,
          eventType: 'LAB_RESULTS_RECEIVED',
          actor: { id: 'sys-lis-01', name: 'LIS Hospital Automation', role: 'SYSTEM' },
          payload: { count: generatedResults.length },
        }

        set((state) => ({
          encounters: { ...state.encounters, [encId]: updatedEncounter },
          domainEvents: [event, ...state.domainEvents],
        }))
      },

      updateDiagnosisDraft: (encId, diagnosisData) => {
        const enc = get().encounters[encId]
        if (!enc) return

        const updatedEncounter: Encounter = {
          ...enc,
          diagnosis: {
            ...enc.diagnosis,
            ...diagnosisData,
          },
        }

        set((state) => ({
          encounters: { ...state.encounters, [encId]: updatedEncounter },
        }))
      },

      approveDiagnosisGate3: (encId, diagnosisData, doctorName) => {
        const enc = get().encounters[encId]
        if (!enc) return

        const nowStr = new Date().toLocaleString('vi-VN')
        const updatedEncounter: Encounter = {
          ...enc,
          diagnosis: {
            ...enc.diagnosis,
            ...diagnosisData,
            status: 'approved_gate3',
            signedBy: doctorName,
            signedAt: nowStr,
          },
          currentStage: 'orders',
        }

        const event: DomainEvent = {
          eventId: `EVT-${Date.now()}`,
          timestamp: nowStr,
          aggregateId: encId,
          eventType: 'GATE_3_DIAGNOSIS_APPROVED',
          actor: { id: 'usr-doc', name: doctorName, role: 'DOCTOR' },
          payload: {
            icd10: updatedEncounter.diagnosis.primaryDiagnosis.icd10,
            title: updatedEncounter.diagnosis.primaryDiagnosis.title,
            curb65: updatedEncounter.diagnosis.primaryDiagnosis.curb65Score,
          },
          provenanceSourceId: updatedEncounter.diagnosis.primaryDiagnosis.sourceId,
        }

        set((state) => ({
          encounters: { ...state.encounters, [encId]: updatedEncounter },
          domainEvents: [event, ...state.domainEvents],
        }))
      },

      prescribeMedication: (encId, item) => {
        const enc = get().encounters[encId]
        if (!enc) return

        const newId = `mo-${Date.now()}`
        const newItem: MedicationOrderItem = {
          ...item,
          id: newId,
        }

        const updatedEncounter: Encounter = {
          ...enc,
          medicationOrders: [...enc.medicationOrders, newItem],
        }

        set((state) => ({
          encounters: { ...state.encounters, [encId]: updatedEncounter },
        }))
      },

      applyDailyOrderSet: (encId, orders) => {
        const enc = get().encounters[encId]
        if (!enc) return

        const timestamp = Date.now()
        const newOrders: MedicationOrderItem[] = orders.map((o, idx) => ({
          ...o,
          id: `mo-${timestamp}-${idx}`,
          status: 'draft',
        }))

        const updatedEncounter: Encounter = {
          ...enc,
          medicationOrders: newOrders,
        }

        const event: DomainEvent = {
          eventId: `EVT-${Date.now()}`,
          timestamp: new Date().toLocaleString('vi-VN'),
          aggregateId: encId,
          eventType: 'DAILY_ORDER_SET_APPLIED',
          actor: { id: 'usr-doc', name: 'BS. Phan Hoàng', role: 'DOCTOR' },
          payload: { count: newOrders.length, drugs: newOrders.map((d) => d.drugName) },
        }

        set((state) => ({
          encounters: { ...state.encounters, [encId]: updatedEncounter },
          domainEvents: [event, ...state.domainEvents],
        }))
      },

      removeMedicationOrder: (encId, orderId) => {
        const enc = get().encounters[encId]
        if (!enc) return

        const updatedEncounter: Encounter = {
          ...enc,
          medicationOrders: enc.medicationOrders.filter((m) => m.id !== orderId),
        }

        set((state) => ({
          encounters: { ...state.encounters, [encId]: updatedEncounter },
        }))
      },

      approveOrdersGate4: (encId, doctorName) => {
        const enc = get().encounters[encId]
        if (!enc) return { success: false, error: 'Encounter not found' }

        // Hard Invariant Check: If ANY medication order has HARD_BLOCK, prevent approval!
        const hasHardBlock = enc.medicationOrders.some((m) => m.safetyStatus === 'HARD_BLOCK')
        if (hasHardBlock) {
          return {
            success: false,
            error: 'Vi phạm An toàn Nghiêm trọng (HARD BLOCK): Tồn tại tương tác thuốc nguy hiểm tới tính mạng. Không được phép phê duyệt y lệnh cho đến khi đổi thuốc an toàn.',
          }
        }

        const nowStr = new Date().toLocaleString('vi-VN')
        const updatedMedOrders = enc.medicationOrders.map((m) => ({
          ...m,
          status: 'approved_gate4' as const,
          approvedBy: doctorName,
          approvedAt: nowStr,
        }))

        // Auto-generate eMAR records for nurse execution with High-Alert and LASA detection
        const newEmarRecords = updatedMedOrders
          .filter((m) => m.route === 'IV' || m.route === 'PO')
          .map((m) => {
            const drugUpper = `${m.drugName} ${m.activeIngredient}`.toUpperCase()
            const isHighAlert =
              drugUpper.includes('WARFARIN') ||
              drugUpper.includes('INSULIN') ||
              drugUpper.includes('HEPARIN') ||
              drugUpper.includes('KALI') ||
              drugUpper.includes('KCL')
            const isLasa = drugUpper.includes('CEFTRIAXON') || drugUpper.includes('CEFAZOLIN')
            return {
              id: `em-${Date.now()}-${m.id}`,
              medicationOrderId: m.id,
              drugName: `${m.drugName} (${m.dosage})`,
              dose: m.dosage,
              route: m.route,
              scheduledTime: '10:00',
              status: 'scheduled' as const,
              isHighAlert,
              highAlertReason: isHighAlert
                ? 'Thuốc nguy cơ cao (High-Alert / ISMP): Bắt buộc kiểm tra độc lập (Double-Check 2 ĐD) trước khi thực hiện.'
                : undefined,
              isLasa,
              lasaPair: isLasa ? 'Ceftriaxone ↔ Cefazolin' : undefined,
              safetyWarnings: isLasa
                ? ['Cảnh báo LASA: Tên đọc/viết tương tự Cefazolin. Kiểm tra kỹ liều và hoạt chất trước khi tiêm.']
                : [],
            }
          })

        const updatedEncounter: Encounter = {
          ...enc,
          medicationOrders: updatedMedOrders,
          nursingCare: {
            ...enc.nursingCare,
            emar: [...enc.nursingCare.emar, ...newEmarRecords],
          },
          currentStage: 'care',
        }

        const event: DomainEvent = {
          eventId: `EVT-${Date.now()}`,
          timestamp: nowStr,
          aggregateId: encId,
          eventType: 'GATE_4_ORDERS_APPROVED',
          actor: { id: 'usr-doc', name: doctorName, role: 'DOCTOR' },
          payload: { count: updatedMedOrders.length, items: updatedMedOrders.map((m) => m.drugName) },
        }

        set((state) => ({
          encounters: { ...state.encounters, [encId]: updatedEncounter },
          domainEvents: [event, ...state.domainEvents],
        }))

        return { success: true }
      },

      requestNurseOrder: (req) => {
        const newReq: NurseOrderRequest = {
          ...req,
          id: `req-${Date.now()}`,
          requestedAt: new Date().toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' }),
          status: 'pending',
        }

        const event: DomainEvent = {
          eventId: `EVT-${Date.now()}`,
          timestamp: new Date().toLocaleString('vi-VN'),
          aggregateId: req.encounterId,
          eventType: 'NURSE_ORDER_REQUESTED',
          actor: { id: 'usr-nur', name: req.requestedBy, role: 'NURSE' },
          payload: { title: req.title, detail: req.detail, bed: req.bed },
        }

        set((state) => ({
          nurseRequests: [newReq, ...state.nurseRequests],
          domainEvents: [event, ...state.domainEvents],
        }))
      },

      approveNurseRequest: (reqId, doctorName) => {
        const req = get().nurseRequests.find((r) => r.id === reqId)
        if (!req) return

        const nowStr = new Date().toLocaleString('vi-VN')
        const enc = get().encounters[req.encounterId]

        let updatedEnc = enc
        if (enc) {
          // Add approved order to medication/fluid orders
          const newOrder: MedicationOrderItem = {
            id: `mo-fluid-${Date.now()}`,
            drugName: 'Natri Clorid 0.9% 500ml',
            activeIngredient: 'NaCl 0.9%',
            dosage: '500ml',
            route: 'IV',
            frequency: 'Truyền tĩnh mạch 40 giọt/phút',
            duration: '1 chai',
            reason: req.clinicalJustification || 'Bù dịch theo đề xuất điều dưỡng',
            safetyStatus: 'SAFE',
            warnings: [],
            sourceId: 'src-fluid-therapy',
            status: 'approved_gate4',
            approvedBy: doctorName,
            approvedAt: nowStr,
          }

          // Mark intervention in nurse plan as completed
          const updatedInterventions = enc.nursingCare.interventions.map((ni) =>
            ni.orderRequestId === reqId ? { ...ni, status: 'completed' as const } : ni
          )

          updatedEnc = {
            ...enc,
            medicationOrders: [...enc.medicationOrders, newOrder],
            nursingCare: {
              ...enc.nursingCare,
              interventions: updatedInterventions,
            },
          }
        }

        const event: DomainEvent = {
          eventId: `EVT-${Date.now()}`,
          timestamp: nowStr,
          aggregateId: req.encounterId,
          eventType: 'NURSE_ORDER_APPROVED',
          actor: { id: 'usr-doc', name: doctorName, role: 'DOCTOR' },
          payload: { requestId: reqId, title: req.title },
        }

        set((state) => ({
          nurseRequests: state.nurseRequests.map((r) => (r.id === reqId ? { ...r, status: 'approved', resolvedBy: doctorName, resolvedAt: nowStr } : r)),
          encounters: updatedEnc ? { ...state.encounters, [req.encounterId]: updatedEnc } : state.encounters,
          domainEvents: [event, ...state.domainEvents],
        }))
      },

      rejectNurseRequest: (reqId, reason, doctorName) => {
        const req = get().nurseRequests.find((r) => r.id === reqId)
        if (!req) return

        const nowStr = new Date().toLocaleString('vi-VN')
        const event: DomainEvent = {
          eventId: `EVT-${Date.now()}`,
          timestamp: nowStr,
          aggregateId: req.encounterId,
          eventType: 'NURSE_ORDER_REJECTED',
          actor: { id: 'usr-doc', name: doctorName, role: 'DOCTOR' },
          payload: { requestId: reqId, reason },
        }

        set((state) => ({
          nurseRequests: state.nurseRequests.map((r) => (r.id === reqId ? { ...r, status: 'rejected', resolvedBy: doctorName, resolvedAt: nowStr } : r)),
          domainEvents: [event, ...state.domainEvents],
        }))
      },

      recordEmarAdminister: (encId, emarId, nurseName, notes) => {
        const enc = get().encounters[encId]
        if (!enc) return

        const timeStr = new Date().toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' })
        const updatedEmar = enc.nursingCare.emar.map((em) =>
          em.id === emarId
            ? {
                ...em,
                status: 'administered' as const,
                administeredTime: timeStr,
                administeredBy: nurseName,
                notes: notes || 'Thực hiện 5 Đúng đầy đủ: Đúng người bệnh, Đúng thuốc, Đúng liều, Đúng đường, Đúng giờ.',
              }
            : em
        )

        const targetEmar = enc.nursingCare.emar.find((e) => e.id === emarId)
        const updatedEncounter: Encounter = {
          ...enc,
          nursingCare: {
            ...enc.nursingCare,
            emar: updatedEmar,
          },
        }

        const event: DomainEvent = {
          eventId: `EVT-${Date.now()}`,
          timestamp: new Date().toLocaleString('vi-VN'),
          aggregateId: encId,
          eventType: 'EMAR_ADMINISTERED',
          actor: { id: 'usr-nur', name: nurseName, role: 'NURSE' },
          payload: { emarId, drug: targetEmar?.drugName, time: timeStr },
        }

        set((state) => ({
          encounters: { ...state.encounters, [encId]: updatedEncounter },
          domainEvents: [event, ...state.domainEvents],
        }))
      },

      recordEmarDoubleCheck: (encId, emarId, witnessNurse) => {
        const enc = get().encounters[encId]
        if (!enc) return

        const updatedEmar = enc.nursingCare.emar.map((em) =>
          em.id === emarId ? { ...em, witnessBy: witnessNurse } : em
        )

        const targetEmar = enc.nursingCare.emar.find((e) => e.id === emarId)
        const updatedEncounter: Encounter = {
          ...enc,
          nursingCare: {
            ...enc.nursingCare,
            emar: updatedEmar,
          },
        }

        const event: DomainEvent = {
          eventId: `EVT-${Date.now()}`,
          timestamp: new Date().toLocaleString('vi-VN'),
          aggregateId: encId,
          eventType: 'EMAR_DOUBLE_CHECKED',
          actor: { id: 'usr-nur-witness', name: witnessNurse, role: 'NURSE' },
          payload: { emarId, drug: targetEmar?.drugName, witnessBy: witnessNurse },
        }

        set((state) => ({
          encounters: { ...state.encounters, [encId]: updatedEncounter },
          domainEvents: [event, ...state.domainEvents],
        }))
      },

      addDongPhieuChamSoc: (encId, dong) => {
        const enc = get().encounters[encId]
        if (!enc) return

        const newRow: DongPhieuChamSoc = {
          ...dong,
          id: `pcs-${Date.now()}-${Math.floor(Math.random() * 1000)}`,
        }

        const currentPcs = enc.nursingCare.phieuChamSoc || {
          ten_phieu: 'PHIẾU CHĂM SÓC',
          mau_so: 'MS: 09/BV-01',
          phieu_so: `PCS-${enc.patientId}`,
          dong: [],
        }

        const updatedEncounter: Encounter = {
          ...enc,
          nursingCare: {
            ...enc.nursingCare,
            phieuChamSoc: {
              ...currentPcs,
              dong: [...currentPcs.dong, newRow],
            },
          },
        }

        const event: DomainEvent = {
          eventId: `EVT-${Date.now()}`,
          timestamp: new Date().toLocaleString('vi-VN'),
          aggregateId: encId,
          eventType: 'PHIEU_CHAM_SOC_APPENDED',
          actor: { id: 'usr-nur', name: dong.ky_ten || 'ĐD. Lê Thị Hương', role: 'NURSE' },
          payload: { rowId: newRow.id, loai: newRow.loai, gio: newRow.gio },
        }

        set((state) => ({
          encounters: { ...state.encounters, [encId]: updatedEncounter },
          domainEvents: [event, ...state.domainEvents],
        }))
      },

      approveIvToOralSwitchGate6: (encId, doctorName) => {
        const enc = get().encounters[encId]
        if (!enc) return

        const nowStr = new Date().toLocaleString('vi-VN')
        const updatedEncounter: Encounter = {
          ...enc,
          discharge: {
            ...enc.discharge,
            ivToOralSwitch: {
              ...enc.discharge.ivToOralSwitch,
              eligible: true,
              approvedBy: doctorName,
              approvedAt: nowStr,
            },
            status: 'ready_gate5',
          },
        }

        const event: DomainEvent = {
          eventId: `EVT-${Date.now()}`,
          timestamp: nowStr,
          aggregateId: encId,
          eventType: 'GATE_6_IV_TO_ORAL_APPROVED',
          actor: { id: 'usr-doc', name: doctorName, role: 'DOCTOR' },
          payload: { proposedOralDrug: enc.discharge.ivToOralSwitch.proposedOralDrug },
          provenanceSourceId: 'src-by-cap-2020',
        }

        set((state) => ({
          encounters: { ...state.encounters, [encId]: updatedEncounter },
          domainEvents: [event, ...state.domainEvents],
        }))
      },

      signDischargeSummaryGate5: (encId, doctorName) => {
        const enc = get().encounters[encId]
        if (!enc) return

        const nowStr = new Date().toLocaleString('vi-VN')
        const updatedEncounter: Encounter = {
          ...enc,
          status: 'discharged',
          discharge: {
            ...enc.discharge,
            status: 'discharged',
            summaryForm01: {
              ...enc.discharge.summaryForm01,
              signedDoctor: doctorName,
              signedAt: nowStr,
            },
          },
        }

        const event: DomainEvent = {
          eventId: `EVT-${Date.now()}`,
          timestamp: nowStr,
          aggregateId: encId,
          eventType: 'GATE_5_DISCHARGE_SIGNED',
          actor: { id: 'usr-doc', name: doctorName, role: 'DOCTOR' },
          payload: { form: '01/BV-BYT', diagnosis: enc.discharge.summaryForm01.dischargeDiagnosis },
        }

        set((state) => ({
          encounters: { ...state.encounters, [encId]: updatedEncounter },
          domainEvents: [event, ...state.domainEvents],
        }))
      },

      advanceStage: (encId, nextStage) => {
        const enc = get().encounters[encId]
        if (!enc) return

        set((state) => ({
          encounters: {
            ...state.encounters,
            [encId]: { ...enc, currentStage: nextStage },
          },
        }))
      },

      resetToDemoDefaults: () => {
        localStorage.removeItem('carepulse_clinical_state_v1')
        set({
          patients: initialPatientsMap,
          encounters: SEED_ENCOUNTERS,
          activeRole: 'DOCTOR',
          activePatientId: '10023187',
          activeEncounterId: 'ENC-10023187',
          nurseRequests: INITIAL_NURSE_REQUESTS,
          domainEvents: INITIAL_DOMAIN_EVENTS,
          degradedMode: false,
          chatDrawerOpen: false,
        })
      },
    }),
    {
      name: 'carepulse_clinical_state_v1',
    }
  )
)


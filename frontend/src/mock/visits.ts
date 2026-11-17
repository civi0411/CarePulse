import type { StatusKind } from '../components/StatusLabel'

/** Người bệnh và visit giả định. Một PID có thể có nhiều visit. */
export interface PatientRecord {
  pid: string
  name: string
  sex: string
  age: number
}

export interface Visit {
  id: string
  pid: string
  ward: string
  admitted: string
  discharged?: string
  diagnosis: string
  status: 'Đang điều trị' | 'Đã ra viện'
  summary: string
  /** Trạng thái tĩnh cho visit không dựng chi tiết */
  orders: { kind: StatusKind; label: string }
  plan: { kind: StatusKind; label: string }
}

/** Visit được dựng đầy đủ để thử hai tính năng hỗ trợ. */
export const MAIN_VISIT = 'V2611-0042'

export const patients: PatientRecord[] = [
  { pid: '10023187', name: 'Nguyễn Văn An', sex: 'Nam', age: 67 },
  { pid: '10047752', name: 'Trần Thị Bình', sex: 'Nữ', age: 54 },
  { pid: '10008816', name: 'Lê Văn Cường', sex: 'Nam', age: 72 },
]

export const visits: Visit[] = [
  {
    id: 'V2611-0042',
    pid: '10023187',
    ward: 'Nội tổng hợp',
    admitted: '13/11/2026',
    diagnosis: 'Viêm phổi mắc phải cộng đồng, mức độ trung bình',
    status: 'Đang điều trị',
    summary:
      'Ho có đờm 3 ngày, sốt, khó thở khi gắng sức. Đang dùng warfarin vì rung nhĩ (khởi trị ở visit V2603-0117). AI đã soạn bản nháp y lệnh, chờ ba vai duyệt.',
    orders: { kind: 'pending', label: 'Chờ duyệt' },
    plan: { kind: 'info', label: 'Chờ y lệnh chốt' },
  },
  {
    id: 'V2611-0051',
    pid: '10047752',
    ward: 'Nội tổng hợp',
    admitted: '14/11/2026',
    diagnosis: 'Nhiễm khuẩn đường tiết niệu',
    status: 'Đang điều trị',
    summary: 'Mới nhập viện. Đang chờ kết quả xét nghiệm nên AI chưa soạn bản nháp y lệnh.',
    orders: { kind: 'info', label: 'Chưa soạn' },
    plan: { kind: 'info', label: 'Chờ y lệnh chốt' },
  },
  {
    id: 'V2611-0038',
    pid: '10008816',
    ward: 'Nội tổng hợp',
    admitted: '11/11/2026',
    diagnosis: 'Đợt cấp bệnh phổi tắc nghẽn mạn tính',
    status: 'Đang điều trị',
    summary: 'Y lệnh đã đủ ba xác nhận. Điều dưỡng đã lập kế hoạch và đang thực hiện.',
    orders: { kind: 'confirmed', label: 'Đã chốt' },
    plan: { kind: 'confirmed', label: 'Đang thực hiện' },
  },
  {
    id: 'V2607-0203',
    pid: '10008816',
    ward: 'Nội tổng hợp',
    admitted: '02/07/2026',
    discharged: '08/07/2026',
    diagnosis: 'Đợt cấp bệnh phổi tắc nghẽn mạn tính',
    status: 'Đã ra viện',
    summary: 'Visit đã đóng. Hồ sơ chỉ để xem lại.',
    orders: { kind: 'confirmed', label: 'Đã chốt' },
    plan: { kind: 'confirmed', label: 'Đã hoàn thành' },
  },
  {
    id: 'V2603-0117',
    pid: '10023187',
    ward: 'Tim mạch',
    admitted: '09/03/2026',
    discharged: '14/03/2026',
    diagnosis: 'Rung nhĩ mới phát hiện',
    status: 'Đã ra viện',
    summary:
      'Bắt đầu warfarin, INR lúc ra viện 2,3. Ghi nhận tiền sử phát ban nhẹ với penicillin. Visit đã đóng, hồ sơ chỉ để xem lại.',
    orders: { kind: 'confirmed', label: 'Đã chốt' },
    plan: { kind: 'confirmed', label: 'Đã hoàn thành' },
  },
]

export const patientByPid = (pid: string) => patients.find((p) => p.pid === pid)
export const visitById = (id: string) => visits.find((v) => v.id === id)
export const visitsOfPid = (pid: string) => visits.filter((v) => v.pid === pid)

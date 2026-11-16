import type { Patient } from '../types'

/** Ca giả định. Không lấy từ bệnh án thật. */
export const patient: Patient = {
  caseCode: 'MH-001',
  age: 67,
  sex: 'Nam',
  weightKg: 62,
  ward: 'Khoa Nội tổng hợp (minh họa)',
  diagnosis: 'Viêm phổi mắc phải cộng đồng, mức độ trung bình',
  presentation: 'Ho có đờm 3 ngày, sốt, khó thở khi gắng sức.',
  history: ['Rung nhĩ, dùng warfarin dài hạn'],
  allergies: ['Penicillin: phát ban nhẹ (tiền sử)'],
  currentMeds: ['Warfarin 3 mg, uống mỗi tối'],
  vitals: [
    { id: 'v1', label: 'Nhiệt độ', value: '38,6', unit: '°C', reference: '36,5–37,5', flag: 'high' },
    { id: 'v2', label: 'Nhịp thở', value: '24', unit: 'lần/phút', reference: '12–20', flag: 'high' },
    { id: 'v3', label: 'SpO₂ (khí phòng)', value: '92', unit: '%', reference: '≥ 95', flag: 'low' },
    { id: 'v4', label: 'Mạch', value: '98', unit: 'lần/phút', reference: '60–100', flag: 'normal' },
    { id: 'v5', label: 'Huyết áp', value: '128/78', unit: 'mmHg', reference: '< 130/80', flag: 'normal' },
  ],
  labs: [
    { id: 'l1', label: 'Bạch cầu', value: '14,2', unit: '×10⁹/L', reference: '4,0–10,0', flag: 'high' },
    { id: 'l2', label: 'CRP', value: '86', unit: 'mg/L', reference: '< 5', flag: 'high' },
    { id: 'l3', label: 'Creatinine huyết thanh', value: '1,5', unit: 'mg/dL', reference: '0,7–1,3', flag: 'high' },
    { id: 'l4', label: 'eGFR', value: '48', unit: 'mL/phút/1,73 m²', reference: '≥ 90', flag: 'low' },
    { id: 'l5', label: 'INR', value: '2,4', unit: '', reference: 'Mục tiêu 2,0–3,0 khi dùng warfarin', flag: 'on-target' },
  ],
}

import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  HeartPulse,
  Plus,
  ShieldAlert,
  UserPlus,
} from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useClinicalStore } from '../store/clinicalStore'
import type { TriageLevel } from '../types/clinical'

export function NewPatientAdmissionView() {
  const navigate = useNavigate()
  const { admitNewPatient } = useClinicalStore()

  // Form State
  const [fullName, setFullName] = useState('')
  const [age, setAge] = useState<number>(45)
  const [gender, setGender] = useState<'Nam' | 'Nữ'>('Nam')
  const [dob, setDob] = useState('15/08/1981')
  const [phone, setPhone] = useState('0912 888 777')
  const [address, setAddress] = useState('Số 55 Giải Phóng, Q. Hai Bà Trưng, Hà Nội')
  const [nationalId, setNationalId] = useState('001181056789')
  const [insuranceId, setInsuranceId] = useState('DN4010998877665')
  const [department, setDepartment] = useState('Khoa Nội Tổng Hợp')
  const [bed, setBed] = useState('Giường 15 - Phòng 305')
  const [triage, setTriage] = useState<TriageLevel>('P3_STANDARD')
  const [reason, setReason] = useState('')

  // Allergies & Chronic conditions
  const [allergenInput, setAllergenInput] = useState('')
  const [allergies, setAllergies] = useState<string[]>([])
  const [chronicConditionInput, setChronicConditionInput] = useState('')
  const [chronicConditions, setChronicConditions] = useState<string[]>([])
  const [medsInput, setMedsInput] = useState('')
  const [currentMeds, setCurrentMeds] = useState<string[]>([])

  const [error, setError] = useState<string | null>(null)

  const handleAddAllergy = () => {
    if (!allergenInput.trim()) return
    setAllergies([...allergies, allergenInput.trim()])
    setAllergenInput('')
  }

  const handleAddCondition = () => {
    if (!chronicConditionInput.trim()) return
    setChronicConditions([...chronicConditions, chronicConditionInput.trim()])
    setChronicConditionInput('')
  }

  const handleAddMed = () => {
    if (!medsInput.trim()) return
    setCurrentMeds([...currentMeds, medsInput.trim()])
    setMedsInput('')
  }

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!fullName.trim()) {
      setError('Vui lòng nhập họ và tên người bệnh.')
      return
    }
    if (!reason.trim()) {
      setError('Vui lòng nhập lý do nhập viện lâm sàng.')
      return
    }

    const patientData = {
      fullName: fullName.trim(),
      dob,
      age: Number(age) || 30,
      gender,
      phone,
      address,
      nationalId,
      insuranceId,
      allergies: allergies.map((a, idx) => ({
        id: `alg-${Date.now()}-${idx}`,
        allergen: a,
        reaction: 'Mày đay, dị ứng',
        severity: 'moderate' as const,
      })),
      chronicConditions,
      currentMedications: currentMeds,
      department,
      bed,
    }

    const { encounterId } = admitNewPatient(patientData, {
      reason: reason.trim(),
      triage,
    })

    // Navigate directly into newly admitted patient encounter
    navigate(`/app/enc/${encounterId}`)
  }

  return (
    <div className="p-6 max-w-4xl mx-auto w-full space-y-6">
      {/* Header */}
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={() => navigate('/app/worklist')}
          className="rounded-lg border border-line bg-surface p-2 text-ink hover:bg-sunken transition-colors"
        >
          <ArrowLeft className="h-4 w-4" />
        </button>
        <div>
          <h1 className="text-[20px] font-bold text-ink">Tiếp nhận Người bệnh mới (Admission Intake)</h1>
          <p className="text-[12px] text-ink-2">Nhập thông tin hành chính, phân loại cấp cứu và khởi tạo hồ sơ bệnh án số</p>
        </div>
      </div>

      <form onSubmit={handleSubmit} className="space-y-6">
        {/* Section 1: Administrative Details */}
        <div className="rounded-xl border border-line bg-surface p-5 shadow-2xs space-y-4">
          <div className="flex items-center gap-2 border-b border-line pb-3">
            <UserPlus className="h-4 w-4 text-ink-2" />
            <h2 className="text-[14px] font-semibold text-ink">1. Thông tin Hành chính & Định danh</h2>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-[13px]">
            <div className="md:col-span-2">
              <label className="block text-[12px] font-medium text-ink">Họ và tên người bệnh (*):</label>
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="VD: Lê Thị Thu Nga"
                className="mt-1 w-full rounded-md border border-line bg-sunken px-3 py-1.5 text-ink focus:border-ink focus:bg-surface focus:outline-hidden"
              />
            </div>

            <div>
              <label className="block text-[12px] font-medium text-ink">Giới tính:</label>
              <select
                value={gender}
                onChange={(e) => setGender(e.target.value as any)}
                className="mt-1 w-full rounded-md border border-line bg-sunken px-3 py-1.5 text-ink focus:border-ink focus:outline-hidden"
              >
                <option value="Nam">Nam</option>
                <option value="Nữ">Nữ</option>
              </select>
            </div>

            <div>
              <label className="block text-[12px] font-medium text-ink">Tuổi:</label>
              <input
                type="number"
                value={age}
                onChange={(e) => setAge(Number(e.target.value))}
                className="mt-1 w-full rounded-md border border-line bg-sunken px-3 py-1.5 text-ink focus:border-ink focus:outline-hidden"
              />
            </div>

            <div>
              <label className="block text-[12px] font-medium text-ink">Ngày sinh:</label>
              <input
                type="text"
                value={dob}
                onChange={(e) => setDob(e.target.value)}
                placeholder="DD/MM/YYYY"
                className="mt-1 w-full rounded-md border border-line bg-sunken px-3 py-1.5 text-ink focus:border-ink focus:outline-hidden"
              />
            </div>

            <div>
              <label className="block text-[12px] font-medium text-ink">Số điện thoại liên lạc:</label>
              <input
                type="text"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                className="mt-1 w-full rounded-md border border-line bg-sunken px-3 py-1.5 text-ink focus:border-ink focus:outline-hidden"
              />
            </div>

            <div>
              <label className="block text-[12px] font-medium text-ink">Số CCCD / Định danh:</label>
              <input
                type="text"
                value={nationalId}
                onChange={(e) => setNationalId(e.target.value)}
                className="mt-1 w-full rounded-md border border-line bg-sunken px-3 py-1.5 text-ink focus:border-ink focus:outline-hidden"
              />
            </div>

            <div>
              <label className="block text-[12px] font-medium text-ink">Mã thẻ BHYT:</label>
              <input
                type="text"
                value={insuranceId}
                onChange={(e) => setInsuranceId(e.target.value)}
                className="mt-1 w-full rounded-md border border-line bg-sunken px-3 py-1.5 text-ink focus:border-ink focus:outline-hidden"
              />
            </div>

            <div>
              <label className="block text-[12px] font-medium text-ink">Địa chỉ cư trú:</label>
              <input
                type="text"
                value={address}
                onChange={(e) => setAddress(e.target.value)}
                className="mt-1 w-full rounded-md border border-line bg-sunken px-3 py-1.5 text-ink focus:border-ink focus:outline-hidden"
              />
            </div>
          </div>
        </div>

        {/* Section 2: Clinical Reason, Triage & Ward */}
        <div className="rounded-xl border border-line bg-surface p-5 shadow-2xs space-y-4">
          <div className="flex items-center gap-2 border-b border-line pb-3">
            <HeartPulse className="h-4 w-4 text-ink-2" />
            <h2 className="text-[14px] font-semibold text-ink">2. Phân loại Cấp cứu & Tiếp nhận Khoa</h2>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-[13px]">
            <div className="md:col-span-2">
              <label className="block text-[12px] font-medium text-ink">Lý do vào viện chính (Chief Complaint) (*):</label>
              <input
                type="text"
                required
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                placeholder="VD: Đau ngực trái lan lên cằm, vã mồ hôi 2 giờ"
                className="mt-1 w-full rounded-md border border-line bg-sunken px-3 py-1.5 text-ink focus:border-ink focus:bg-surface focus:outline-hidden"
              />
            </div>

            <div>
              <label className="block text-[12px] font-medium text-ink">Mức độ Triage Cấp cứu:</label>
              <select
                value={triage}
                onChange={(e) => setTriage(e.target.value as any)}
                className="mt-1 w-full rounded-md border border-line bg-sunken px-3 py-1.5 text-ink focus:border-ink focus:outline-hidden font-semibold"
              >
                <option value="P1_CRITICAL">P1 - Cấp cứu khẩn cấp (Hồi sức)</option>
                <option value="P2_URGENT">P2 - Ưu tiên cao (Khám trong 15p)</option>
                <option value="P3_STANDARD">P3 - Tiêu chuẩn (Khám thông thường)</option>
                <option value="P4_NON_URGENT">P4 - Không khẩn</option>
              </select>
            </div>

            <div>
              <label className="block text-[12px] font-medium text-ink">Khoa tiếp nhận điều trị:</label>
              <input
                type="text"
                value={department}
                onChange={(e) => setDepartment(e.target.value)}
                className="mt-1 w-full rounded-md border border-line bg-sunken px-3 py-1.5 text-ink focus:border-ink focus:outline-hidden"
              />
            </div>

            <div className="md:col-span-2">
              <label className="block text-[12px] font-medium text-ink">Giường bệnh bố trí:</label>
              <input
                type="text"
                value={bed}
                onChange={(e) => setBed(e.target.value)}
                className="mt-1 w-full rounded-md border border-line bg-sunken px-3 py-1.5 text-ink focus:border-ink focus:outline-hidden"
              />
            </div>
          </div>
        </div>

        {/* Section 3: Allergies & Medications History */}
        <div className="rounded-xl border border-line bg-surface p-5 shadow-2xs space-y-4">
          <div className="flex items-center gap-2 border-b border-line pb-3">
            <ShieldAlert className="h-4 w-4 text-ink-2" />
            <h2 className="text-[14px] font-semibold text-ink">3. Tiền sử Dị ứng, Bệnh mạn tính & Thuốc đang dùng</h2>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-[13px]">
            {/* Allergies */}
            <div>
              <label className="block text-[12px] font-medium text-red-600">Tiền sử dị ứng thuốc/thức ăn:</label>
              <div className="mt-1 flex gap-2">
                <input
                  type="text"
                  value={allergenInput}
                  onChange={(e) => setAllergenInput(e.target.value)}
                  placeholder="VD: Penicillin, Sulfamid..."
                  className="flex-1 rounded-md border border-line bg-sunken px-2.5 py-1 text-[12px] text-ink focus:border-ink focus:outline-hidden"
                />
                <button
                  type="button"
                  onClick={handleAddAllergy}
                  className="rounded bg-line px-2.5 py-1 text-[12px] font-medium hover:bg-line-strong text-ink"
                >
                  <Plus className="h-3.5 w-3.5" />
                </button>
              </div>
              <div className="mt-2 flex flex-wrap gap-1">
                {allergies.map((a, i) => (
                  <span key={i} className="rounded bg-red-500/10 border border-red-500/30 px-2 py-0.5 text-[11px] font-semibold text-red-700">
                    {a}
                  </span>
                ))}
              </div>
            </div>

            {/* Chronic Conditions */}
            <div>
              <label className="block text-[12px] font-medium text-ink">Bệnh lý nền mạn tính:</label>
              <div className="mt-1 flex gap-2">
                <input
                  type="text"
                  value={chronicConditionInput}
                  onChange={(e) => setChronicConditionInput(e.target.value)}
                  placeholder="VD: Đái tháo đường, Rung nhĩ..."
                  className="flex-1 rounded-md border border-line bg-sunken px-2.5 py-1 text-[12px] text-ink focus:border-ink focus:outline-hidden"
                />
                <button
                  type="button"
                  onClick={handleAddCondition}
                  className="rounded bg-line px-2.5 py-1 text-[12px] font-medium hover:bg-line-strong text-ink"
                >
                  <Plus className="h-3.5 w-3.5" />
                </button>
              </div>
              <div className="mt-2 flex flex-wrap gap-1">
                {chronicConditions.map((c, i) => (
                  <span key={i} className="rounded bg-sunken border border-line px-2 py-0.5 text-[11px] font-medium text-ink">
                    {c}
                  </span>
                ))}
              </div>
            </div>

            {/* Current Meds */}
            <div>
              <label className="block text-[12px] font-medium text-ink">Thuốc đang dùng tại nhà:</label>
              <div className="mt-1 flex gap-2">
                <input
                  type="text"
                  value={medsInput}
                  onChange={(e) => setMedsInput(e.target.value)}
                  placeholder="VD: Warfarin 2mg, Metformin..."
                  className="flex-1 rounded-md border border-line bg-sunken px-2.5 py-1 text-[12px] text-ink focus:border-ink focus:outline-hidden"
                />
                <button
                  type="button"
                  onClick={handleAddMed}
                  className="rounded bg-line px-2.5 py-1 text-[12px] font-medium hover:bg-line-strong text-ink"
                >
                  <Plus className="h-3.5 w-3.5" />
                </button>
              </div>
              <div className="mt-2 flex flex-wrap gap-1">
                {currentMeds.map((m, i) => (
                  <span key={i} className="rounded bg-sunken border border-line px-2 py-0.5 text-[11px] font-medium text-ink">
                    {m}
                  </span>
                ))}
              </div>
            </div>
          </div>
        </div>

        {error && (
          <div className="flex items-center gap-2 rounded-lg border border-red-300 bg-red-50 p-3 text-[13px] text-red-700">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {/* Submit */}
        <div className="flex items-center justify-end gap-3 pt-2">
          <button
            type="button"
            onClick={() => navigate('/app/worklist')}
            className="rounded-lg border border-line px-4 py-2 text-[13px] font-medium text-ink-2 hover:bg-sunken hover:text-ink"
          >
            Hủy bỏ
          </button>
          <button
            type="submit"
            className="inline-flex items-center gap-2 rounded-lg border border-ink bg-ink px-5 py-2 text-[13px] font-semibold text-surface hover:bg-ink-2 transition-colors shadow-xs"
          >
            <CheckCircle2 className="h-4 w-4" />
            <span>Khởi tạo Hồ sơ & Bắt đầu Khám</span>
          </button>
        </div>
      </form>
    </div>
  )
}

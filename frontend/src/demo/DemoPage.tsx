import { useState, useReducer } from 'react'
import {
  ROLE_ORDER,
  confirmedCount,
  initialReview,
  isFinal,
  reviewReducer,
} from '../lib/review'
import { orderLines } from '../mock/orders'
import { patient } from '../mock/patient'
import { MAIN_VISIT, visitById } from '../mock/visits'
import { ChatPage } from './ChatPage'
import { DoctorWorkstation, type NurseRequest } from './DoctorWorkstation'
import { NurseStation } from './NurseStation'
import { RecordsPage, type LiveStatus } from './RecordsPage'
import { StationHeader } from './StationHeader'

const initialNurseRequests: NurseRequest[] = [
  {
    id: 'req-1',
    title: 'Đề xuất bù dịch: NaCl 0.9% 500ml TTM 40 giọt/phút',
    detail: 'Người bệnh sốt 38.6°C, ăn uống kém, môi se nhẹ. Điều dưỡng đề nghị bác sĩ ra y lệnh truyền dịch bổ sung.',
    time: '08:15',
    status: 'pending',
  },
]

export function DemoPage({ onExit }: { onExit: () => void }) {
  const [station, setStation] = useState<'doctor' | 'nurse'>('doctor')
  const [viewPage, setViewPage] = useState<'station' | 'records' | 'chat'>('station')
  const [visitId, setVisitId] = useState(MAIN_VISIT)
  const [chatVisit, setChatVisit] = useState(MAIN_VISIT)

  // Clinical Gates State
  const [gate3Approved, setGate3Approved] = useState(false)
  const [gate6Approved, setGate6Approved] = useState(false)
  const [gate5Approved, setGate5Approved] = useState(false)

  // 2-Party Co-signing State (Doctor & Nurse)
  const [state, dispatch] = useReducer(reviewReducer, undefined, initialReview)

  // Nurse Requests to Doctor (Cross-Role Two-Way Communication)
  const [nurseRequests, setNurseRequests] = useState<NurseRequest[]>(initialNurseRequests)

  const final = isFinal(state)
  const total = orderLines.length * ROLE_ORDER.length
  const done = ROLE_ORDER.reduce((n, r) => n + confirmedCount(state, r), 0)
  const live: LiveStatus = final
    ? { orders: { kind: 'confirmed', label: 'Đã chốt' }, plan: { kind: 'ai', label: 'AI đã đề xuất, chờ chọn' } }
    : { orders: { kind: 'pending', label: `Chờ duyệt ${done}/${total}` }, plan: { kind: 'info', label: 'Chờ y lệnh chốt' } }

  const currentVisit = visitById(visitId) ?? visitById(MAIN_VISIT)!

  const handleSendNurseRequest = (req: Omit<NurseRequest, 'id' | 'time' | 'status'>) => {
    const newReq: NurseRequest = {
      ...req,
      id: `req-${Date.now()}`,
      time: new Date().toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' }),
      status: 'pending',
    }
    setNurseRequests((prev) => [newReq, ...prev])
  }

  const handleApproveNurseRequest = (id: string) => {
    setNurseRequests((prev) =>
      prev.map((r) => (r.id === id ? { ...r, status: 'approved' } : r))
    )
  }

  const handleRejectNurseRequest = (id: string) => {
    setNurseRequests((prev) =>
      prev.map((r) => (r.id === id ? { ...r, status: 'rejected' } : r))
    )
  }

  const openVisit = (id: string) => {
    setVisitId(id)
    setViewPage('station')
    window.scrollTo(0, 0)
  }

  return (
    <div className="min-h-screen bg-ground text-ink">
      {/* Top Clinical Header & Station Switcher */}
      <StationHeader
        currentStation={station}
        onSwitchStation={(st) => {
          setStation(st)
          setViewPage('station')
        }}
        pendingNurseRequestsCount={nurseRequests.filter((r) => r.status === 'pending').length}
        patientName={patient.caseCode ? 'Nguyễn Văn An' : 'Bệnh nhân'}
        visitId={currentVisit.id}
        pid={currentVisit.pid}
        ward={currentVisit.ward}
        onExit={onExit}
        onOpenChat={() => {
          setChatVisit(currentVisit.id)
          setViewPage('chat')
        }}
        onOpenRecords={() => setViewPage('records')}
      />

      {/* Main Clinical Station Workspace */}
      <main className="mx-auto max-w-[1400px] px-4 py-4 sm:px-6">
        {viewPage === 'station' && (
          <>
            {station === 'doctor' ? (
              <DoctorWorkstation
                visitId={currentVisit.id}
                pid={currentVisit.pid}
                state={state}
                dispatch={dispatch}
                gate3Approved={gate3Approved}
                onApproveGate3={() => setGate3Approved(true)}
                gate6Approved={gate6Approved}
                onApproveGate6={() => setGate6Approved(true)}
                gate5Approved={gate5Approved}
                onApproveGate5={() => setGate5Approved(true)}
                nurseRequests={nurseRequests}
                onApproveNurseRequest={handleApproveNurseRequest}
                onRejectNurseRequest={handleRejectNurseRequest}
                onOpenVisit={openVisit}
                onSwitchToNurse={() => setStation('nurse')}
              />
            ) : (
              <NurseStation
                visitId={currentVisit.id}
                pid={currentVisit.pid}
                state={state}
                dispatch={dispatch}
                nurseRequests={nurseRequests}
                onSendNurseRequest={handleSendNurseRequest}
                onOpenVisit={openVisit}
                onSwitchToDoctor={() => setStation('doctor')}
              />
            )}
          </>
        )}

        {viewPage === 'records' && (
          <div className="space-y-4">
            <div className="flex items-center justify-between border-b border-line pb-3">
              <h2 className="text-lg font-bold text-ink">Danh Sách Hồ Sơ Bệnh Án</h2>
              <button
                type="button"
                onClick={() => setViewPage('station')}
                className="text-sm font-medium underline text-ink"
              >
                ← Quay lại trạm làm việc ({station === 'doctor' ? 'Bác sĩ' : 'Điều dưỡng'})
              </button>
            </div>
            <RecordsPage live={live} onOpen={openVisit} />
          </div>
        )}

        {viewPage === 'chat' && (
          <div className="space-y-4">
            <div className="flex items-center justify-between border-b border-line pb-3">
              <h2 className="text-lg font-bold text-ink">Trợ Lý AI Hỏi Đáp Lâm Sàng</h2>
              <button
                type="button"
                onClick={() => setViewPage('station')}
                className="text-sm font-medium underline text-ink"
              >
                ← Quay lại trạm làm việc ({station === 'doctor' ? 'Bác sĩ' : 'Điều dưỡng'})
              </button>
            </div>
            <ChatPage
              visitId={chatVisit}
              onVisitChange={setChatVisit}
              final={final}
              onOpenVisit={(id) => openVisit(id)}
            />
          </div>
        )}
      </main>
    </div>
  )
}

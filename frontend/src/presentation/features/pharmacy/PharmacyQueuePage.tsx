import {
  AlertCircle,
  ArrowUpRight,
  CheckCircle2,
  Clock,
  FileEdit,
  RefreshCw,
  Search,
  ShieldCheck,
} from 'lucide-react'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { Button } from '../../../components/ui/button'
import { StatusBadge } from '../../../components/ui/clinical'
import { policyFor } from '../../../domain/policies/rolePolicy'
import {
  pharmacyQueueGateway,
  type PharmacyExceptionTicket,
} from '../../../infrastructure/gateways/pharmacyQueueGateway'
import type { RoleKey } from '../../../lib/roles'
import { cn } from '../../../lib/utils'
import type { CaseListItem } from '../../../lib/ward'
import type { WorkTab } from '../../../ward/tabs'

const PAGE_SIZE = 15

type QueueStatusFilter = 'PENDING_REVIEW' | 'REVIEWED' | 'ALL'

const TICKET_TYPE_LABELS: Record<string, string> = {
  AMS_RESTRICTED_ANTIBIOTIC: 'Kháng sinh quản lý (QĐ 5631)',
  STAT_BREAK_THE_GLASS: 'Y lệnh Cấp cứu Khẩn (STAT)',
  HARD_STOP_OVERRIDE: 'Ghi đè Phanh An toàn',
}

function formatTicketType(raw: string): string {
  return TICKET_TYPE_LABELS[raw] ?? raw
}

function formatTimestamp(iso?: string | null): string {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleString('vi-VN', {
    hour: '2-digit',
    minute: '2-digit',
    day: '2-digit',
    month: '2-digit',
  })
}

export function PharmacyQueuePage({
  role,
  cases,
  onOpenCase,
  onToast,
  onReviewed,
}: {
  role: RoleKey
  cases: CaseListItem[] | null
  onOpenCase: (cid: string, tab?: WorkTab) => void
  onToast: (msg: string) => void
  onReviewed?: () => void
}) {
  const policy = policyFor(role)
  const canReview = policy.canApprovePharmacyException()

  const [tickets, setTickets] = useState<PharmacyExceptionTicket[] | null>(null)
  const [pendingTotal, setPendingTotal] = useState<number>(0)
  const [allTotal, setAllTotal] = useState<number>(0)
  const [loading, setLoading] = useState<boolean>(false)
  const [error, setError] = useState<string | null>(null)

  const [statusFilter, setStatusFilter] = useState<QueueStatusFilter>('PENDING_REVIEW')
  const [typeFilter, setTypeFilter] = useState<string>('ALL')
  const [query, setQuery] = useState<string>('')
  const [page, setPage] = useState<number>(1)

  const [activeAdjustId, setActiveAdjustId] = useState<string | null>(null)
  const [adjustDose, setAdjustDose] = useState<string>('')
  const [adjustNote, setAdjustNote] = useState<string>('')
  const [submittingId, setSubmittingId] = useState<string | null>(null)

  const caseById = useMemo(() => {
    const map = new Map<string, CaseListItem>()
    for (const c of cases ?? []) map.set(c.id, c)
    return map
  }, [cases])

  const loadQueue = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await pharmacyQueueGateway.listExceptions()
      setTickets(res.exceptions ?? [])
      setPendingTotal(res.pending_count ?? 0)
      setAllTotal(res.total ?? (res.exceptions?.length ?? 0))
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Không tải được hàng đợi ngoại lệ Dược lâm sàng')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void loadQueue()
  }, [loadQueue])

  const ticketTypes = useMemo(() => {
    const counts = new Map<string, number>()
    for (const t of tickets ?? []) {
      counts.set(t.ticket_type, (counts.get(t.ticket_type) ?? 0) + 1)
    }
    return Array.from(counts.entries())
  }, [tickets])

  const filtered = useMemo(() => {
    const words = query.trim().toLowerCase().split(/\s+/).filter(Boolean)
    return (tickets ?? []).filter((t) => {
      if (statusFilter !== 'ALL' && t.status !== statusFilter) return false
      if (typeFilter !== 'ALL' && t.ticket_type !== typeFilter) return false
      if (words.length === 0) return true
      const c = caseById.get(t.case_id)
      const hay = [
        t.ticket_id,
        t.case_id,
        t.encounter_id ?? '',
        t.drug_name,
        t.reason,
        t.ticket_type,
        c?.label ?? '',
        c?.room ?? '',
        c?.bed ?? '',
        ...(c?.diagnoses.map((d) => `${d.icd10} ${d.title}`) ?? []),
      ]
        .join(' ')
        .toLowerCase()
      return words.every((w) => hay.includes(w))
    })
  }, [tickets, statusFilter, typeFilter, query, caseById])

  useEffect(() => {
    setPage(1)
  }, [statusFilter, typeFilter, query])

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE))
  const safePage = Math.min(page, totalPages)
  const paged = useMemo(
    () => filtered.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE),
    [filtered, safePage],
  )

  const reviewedCount = Math.max(0, allTotal - pendingTotal)

  const handleConfirmSafe = async (t: PharmacyExceptionTicket) => {
    setSubmittingId(t.ticket_id)
    try {
      await pharmacyQueueGateway.reviewTicket(t.ticket_id, {
        action: 'confirm_safe',
        note: 'Đã hậu kiểm Dược lâm sàng (QĐ 5631 / NĐ 131): liều dùng và chỉ định phù hợp chức năng cơ quan.',
      })
      onToast(`Đã xác nhận an toàn phiếu ${t.drug_name} (${t.case_id})`)
      await loadQueue()
      onReviewed?.()
    } catch (e) {
      onToast(e instanceof Error ? e.message : 'Không lưu được kết quả thẩm định')
    } finally {
      setSubmittingId(null)
    }
  }

  const handleRecommendAdjustment = async (e: React.FormEvent, t: PharmacyExceptionTicket) => {
    e.preventDefault()
    if (!adjustNote.trim()) return
    setSubmittingId(t.ticket_id)
    try {
      await pharmacyQueueGateway.reviewTicket(t.ticket_id, {
        action: 'recommend_adjustment',
        note: adjustNote.trim(),
        recommended_dose: adjustDose.trim(),
      })
      onToast(`Đã gửi khuyến nghị chỉnh liều ${t.drug_name} về hồ sơ ${t.case_id}`)
      setActiveAdjustId(null)
      setAdjustDose('')
      setAdjustNote('')
      await loadQueue()
      onReviewed?.()
    } catch (err) {
      onToast(err instanceof Error ? err.message : 'Không gửi được khuyến nghị chỉnh liều')
    } finally {
      setSubmittingId(null)
    }
  }

  return (
    <div className="min-h-0 flex-1 overflow-y-auto">
      <div className="mx-auto grid w-full max-w-7xl gap-4 px-4 py-5 sm:px-6">
        {/* Header & KPI */}
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h1 className="m-0 text-[20px] font-bold text-ink">
              Hàng đợi Ngoại lệ Dược lâm sàng (NĐ 131 & QĐ 5631/QĐ-BYT)
            </h1>
            <p className="m-0 mt-0.5 text-[13px] text-muted">
              Cơ chế Hậu kiểm Bất đồng bộ Làn 2: Bác sĩ không bị nghẽn khi ra y lệnh, Dược sĩ thẩm định tập trung kháng sinh hạn chế, ghi đè cảnh báo và y lệnh STAT.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge tone={pendingTotal > 0 ? 'warn' : 'ok'}>
              Chờ thẩm định: {pendingTotal}
            </StatusBadge>
            <StatusBadge tone="ok">Đã hậu kiểm: {reviewedCount}</StatusBadge>
            <Button size="sm" variant="outline" disabled={loading} onClick={() => void loadQueue()}>
              <RefreshCw className={cn('size-3.5', loading && 'animate-spin')} />
              <span>Làm mới</span>
            </Button>
          </div>
        </div>

        {!canReview && (
          <div className="flex items-center justify-between gap-3 rounded-xl border border-line bg-paper px-4 py-2.5 text-[12.5px] text-ink-2">
            <span>
              Bạn đang xem ở chế độ tra cứu theo vai trò hiện tại. Để ký hậu kiểm hoặc gửi khuyến nghị chỉnh liều, hãy chuyển sang vai trò <b>Dược sĩ lâm sàng</b> trên thanh trên cùng.
            </span>
          </div>
        )}

        {/* Thanh tìm kiếm & Bộ lọc */}
        <div className="flex flex-wrap items-center gap-2.5">
          <label className="relative block min-w-[240px] flex-1">
            <span className="sr-only">Tìm phiếu ngoại lệ dược</span>
            <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted" aria-hidden />
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Tìm theo hoạt chất (Meropenem, Vancomycin…), mã ca, phòng/giường, mã phiếu…"
              className="h-9 w-full rounded-lg border border-line-2 bg-card pr-3 pl-9 text-[13.5px] text-ink outline-none focus:border-sky"
            />
          </label>

          {ticketTypes.length > 0 && (
            <select
              aria-label="Lọc theo phân loại ngoại lệ"
              value={typeFilter}
              onChange={(e) => setTypeFilter(e.target.value)}
              className="h-9 rounded-lg border border-line-2 bg-card px-2.5 text-[12.5px] font-medium text-ink outline-none focus:border-sky cursor-pointer"
            >
              <option value="ALL">Phân loại: Tất cả ({allTotal})</option>
              {ticketTypes.map(([k, count]) => (
                <option key={k} value={k}>
                  {formatTicketType(k)} ({count})
                </option>
              ))}
            </select>
          )}

          <div className="flex flex-wrap items-center gap-1.5" role="radiogroup" aria-label="Trạng thái thẩm định">
            {(
              [
                { key: 'PENDING_REVIEW', label: 'Chờ thẩm định', count: pendingTotal },
                { key: 'REVIEWED', label: 'Đã hậu kiểm', count: reviewedCount },
                { key: 'ALL', label: 'Tất cả', count: allTotal },
              ] as const
            ).map((tab) => {
              const active = statusFilter === tab.key
              return (
                <button
                  key={tab.key}
                  type="button"
                  role="radio"
                  aria-checked={active}
                  onClick={() => setStatusFilter(tab.key)}
                  className={cn(
                    'rounded-lg border px-3 py-1.5 text-[12.5px] font-medium cursor-pointer tabular-nums transition-colors',
                    active ? 'border-sky bg-sky text-white' : 'border-line bg-card text-ink-2 hover:bg-soft',
                  )}
                >
                  {tab.label}{' '}
                  <span className={cn('ml-1 opacity-80', active ? 'text-white' : 'text-muted')}>
                    {tab.count}
                  </span>
                </button>
              )
            })}
          </div>
        </div>

        {/* Danh sách phiếu ngoại lệ */}
        {error ? (
          <div className="rounded-xl border border-danger/30 bg-danger-soft p-4 text-[13.5px] text-danger flex items-center justify-between gap-3">
            <span className="inline-flex items-center gap-2 font-medium">
              <AlertCircle className="size-4 shrink-0" /> {error}
            </span>
            <Button size="sm" variant="outline" onClick={() => void loadQueue()}>
              Thử tải lại
            </Button>
          </div>
        ) : tickets === null ? (
          <div className="rounded-xl border border-line bg-card p-8 text-center text-muted text-[13.5px]">
            Đang tải hàng đợi ngoại lệ Dược lâm sàng…
          </div>
        ) : paged.length === 0 ? (
          <div className="rounded-xl border border-line bg-card p-8 text-center text-muted text-[13.5px]">
            Không có phiếu ngoại lệ nào khớp với bộ lọc hiện tại.
          </div>
        ) : (
          <div className="grid gap-2.5">
            {paged.map((t) => {
              const c = caseById.get(t.case_id)
              const primaryDx = c?.diagnoses.find((d) => d.primary) ?? c?.diagnoses[0]
              const isPending = t.status === 'PENDING_REVIEW'
              const isAdjusting = activeAdjustId === t.ticket_id
              const busy = submittingId === t.ticket_id

              return (
                <article
                  key={t.ticket_id}
                  className={cn(
                    'rounded-xl border bg-card p-4 transition-colors',
                    isPending ? 'border-line-2' : 'border-line bg-paper/70',
                  )}
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0 flex-1 grid gap-1.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <StatusBadge
                          tone={
                            t.priority === 'CRITICAL'
                              ? 'danger'
                              : t.priority === 'HIGH'
                                ? 'warn'
                                : 'info'
                          }
                        >
                          {t.priority === 'CRITICAL' ? 'Khẩn cấp' : t.priority === 'HIGH' ? 'Ưu tiên cao' : t.priority}
                        </StatusBadge>
                        <span className="rounded-md border border-line bg-soft px-2 py-0.5 text-[11.5px] font-semibold text-ink-2">
                          {formatTicketType(t.ticket_type)}
                        </span>
                        <span className="font-mono text-[11.5px] text-muted">{t.ticket_id}</span>
                        <span className="inline-flex items-center gap-1 text-[11.5px] text-muted tabular-nums">
                          <Clock className="size-3" aria-hidden /> {formatTimestamp(t.created_at)}
                        </span>
                      </div>

                      <div className="flex flex-wrap items-baseline gap-x-2.5 gap-y-1">
                        <h2 className="m-0 text-[15.5px] font-bold text-ink">{t.drug_name}</h2>
                        <span className="text-[13px] text-ink-2">{t.reason}</span>
                      </div>

                      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[12.5px] text-muted">
                        <span className="font-semibold text-ink">
                          {c ? `${c.room} ${c.bed} · ${c.label} (${c.sex}, ${c.age}t)` : `Mã ca: ${t.case_id}`}
                        </span>
                        {primaryDx && (
                          <span>
                            <code className="rounded bg-soft px-1.5 py-0.5 text-[11px] font-semibold text-ink-2">
                              {primaryDx.icd10}
                            </code>{' '}
                            {primaryDx.title.split(' (')[0]}
                          </span>
                        )}
                        {c && c.allergies.length > 0 && (
                          <span className="font-semibold text-danger">
                            Dị ứng: {c.allergies.join(', ')}
                          </span>
                        )}
                      </div>

                      {!isPending && (
                        <div className="mt-1 rounded-lg border border-ok/30 bg-ok-soft/60 px-3 py-2 text-[12.5px] text-ink">
                          <div className="flex flex-wrap items-center gap-2 font-semibold text-ok">
                            <CheckCircle2 className="size-3.5 shrink-0" />
                            <span>
                              {t.review_action === 'recommend_adjustment'
                                ? 'Đã gửi khuyến nghị chỉnh liều / đổi thuốc'
                                : 'Đã xác nhận an toàn Dược lâm sàng'}
                            </span>
                            {t.reviewed_by && (
                              <span className="font-normal text-muted">
                                · Người duyệt: {t.reviewed_by} ({formatTimestamp(t.reviewed_at)})
                              </span>
                            )}
                          </div>
                          {t.recommended_dose && (
                            <p className="m-0 mt-1 text-ink">
                              <b>Liều khuyến nghị:</b> {t.recommended_dose}
                            </p>
                          )}
                          {t.review_note && <p className="m-0 mt-0.5 text-ink-2">{t.review_note}</p>}
                        </div>
                      )}
                    </div>

                    {/* Cụm nút hành động */}
                    <div className="flex flex-wrap items-center gap-1.5 shrink-0">
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => onOpenCase(t.case_id, 'orders')}
                      >
                        <span>Mở Y lệnh ca này</span>
                        <ArrowUpRight className="size-3.5" />
                      </Button>

                      {isPending && canReview && (
                        <>
                          <Button
                            size="sm"
                            disabled={busy}
                            onClick={() => void handleConfirmSafe(t)}
                          >
                            <ShieldCheck className="size-3.5" />
                            <span>{busy && !isAdjusting ? 'Đang lưu…' : 'Xác nhận An toàn'}</span>
                          </Button>
                          <Button
                            size="sm"
                            variant="outline"
                            disabled={busy}
                            onClick={() => {
                              if (isAdjusting) {
                                setActiveAdjustId(null)
                              } else {
                                setActiveAdjustId(t.ticket_id)
                                setAdjustDose(t.recommended_dose ?? '')
                                setAdjustNote('')
                              }
                            }}
                          >
                            <FileEdit className="size-3.5" />
                            <span>Đề xuất Chỉnh liều</span>
                          </Button>
                        </>
                      )}
                    </div>
                  </div>

                  {isAdjusting && isPending && canReview && (
                    <form
                      onSubmit={(e) => void handleRecommendAdjustment(e, t)}
                      className="mt-3 grid gap-2.5 rounded-xl border border-sky/35 bg-paper p-3.5 text-[13px]"
                    >
                      <div className="grid gap-2 sm:grid-cols-2">
                        <label className="grid gap-1 font-medium text-ink">
                          <span>Liều dùng / thuốc thay thế đề xuất:</span>
                          <input
                            className="field bg-card text-ink"
                            placeholder="VD: Giảm liều Meropenem 500mg IV q12h theo eGFR…"
                            value={adjustDose}
                            onChange={(e) => setAdjustDose(e.target.value)}
                            maxLength={200}
                          />
                        </label>
                        <label className="grid gap-1 font-medium text-ink">
                          <span>Căn cứ Dược lâm sàng gửi Bác sĩ điều trị *:</span>
                          <input
                            className="field bg-card text-ink"
                            placeholder="Nhập cơ chế dược động học / QĐ 5631 / chức năng thận…"
                            value={adjustNote}
                            onChange={(e) => setAdjustNote(e.target.value)}
                            maxLength={500}
                            required
                            autoFocus
                          />
                        </label>
                      </div>
                      <div className="flex justify-end gap-2">
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          onClick={() => setActiveAdjustId(null)}
                        >
                          Hủy
                        </Button>
                        <Button type="submit" size="sm" disabled={busy || !adjustNote.trim()}>
                          {busy ? 'Đang gửi…' : 'Gửi Khuyến nghị Chỉnh liều'}
                        </Button>
                      </div>
                    </form>
                  )}
                </article>
              )
            })}

            {totalPages > 1 && (
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-line bg-paper px-4 py-2.5 text-[12.5px] text-muted tabular-nums">
                <span>
                  Hiển thị {(safePage - 1) * PAGE_SIZE + 1}–
                  {Math.min(safePage * PAGE_SIZE, filtered.length)} / {filtered.length} phiếu
                </span>
                <div className="flex items-center gap-1.5">
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={safePage <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                  >
                    Trước
                  </Button>
                  <span className="px-2 font-semibold text-ink">
                    {safePage} / {totalPages}
                  </span>
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={safePage >= totalPages}
                    onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  >
                    Sau
                  </Button>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}

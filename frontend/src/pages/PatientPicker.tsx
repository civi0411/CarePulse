// Bảng Điều Phối Khoa Phòng (Ward Census Board — chuẩn Data-Dense Clinical Table theo từng bệnh nhân).
import { AlertCircle, ChevronRight, Mic, Search } from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { Button } from '../components/ui/button'
import { StatusBadge } from '../components/ui/clinical'
import type { RoleKey } from '../lib/roles'
import { cn } from '../lib/utils'
import type { CaseListItem } from '../lib/ward'

const PAGE_SIZE = 25

type FilterKey = 'all' | 'blocked' | 'exceptions' | 'pending' | 'stable'

const FILTERS: { key: FilterKey; label: string; test: (c: CaseListItem) => boolean }[] = [
  { key: 'all', label: 'Tất cả', test: () => true },
  { key: 'blocked', label: 'Cần xử lý gấp', test: (c) => c.orders.blocked > 0 },
  { key: 'exceptions', label: 'Ngoại lệ Dược', test: (c) => Boolean(c.hasPharmacyException) },
  {
    key: 'pending',
    label: 'Chờ duyệt / Nháp',
    test: (c) => c.orders.blocked === 0 && (c.orders.warnings > 0 || c.orders.status !== 'official' || c.openRequests > 0),
  },
  {
    key: 'stable',
    label: 'Ổn định',
    test: (c) => c.orders.blocked === 0 && c.orders.warnings === 0 && c.orders.status === 'official' && c.openRequests === 0,
  },
]

const haystack = (c: CaseListItem) =>
  [c.label, c.id, c.patientId, c.room, c.bed, c.bodySystem?.primary.label_vi ?? '', ...c.allergies, ...c.diagnoses.flatMap((d) => [d.icd10, d.title])].join(' ').toLowerCase()

export function PatientPicker({
  cases,
  error,
  onRetry,
  onOpen,
  onOpenVisit,
}: {
  cases: CaseListItem[] | null
  error?: string | null
  onRetry?: () => void
  role: RoleKey
  onOpen: (cid: string) => void
  onOpenVisit?: () => void
}) {
  const [q, setQ] = useState('')
  const [f, setF] = useState<FilterKey>('all')
  const [sysFilter, setSysFilter] = useState<string>('ALL')
  const [page, setPage] = useState(1)
  const inputRef = useRef<HTMLInputElement>(null)

  const counts = useMemo(() => {
    const all = cases ?? []
    return {
      all: all.length,
      blocked: all.filter(FILTERS[1].test).length,
      exceptions: all.filter(FILTERS[2].test).length,
      pending: all.filter(FILTERS[3].test).length,
      stable: all.filter(FILTERS[4].test).length,
    }
  }, [cases])

  const bodySystems = useMemo(() => {
    const map = new Map<string, { id: string; short_vi: string; count: number }>()
    for (const c of cases ?? []) {
      const p = c.bodySystem?.primary
      if (!p) continue
      const prev = map.get(p.id)
      map.set(p.id, { id: p.id, short_vi: p.short_vi, count: (prev?.count ?? 0) + 1 })
    }
    return Array.from(map.values())
  }, [cases])

  const filtered = useMemo(() => {
    const words = q.trim().toLowerCase().split(/\s+/).filter(Boolean)
    const test = FILTERS.find((x) => x.key === f)?.test ?? FILTERS[0].test
    return (cases ?? []).filter((c) => {
      if (!test(c)) return false
      if (sysFilter !== 'ALL') {
        const pId = c.bodySystem?.primary.id
        const sIds = (c.bodySystem?.secondary ?? []).map((s) => s.id)
        if (pId !== sysFilter && !sIds.includes(sysFilter)) return false
      }
      return words.every((w) => haystack(c).includes(w))
    })
  }, [cases, q, f, sysFilter])

  useEffect(() => {
    setPage(1)
  }, [q, f, sysFilter])

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE))
  const safePage = Math.min(page, totalPages)
  const pagedList = useMemo(
    () => filtered.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE),
    [filtered, safePage],
  )

  return (
    <div className="min-h-0 flex-1 overflow-y-auto">
      <div className="mx-auto grid w-full max-w-7xl gap-4 px-4 py-5 sm:px-6">
        {/* Tóm tắt Khoa phòng & Chỉ số An toàn */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="m-0 text-[20px] font-bold text-ink">Bảng Điều phối Khoa phòng</h1>
            <p className="m-0 mt-0.5 text-[13px] text-muted tabular-nums">
              Đang theo dõi {counts.all} hồ sơ người bệnh · Ưu tiên xử lý ca có cảnh báo Đỏ hoặc chờ ký duyệt
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge tone="danger">Chặn đỏ: {counts.blocked}</StatusBadge>
            <StatusBadge tone="warn">Chờ duyệt: {counts.pending}</StatusBadge>
            <StatusBadge tone="ok">Ổn định: {counts.stable}</StatusBadge>
          </div>
        </div>

        {/* ClinLoop: lối vào phòng khám ngoại trú ghi phiếu bằng giọng nói (khối thu nhận VoiceForm) */}
        {onOpenVisit && (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-sky/30 bg-sky-soft/60 px-4 py-3">
            <div className="flex min-w-0 items-start gap-3">
              <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-sky text-white"><Mic className="size-4" /></span>
              <div className="min-w-0">
                <p className="m-0 text-[14px] font-semibold text-ink">Phòng khám Ngoại thần kinh – Cột sống · Khám bằng giọng nói</p>
                <p className="m-0 text-[12.5px] text-muted">
                  Phiếu tự ghi trong lúc khám, mỗi ô có câu nói nguồn · bác sĩ duyệt từng ô · gợi ý thuốc đi qua lưới an toàn 6 lớp trước khi hiển thị
                </p>
              </div>
            </div>
            <Button size="sm" onClick={onOpenVisit}>
              <Mic className="size-3.5" />
              <span>Bắt đầu lượt khám</span>
            </Button>
          </div>
        )}

        {/* Thanh Tìm kiếm & 4 Bộ lọc */}
        <div className="flex flex-wrap items-center gap-2.5">
          <label className="relative block min-w-[240px] flex-1">
            <span className="sr-only">Tìm người bệnh</span>
            <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted" aria-hidden />
            <input
              ref={inputRef}
              type="search"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              autoComplete="off"
              spellCheck={false}
              onKeyDown={(e) => { if (e.key === 'Enter' && filtered[0]) onOpen(filtered[0].id) }}
              placeholder="Tìm theo tên, mã ca, phòng/giường, ICD-10, dị ứng…"
              className="h-9 w-full rounded-lg border border-line-2 bg-card pr-3 pl-9 text-[13.5px] text-ink outline-none focus:border-sky"
            />
          </label>
          <div className="flex flex-wrap items-center gap-1.5" role="radiogroup" aria-label="Lọc danh sách ca bệnh">
            {bodySystems.length > 0 && (
              <select
                aria-label="Lọc theo hệ cơ quan"
                value={sysFilter}
                onChange={(e) => setSysFilter(e.target.value)}
                className="h-9 rounded-lg border border-line-2 bg-card px-2.5 text-[12.5px] font-medium text-ink outline-none focus:border-sky cursor-pointer"
              >
                <option value="ALL">Hệ cơ quan: Tất cả ({counts.all})</option>
                {bodySystems.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.short_vi} ({s.count})
                  </option>
                ))}
              </select>
            )}
            {FILTERS.map((x) => {
              const active = f === x.key
              return (
                <button
                  key={x.key}
                  type="button"
                  role="radio"
                  aria-checked={active}
                  onClick={() => setF(x.key)}
                  className={cn(
                    'rounded-lg border px-3 py-1.5 text-[12.5px] font-medium cursor-pointer tabular-nums transition-colors',
                    active
                      ? 'border-sky bg-sky text-white'
                      : 'border-line bg-card text-ink-2 hover:bg-soft',
                  )}
                >
                  {x.label} <span className={cn('ml-1 opacity-80', active ? 'text-white' : 'text-muted')}>{counts[x.key]}</span>
                </button>
              )
            })}
          </div>
        </div>

        {/* Bảng Dữ liệu Y khoa Chuẩn */}
        <div className="overflow-hidden rounded-xl border border-line bg-card">
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-[13.5px]">
              <thead>
                <tr className="border-b border-line bg-soft/70 text-[12px] font-semibold uppercase tracking-wide text-muted">
                  <th className="px-4 py-2.5 whitespace-nowrap">Phòng / Giường</th>
                  <th className="px-4 py-2.5 whitespace-nowrap">Người bệnh</th>
                  <th className="px-4 py-2.5">Chẩn đoán chính</th>
                  <th className="px-4 py-2.5">AI Phân loại · CLS & Theo dõi</th>
                  <th className="px-4 py-2.5 whitespace-nowrap">Y lệnh & An toàn</th>
                  <th className="px-4 py-2.5 text-right whitespace-nowrap">Mở</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {cases === null ? (
                  <tr>
                    <td colSpan={6} className="px-4 py-8 text-center text-muted">
                      {error ? (
                        <div className="inline-flex flex-col items-center gap-2 text-danger">
                          <span className="inline-flex items-center gap-1.5 font-medium">
                            <AlertCircle className="size-4" aria-hidden /> {error}
                          </span>
                          {onRetry && (
                            <Button size="sm" variant="outline" onClick={onRetry}>Thử tải lại</Button>
                          )}
                        </div>
                      ) : (
                        'Đang tải danh sách bệnh nhân…'
                      )}
                    </td>
                  </tr>
                ) : pagedList.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="px-4 py-8 text-center text-muted">
                      Không tìm thấy hồ sơ nào khớp bộ lọc hiện tại.
                    </td>
                  </tr>
                ) : (
                  pagedList.map((c) => {
                    const dx = c.diagnoses.find((d) => d.primary) ?? c.diagnoses[0]
                    const isBlocked = c.orders.blocked > 0
                    const hasWarn = c.orders.warnings > 0
                    const isOfficial = c.orders.status === 'official'

                    return (
                      <tr
                        key={c.id}
                        onClick={() => onOpen(c.id)}
                        className="cursor-pointer transition-colors hover:bg-soft/60"
                      >
                        <td className="px-4 py-3 whitespace-nowrap font-mono text-[12.5px] font-semibold text-ink tabular-nums">
                          {c.room} · {c.bed}
                          {c.dischargedAt && (
                            <span className="ml-1.5 rounded bg-soft px-1.5 py-0.5 font-sans text-[10.5px] font-medium text-muted">
                              Ra viện
                            </span>
                          )}
                        </td>
                        <td className="px-4 py-3 whitespace-nowrap">
                          <div className="font-semibold text-ink">{c.label}</div>
                          <div className="text-[12px] text-muted tabular-nums">
                            {c.sex}, {c.age}t · Ngày {c.treatmentDay} · <span className="font-mono">{c.patientId}</span>
                          </div>
                        </td>
                        <td className="px-4 py-3 max-w-[260px]">
                          {dx ? (
                            <div className="truncate text-ink" title={`${dx.icd10} · ${dx.title}`}>
                              <span className="mr-1.5 rounded bg-soft px-1.5 py-0.5 font-mono text-[11px] font-semibold text-ink-2">
                                {dx.icd10}
                              </span>
                              {dx.title.split(' (')[0]}
                            </div>
                          ) : (
                            <span className="text-muted">Chưa ghi nhận</span>
                          )}
                          {c.allergies.length > 0 && (
                            <div className="mt-1 flex items-center gap-1 text-[11.5px] font-semibold text-danger">
                              <AlertCircle className="size-3 shrink-0" /> Dị ứng: {c.allergies.join(', ')}
                            </div>
                          )}
                        </td>
                        <td className="px-4 py-3 max-w-[280px]">
                          <div className="flex flex-wrap items-center gap-1">
                            <StatusBadge tone={c.aiLevel === 'critical' ? 'danger' : c.aiLevel === 'watch' ? 'warn' : 'ok'}>
                              {c.aiLevel === 'critical' ? 'Xử lý gấp' : c.aiLevel === 'watch' ? 'Theo dõi' : 'Ổn định'}
                            </StatusBadge>
                            {(c.triageAlerts ?? []).slice(0, 2).map((t) => (
                              <span key={t} className="rounded bg-soft px-1.5 py-0.5 text-[11.5px] font-medium text-ink-2 tabular-nums">
                                {t}
                              </span>
                            ))}
                            {(!c.triageAlerts || c.triageAlerts.length === 0) && (
                              <span className="text-[12px] text-muted">CLS bình thường</span>
                            )}
                          </div>
                        </td>
                        <td className="px-4 py-3 whitespace-nowrap">
                          <div className="flex flex-wrap items-center gap-1.5">
                            {isBlocked ? (
                              <StatusBadge tone="danger">Chặn {c.orders.blocked}</StatusBadge>
                            ) : hasWarn ? (
                              <StatusBadge tone="warn">Lưu ý {c.orders.warnings}</StatusBadge>
                            ) : isOfficial ? (
                              <StatusBadge tone="ok">Chính thức</StatusBadge>
                            ) : (
                              <StatusBadge tone="info">Bản nháp</StatusBadge>
                            )}
                            {c.orders.lines > 0 && (
                              <span className="text-[12px] text-muted tabular-nums">
                                {c.orders.fullyConfirmed}/{c.orders.lines} dòng
                              </span>
                            )}
                            {c.openRequests > 0 && (
                              <StatusBadge tone="warn">ĐD đề nghị {c.openRequests}</StatusBadge>
                            )}
                          </div>
                        </td>
                        <td className="px-4 py-3 text-right whitespace-nowrap">
                          <span className="inline-flex items-center gap-1 text-[13px] font-semibold text-sky-ink">
                            Mở hồ sơ <ChevronRight className="size-4" />
                          </span>
                        </td>
                      </tr>
                    )
                  })
                )}
              </tbody>
            </table>
          </div>

          {totalPages > 1 && (
            <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line bg-paper px-4 py-2.5 text-[12.5px] text-muted tabular-nums">
              <span>
                Hiển thị {(safePage - 1) * PAGE_SIZE + 1}–{Math.min(safePage * PAGE_SIZE, filtered.length)} / {filtered.length} ca
              </span>
              <div className="flex items-center gap-1.5">
                <Button size="sm" variant="outline" disabled={safePage <= 1} onClick={() => setPage((p) => Math.max(1, p - 1))}>
                  Trước
                </Button>
                <span className="px-2 font-semibold text-ink">
                  {safePage} / {totalPages}
                </span>
                <Button size="sm" variant="outline" disabled={safePage >= totalPages} onClick={() => setPage((p) => Math.min(totalPages, p + 1))}>
                  Sau
                </Button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

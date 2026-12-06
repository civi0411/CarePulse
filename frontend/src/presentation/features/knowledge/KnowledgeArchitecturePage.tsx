import {
  AlertCircle,
  ArrowRight,
  Database,
  FolderGit2,
  Layers,
  Network,
  RefreshCw,
  Search,
  ShieldCheck,
} from 'lucide-react'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { Button } from '../../../components/ui/button'
import { StatusBadge } from '../../../components/ui/clinical'
import {
  knowledgeGraphGateway,
  type KGNodeDetail,
  type KGNodeSummary,
  type KGStats,
  type SystemArchitectureStatus,
} from '../../../infrastructure/gateways/knowledgeGraphGateway'
import { cn } from '../../../lib/utils'

type SubView = 'explorer' | 'architecture'

const FEATURED_NODE_TYPES: { key: string; label: string }[] = [
  { key: 'ALL', label: 'Tất cả thực thể' },
  { key: 'Condition', label: 'Bệnh lý ICD-10' },
  { key: 'Drug', label: 'Hoạt chất ATC' },
  { key: 'LabTest', label: 'Xét nghiệm LOINC' },
  { key: 'Symptom', label: 'Triệu chứng' },
  { key: 'NANDADiagnosis', label: 'Chẩn đoán NANDA' },
  { key: 'ImagingFinding', label: 'Chẩn đoán hình ảnh' },
  { key: 'SyndromeArchetype', label: 'Hội chứng lâm sàng' },
  { key: 'GuidelineSource', label: 'Nguồn Phác đồ BYT' },
]

const FOUR_PILLARS = [
  {
    id: 'P1',
    title: '1. DATA — Dữ liệu Vận hành Bệnh viện',
    path: 'data/ (patients.db, thin_ai_state.db, ddinter.sqlite, qdrant_local/)',
    policy: 'Runtime SQLite & Vector · Tách khỏi Git (chỉ giữ DDL & seed chuẩn)',
    summary:
      'Lưu trữ 111 hồ sơ nội trú/ngoại trú, sinh hiệu, xét nghiệm, y lệnh, nhật ký sự kiện bất biến (Append-Only Event Store), tra cứu DDInter mở rộng và chỉ mục Qdrant Hybrid RAG.',
  },
  {
    id: 'P2',
    title: '2. KNOWLEDGE — Đồ thị Tri thức Y khoa Chuẩn hóa',
    path: 'knowledge/ (< 2 MB YAML / CSV / JSON · 100% kiểm soát phiên bản Git)',
    policy: 'Nguồn sự thật DUY NHẤT cho Knowledge Graph & Phanh An toàn Tiền định',
    summary:
      'Độc lập hoàn toàn với dữ liệu người bệnh. Gồm shared_standards/ (ICD-10, LOINC, 3 lớp rào liên cơ quan), doctor/ (Disease Cards J18.9, M51.1, M54.5…), pharmacist/ (255 cặp QĐ 5948, chỉnh liều thận QĐ 2147, tương kỵ Y-site, BHYT TT 37/2024) và nurse/ (NANDA-NIC-NOC, SOP CP03).',
  },
  {
    id: 'P3',
    title: '3. AI CORE — Kiến trúc Lâm sàng Hai Làn & Không Mock',
    path: 'core/ & capabilities/speech/',
    policy: 'Deterministic Safety Grid chặn cứng trước · LLM chỉ tổng hợp có nguồn',
    summary:
      'Làn 1 Tiền định (< 50 ms) chạy SafetyGrid 6 lớp, CURB-65/NEWS2/qSOFA và InitialOrdersBuilder trực tiếp trên Knowledge Graph; Làn 2 (Zero-PHI Airlock + Hybrid RAG + Speech Intake) bóc tách có câu nói nguồn và hậu kiểm NĐ 131.',
  },
  {
    id: 'P4',
    title: '4. BENCHMARKS & EVALS — Kiểm định Độc lập Ngoại tuyến',
    path: 'datasets/benchmarks/ & evals/datasets/',
    policy: 'Cô lập hoàn toàn · Tuyệt đối không nạp vào đồ thị vận hành lâm sàng',
    summary:
      'Chứa bộ dữ liệu đối chiếu học thuật (WHO ICD-10 full, DDXPlus, Golden QA Dược & Điều dưỡng) phục vụ kiểm thử hồi quy và đánh giá độ trung thực trích dẫn.',
  },
]

const HIDDEN_ATTR_KEYS = new Set(['node_type', 'label'])

function renderAttrValue(val: unknown): string {
  if (val === null || val === undefined || val === '') return ''
  if (typeof val === 'boolean') return val ? 'Có' : 'Không'
  if (Array.isArray(val)) return val.map((x) => String(x)).join(', ')
  if (typeof val === 'object') return JSON.stringify(val)
  return String(val)
}

export function KnowledgeArchitecturePage() {
  const [subView, setSubView] = useState<SubView>('explorer')
  const [stats, setStats] = useState<KGStats | null>(null)
  const [arch, setArch] = useState<SystemArchitectureStatus | null>(null)
  const [nodes, setNodes] = useState<KGNodeSummary[]>([])
  const [selectedId, setSelectedId] = useState<string>('J18.9')
  const [detail, setDetail] = useState<KGNodeDetail | null>(null)

  const [query, setQuery] = useState<string>('')
  const [nodeType, setNodeType] = useState<string>('Condition')
  const [loadingList, setLoadingList] = useState<boolean>(false)
  const [loadingDetail, setLoadingDetail] = useState<boolean>(false)
  const [error, setError] = useState<string | null>(null)

  const loadOverview = useCallback(async () => {
    setError(null)
    try {
      const [st, ar] = await Promise.all([
        knowledgeGraphGateway.stats(),
        knowledgeGraphGateway.systemArchitecture(),
      ])
      setStats(st)
      setArch(ar)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Không tải được dữ liệu Knowledge Graph')
    }
  }, [])

  useEffect(() => {
    void loadOverview()
  }, [loadOverview])

  useEffect(() => {
    let alive = true
    const timer = setTimeout(() => {
      setLoadingList(true)
      knowledgeGraphGateway
        .searchNodes(query, nodeType, 40)
        .then((res) => {
          if (!alive) return
          setNodes(res.nodes)
          if (res.nodes.length > 0 && !res.nodes.some((n) => n.id === selectedId)) {
            setSelectedId(res.nodes[0].id)
          }
        })
        .catch((e) => {
          if (!alive) return
          setError(e instanceof Error ? e.message : 'Không tìm kiếm được thực thể')
        })
        .finally(() => {
          if (alive) setLoadingList(false)
        })
    }, 180)
    return () => {
      alive = false
      clearTimeout(timer)
    }
  }, [query, nodeType])

  useEffect(() => {
    if (!selectedId) return
    let alive = true
    setLoadingDetail(true)
    knowledgeGraphGateway
      .nodeDetail(selectedId)
      .then((d) => {
        if (!alive) return
        setDetail(d)
      })
      .catch(() => {
        if (!alive) return
        setDetail(null)
      })
      .finally(() => {
        if (alive) setLoadingDetail(false)
      })
    return () => {
      alive = false
    }
  }, [selectedId])

  const jumpToNode = (id: string) => {
    setSelectedId(id)
    setSubView('explorer')
  }

  const visibleAttributes = useMemo(() => {
    if (!detail?.attributes) return []
    return Object.entries(detail.attributes)
      .filter(([k, v]) => !HIDDEN_ATTR_KEYS.has(k) && renderAttrValue(v) !== '')
      .slice(0, 24)
  }, [detail])

  return (
    <div className="min-h-0 flex-1 overflow-y-auto">
      <div className="mx-auto grid w-full max-w-7xl gap-4 px-4 py-5 sm:px-6">
        {/* Tiêu đề & Chuyển chế độ */}
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h1 className="m-0 text-[20px] font-bold text-ink">
              Đồ thị Tri thức Y khoa & Bản đồ Phân tầng Dữ liệu
            </h1>
            <p className="m-0 mt-0.5 text-[13px] text-muted">
              Tra cứu trực tiếp thực thể và luật an toàn đang nạp trong bộ nhớ từ <code className="text-ink-2">knowledge/</code>, tách bạch hoàn toàn khỏi cơ sở dữ liệu vận hành <code className="text-ink-2">data/</code>.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex rounded-xl border border-line bg-paper p-1" role="tablist">
              <button
                type="button"
                role="tab"
                aria-selected={subView === 'explorer'}
                onClick={() => setSubView('explorer')}
                className={cn(
                  'inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-[12.5px] font-semibold cursor-pointer transition-colors',
                  subView === 'explorer' ? 'bg-card text-ink shadow-xs' : 'text-muted hover:text-ink',
                )}
              >
                <Network className="size-3.5 text-sky" />
                <span>Tra cứu Đồ thị Tri thức (Live KG)</span>
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={subView === 'architecture'}
                onClick={() => setSubView('architecture')}
                className={cn(
                  'inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-[12.5px] font-semibold cursor-pointer transition-colors',
                  subView === 'architecture' ? 'bg-card text-ink shadow-xs' : 'text-muted hover:text-ink',
                )}
              >
                <Layers className="size-3.5 text-ok" />
                <span>Bản đồ 4 Trụ cột Data vs KG</span>
              </button>
            </div>

            <Button size="sm" variant="outline" onClick={() => void loadOverview()}>
              <RefreshCw className="size-3.5" />
              <span>Đồng bộ</span>
            </Button>
          </div>
        </div>

        {/* Dải chỉ số thực tế từ Knowledge Graph */}
        {stats && (
          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-5">
            <div className="rounded-xl border border-line bg-card px-3.5 py-2.5">
              <div className="text-[11.5px] font-medium text-muted">Tổng thực thể chuẩn</div>
              <div className="mt-0.5 text-[19px] font-bold text-ink tabular-nums">
                {stats.total_nodes.toLocaleString('vi-VN')}
              </div>
            </div>
            <div className="rounded-xl border border-line bg-card px-3.5 py-2.5">
              <div className="text-[11.5px] font-medium text-muted">Liên kết lâm sàng</div>
              <div className="mt-0.5 text-[19px] font-bold text-sky-ink tabular-nums">
                {stats.total_edges.toLocaleString('vi-VN')}
              </div>
            </div>
            <div className="rounded-xl border border-line bg-card px-3.5 py-2.5">
              <div className="text-[11.5px] font-medium text-muted">Cặp CCĐ QĐ 5948/BYT</div>
              <div className="mt-0.5 text-[19px] font-bold text-danger tabular-nums">
                {(stats.edge_relations?.BYT_5948_CONTRAINDICATED ?? 0).toLocaleString('vi-VN')}
              </div>
            </div>
            <div className="rounded-xl border border-line bg-card px-3.5 py-2.5">
              <div className="text-[11.5px] font-medium text-muted">Hoạt chất Dược ATC</div>
              <div className="mt-0.5 text-[19px] font-bold text-ink tabular-nums">
                {(stats.node_types?.Drug ?? 0).toLocaleString('vi-VN')}
              </div>
            </div>
            <div className="rounded-xl border border-line bg-card px-3.5 py-2.5">
              <div className="text-[11.5px] font-medium text-muted">Bệnh lý & Phác đồ ICD-10</div>
              <div className="mt-0.5 text-[19px] font-bold text-ok tabular-nums">
                {(stats.node_types?.Condition ?? 0).toLocaleString('vi-VN')}
              </div>
            </div>
          </div>
        )}

        {error && (
          <div className="rounded-xl border border-danger/30 bg-danger-soft px-4 py-3 text-[13px] text-danger flex items-center gap-2">
            <AlertCircle className="size-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {subView === 'explorer' ? (
          <div className="grid gap-3.5">
            {/* Thanh tìm kiếm + Chip loại thực thể */}
            <div className="grid gap-2.5 rounded-xl border border-line bg-card p-3.5">
              <div className="flex flex-wrap items-center gap-2.5">
                <label className="relative block min-w-[240px] flex-1">
                  <span className="sr-only">Tìm thực thể trong Knowledge Graph</span>
                  <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted" aria-hidden />
                  <input
                    type="search"
                    value={query}
                    onChange={(e) => {
                      setQuery(e.target.value)
                      if (e.target.value.trim() && nodeType !== 'ALL') setNodeType('ALL')
                    }}
                    placeholder="Tìm mã ICD-10 (J18.9, M51.1, M54.5), hoạt chất (warfarin, metformin, vancomycin), LOINC, NANDA…"
                    className="h-9 w-full rounded-lg border border-line-2 bg-paper pr-3 pl-9 text-[13.5px] text-ink outline-none focus:border-sky"
                  />
                </label>
                <div className="flex flex-wrap items-center gap-1.5 text-[12px] text-muted">
                  <span>Ví dụ nhanh:</span>
                  {['J18.9', 'M51.1', 'M54.5', 'warfarin', 'metformin', '00007'].map((sample) => (
                    <button
                      key={sample}
                      type="button"
                      onClick={() => {
                        setNodeType('ALL')
                        setQuery(sample)
                        setSelectedId(sample)
                      }}
                      className="rounded-md border border-line bg-paper px-2 py-0.5 font-mono text-[11.5px] text-ink-2 hover:border-sky hover:text-sky-ink cursor-pointer"
                    >
                      {sample}
                    </button>
                  ))}
                </div>
              </div>

              <div className="flex flex-wrap gap-1.5" role="radiogroup" aria-label="Loại thực thể tri thức">
                {FEATURED_NODE_TYPES.map((nt) => {
                  const active = nodeType === nt.key
                  const count =
                    nt.key === 'ALL' ? stats?.total_nodes : stats?.node_types?.[nt.key]
                  return (
                    <button
                      key={nt.key}
                      type="button"
                      role="radio"
                      aria-checked={active}
                      onClick={() => setNodeType(nt.key)}
                      className={cn(
                        'rounded-lg border px-2.5 py-1 text-[12px] font-medium cursor-pointer tabular-nums transition-colors',
                        active
                          ? 'border-sky bg-sky text-white'
                          : 'border-line bg-paper text-ink-2 hover:bg-soft',
                      )}
                    >
                      {nt.label}
                      {count !== undefined && (
                        <span className={cn('ml-1 opacity-75', active ? 'text-white' : 'text-muted')}>
                          ({count})
                        </span>
                      )}
                    </button>
                  )
                })}
              </div>
            </div>

            {/* Khung Master - Detail */}
            <div className="grid gap-3.5 lg:grid-cols-[340px_1fr]">
              {/* Cột trái: Danh sách thực thể */}
              <section className="rounded-xl border border-line bg-card overflow-hidden flex flex-col max-h-[640px]">
                <div className="flex items-center justify-between border-b border-line bg-paper px-3.5 py-2.5 text-[12px] font-semibold text-muted">
                  <span>Thực thể khớp ({nodes.length})</span>
                  {loadingList && <span>Đang tìm…</span>}
                </div>
                <ul className="m-0 flex-1 list-none divide-y divide-line overflow-y-auto p-0">
                  {nodes.length === 0 && !loadingList ? (
                    <li className="p-6 text-center text-[13px] text-muted">
                      Không tìm thấy thực thể khớp từ khóa.
                    </li>
                  ) : (
                    nodes.map((n) => {
                      const active = n.id === selectedId
                      return (
                        <li key={n.id}>
                          <button
                            type="button"
                            onClick={() => setSelectedId(n.id)}
                            className={cn(
                              'w-full px-3.5 py-2.5 text-left transition-colors cursor-pointer flex items-start justify-between gap-2',
                              active ? 'bg-sky-soft/70' : 'hover:bg-soft/60',
                            )}
                          >
                            <div className="min-w-0">
                              <div className="flex items-center gap-1.5">
                                <span
                                  className="size-2 shrink-0 rounded-full"
                                  style={{ backgroundColor: n.color ?? 'var(--sky)' }}
                                  aria-hidden
                                />
                                <code className="text-[12px] font-bold text-ink truncate">
                                  {n.id}
                                </code>
                              </div>
                              <div className="mt-0.5 text-[13px] font-medium text-ink truncate">
                                {n.label}
                              </div>
                              <div className="text-[11.5px] text-muted">
                                {n.type_label_vi ?? n.node_type}
                              </div>
                            </div>
                            {n.degree !== undefined && (
                              <span className="shrink-0 rounded-full bg-soft px-2 py-0.5 text-[11px] font-mono text-muted tabular-nums">
                                {n.degree} cạnh
                              </span>
                            )}
                          </button>
                        </li>
                      )
                    })
                  )}
                </ul>
              </section>

              {/* Cột phải: Chi tiết Node & Các cạnh quan hệ */}
              <section className="rounded-xl border border-line bg-card p-4 sm:p-5 min-h-[420px]">
                {loadingDetail && !detail ? (
                  <p className="note m-0">Đang tải chi tiết thực thể…</p>
                ) : !detail ? (
                  <p className="note m-0">Chọn một thực thể bên trái để xem thuộc tính và liên kết lâm sàng.</p>
                ) : (
                  <div className="grid gap-4">
                    <div className="flex flex-wrap items-start justify-between gap-2 border-b border-line pb-3">
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="rounded-md bg-soft px-2 py-0.5 font-mono text-[12.5px] font-bold text-ink">
                            {detail.id}
                          </span>
                          <StatusBadge tone="info">
                            {detail.type_label_vi ?? detail.node_type}
                          </StatusBadge>
                          {typeof detail.attributes?.coverage_tier === 'string' && (
                            <StatusBadge tone="ok">
                              {String(detail.attributes.coverage_tier)}
                            </StatusBadge>
                          )}
                          {typeof detail.attributes?.guideline_source_id === 'string' && (
                            <span className="font-mono text-[11.5px] text-muted">
                              Nguồn: {String(detail.attributes.guideline_source_id)}
                            </span>
                          )}
                        </div>
                        <h2 className="m-0 mt-1.5 text-[18px] font-bold text-ink">{detail.label}</h2>
                        {typeof detail.attributes?.card_path === 'string' && (
                          <p className="m-0 mt-0.5 font-mono text-[11.5px] text-muted">
                            Tệp nguồn chuẩn hóa: {String(detail.attributes.card_path)}
                          </p>
                        )}
                      </div>

                      <div className="flex items-center gap-2 text-[12px] text-muted tabular-nums">
                        <span>Đi ra: <b className="text-ink">{detail.outgoing_edges.length}</b></span>
                        <span>·</span>
                        <span>Đi vào: <b className="text-ink">{detail.incoming_edges.length}</b></span>
                      </div>
                    </div>

                    {/* Thuộc tính chuẩn hóa */}
                    {visibleAttributes.length > 0 && (
                      <div>
                        <h3 className="m-0 mb-2 text-[12px] font-bold uppercase tracking-wide text-muted">
                          Thuộc tính Chuẩn hóa trong Knowledge Graph
                        </h3>
                        <dl className="m-0 grid gap-2 sm:grid-cols-2">
                          {visibleAttributes.map(([k, v]) => (
                            <div
                              key={k}
                              className="rounded-lg border border-line bg-paper px-3 py-2 text-[12.5px]"
                            >
                              <dt className="font-mono text-[11px] text-muted">{k}</dt>
                              <dd className="m-0 mt-0.5 font-medium text-ink break-words">
                                {renderAttrValue(v)}
                              </dd>
                            </div>
                          ))}
                        </dl>
                      </div>
                    )}

                    {/* Liên kết đi ra */}
                    {detail.outgoing_edges.length > 0 && (
                      <div>
                        <h3 className="m-0 mb-2 text-[12px] font-bold uppercase tracking-wide text-muted">
                          Quan hệ Lâm sàng Đi ra ({detail.outgoing_edges.length})
                        </h3>
                        <ul className="m-0 grid list-none gap-1.5 p-0 max-h-[280px] overflow-y-auto pr-1">
                          {detail.outgoing_edges.slice(0, 60).map((e, idx) => {
                            const quote =
                              (e.attributes?.exact_quote as string | undefined) ||
                              (e.attributes?.adult_message as string | undefined) ||
                              (e.attributes?.dose_guidance as string | undefined) ||
                              (e.attributes?.message as string | undefined)
                            return (
                              <li
                                key={`${e.relation}-${e.target}-${idx}`}
                                className="rounded-lg border border-line bg-paper px-3 py-2 text-[12.5px]"
                              >
                                <div className="flex flex-wrap items-center justify-between gap-2">
                                  <div className="flex flex-wrap items-center gap-1.5">
                                    <span className="rounded bg-sky-soft px-1.5 py-0.5 font-mono text-[11px] font-semibold text-sky-ink">
                                      {e.relation_vi ?? e.relation}
                                    </span>
                                    <ArrowRight className="size-3.5 text-muted" aria-hidden />
                                    <button
                                      type="button"
                                      onClick={() => jumpToNode(e.target)}
                                      className="font-semibold text-ink hover:text-sky-ink hover:underline cursor-pointer text-left"
                                    >
                                      {e.target_label ?? e.target}{' '}
                                      <span className="font-mono text-[11px] text-muted">
                                        ({e.target})
                                      </span>
                                    </button>
                                  </div>
                                  {e.target_type && (
                                    <span className="text-[11px] text-muted">{e.target_type}</span>
                                  )}
                                </div>
                                {quote && (
                                  <p className="m-0 mt-1 text-[12px] text-ink-2 leading-snug">
                                    {quote}
                                  </p>
                                )}
                              </li>
                            )
                          })}
                        </ul>
                      </div>
                    )}

                    {/* Liên kết đi vào */}
                    {detail.incoming_edges.length > 0 && (
                      <div>
                        <h3 className="m-0 mb-2 text-[12px] font-bold uppercase tracking-wide text-muted">
                          Quan hệ Lâm sàng Đi vào ({detail.incoming_edges.length})
                        </h3>
                        <ul className="m-0 grid list-none gap-1.5 p-0 max-h-[220px] overflow-y-auto pr-1">
                          {detail.incoming_edges.slice(0, 40).map((e, idx) => (
                            <li
                              key={`${e.relation}-${e.source}-${idx}`}
                              className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-line bg-paper px-3 py-2 text-[12.5px]"
                            >
                              <div className="flex flex-wrap items-center gap-1.5">
                                <button
                                  type="button"
                                  onClick={() => jumpToNode(e.source)}
                                  className="font-semibold text-ink hover:text-sky-ink hover:underline cursor-pointer text-left"
                                >
                                  {e.source_label ?? e.source}{' '}
                                  <span className="font-mono text-[11px] text-muted">
                                    ({e.source})
                                  </span>
                                </button>
                                <ArrowRight className="size-3.5 text-muted" aria-hidden />
                                <span className="rounded bg-soft px-1.5 py-0.5 font-mono text-[11px] font-semibold text-ink-2">
                                  {e.relation_vi ?? e.relation}
                                </span>
                              </div>
                              {e.source_type && (
                                <span className="text-[11px] text-muted">{e.source_type}</span>
                              )}
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </div>
                )}
              </section>
            </div>
          </div>
        ) : (
          <div className="grid gap-4">
            {/* Bản đồ 4 Trụ Cột DATA vs KG */}
            <section className="grid gap-3 sm:grid-cols-2">
              {FOUR_PILLARS.map((p) => (
                <article key={p.id} className="rounded-xl border border-line bg-card p-4 grid gap-2">
                  <div className="flex items-center justify-between gap-2">
                    <h2 className="m-0 text-[15px] font-bold text-ink flex items-center gap-2">
                      {p.id === 'P1' ? (
                        <Database className="size-4 text-sky shrink-0" />
                      ) : p.id === 'P2' ? (
                        <FolderGit2 className="size-4 text-ok shrink-0" />
                      ) : (
                        <ShieldCheck className="size-4 text-sky shrink-0" />
                      )}
                      <span>{p.title}</span>
                    </h2>
                  </div>
                  <div className="rounded-lg bg-paper border border-line px-2.5 py-1.5 font-mono text-[11.5px] text-ink-2">
                    {p.path}
                  </div>
                  <div className="text-[12px] font-semibold text-sky-ink">{p.policy}</div>
                  <p className="m-0 text-[13px] text-ink-2 leading-relaxed">{p.summary}</p>
                </article>
              ))}
            </section>

            {/* Trạng thái 6 Mặt phẳng & 6 Lớp An toàn từ Backend */}
            {arch && (
              <div className="grid gap-3.5 lg:grid-cols-2">
                <section className="rounded-xl border border-line bg-card p-4">
                  <h3 className="m-0 text-[15px] font-bold text-ink">
                    6 Mặt phẳng Kiến trúc Đang Vận hành
                  </h3>
                  <p className="m-0 mt-1 text-[12.5px] text-muted">{arch.operating_model}</p>
                  <ol className="m-0 mt-3 grid list-none gap-2 p-0">
                    {arch.planes.map((pl) => (
                      <li
                        key={pl}
                        className="rounded-lg border border-line bg-paper px-3 py-2 text-[13px] font-medium text-ink"
                      >
                        {pl}
                      </li>
                    ))}
                  </ol>
                </section>

                <section className="rounded-xl border border-line bg-card p-4 grid gap-3">
                  <div>
                    <h3 className="m-0 text-[15px] font-bold text-ink">
                      Lưới Phanh An toàn Dược Tiền định 6 Lớp
                    </h3>
                    <ul className="m-0 mt-2 grid list-none gap-1.5 p-0">
                      {arch.special_clinical_supports.safety_grid_6_layers.map((layer) => (
                        <li
                          key={layer}
                          className="flex items-start gap-2 rounded-lg border border-line bg-paper px-3 py-2 text-[12.5px] text-ink"
                        >
                          <ShieldCheck className="mt-0.5 size-3.5 shrink-0 text-ok" />
                          <span>{layer}</span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  <div>
                    <h4 className="m-0 text-[12.5px] font-bold uppercase tracking-wide text-muted">
                      Nhóm Bệnh nhân Đặc thù Được Bảo vệ Tự động
                    </h4>
                    <div className="mt-1.5 flex flex-wrap gap-1.5">
                      {arch.special_clinical_supports.special_populations.map((sp) => (
                        <span
                          key={sp}
                          className="rounded-md border border-line bg-soft px-2.5 py-1 text-[12px] text-ink-2"
                        >
                          {sp}
                        </span>
                      ))}
                    </div>
                  </div>
                </section>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}

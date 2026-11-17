import {
  Activity,
  AlertTriangle,
  Eye,
  Network,
  RefreshCw,
  Search,
  X,
  ZoomIn,
  ZoomOut,
} from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import {
  clinicalApi,
  type KgNode,
  type KgStatsResult,
  type KgSubgraphResult,
} from '../../api/client'
import type { Encounter, Patient } from '../../types/clinical'

interface Props {
  isOpen: boolean
  onClose: () => void
  patient?: Patient
  encounter?: Encounter
  initialFocusNode?: string
}

export function KnowledgeGraphModal({
  isOpen,
  onClose,
  patient,
  encounter,
  initialFocusNode = 'J18.9',
}: Props) {
  const [activeTab, setActiveTab] = useState<'patient' | 'explorer'>('patient')
  const [stats, setStats] = useState<KgStatsResult | null>(null)
  const [subgraph, setSubgraph] = useState<KgSubgraphResult | null>(null)
  const [loading, setLoading] = useState(false)
  const [selectedNode, setSelectedNode] = useState<KgNode | null>(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [typeFilter, setTypeFilter] = useState<string>('ALL')
  const [focusNodeId, setFocusNodeId] = useState<string>(initialFocusNode)
  const [zoomLevel, setZoomLevel] = useState(1)

  // Tải thống kê KG
  useEffect(() => {
    if (!isOpen) return
    clinicalApi
      .getKgStats()
      .then(setStats)
      .catch((err) => console.error('Lỗi tải thống kê KG:', err))
  }, [isOpen])

  // Tải dữ liệu đồ thị theo Tab
  useEffect(() => {
    if (!isOpen) return
    setLoading(true)

    if (activeTab === 'patient' && encounter) {
      // Đồ thị cá thể hóa ca bệnh
      const symptoms = encounter.intake.symptoms.map((s) => s.label)
      const activeMeds = patient?.currentMedications || []
      const currentIcd = encounter.diagnosis.primaryDiagnosis?.icd10 || 'J18.9'

      clinicalApi
        .getPatientKgSubgraph({
          symptoms,
          condition_icd: currentIcd,
          active_meds: activeMeds,
          proposed_drug: 'Levofloxacin',
        })
        .then((res) => {
          setSubgraph(res)
          const defaultNode = res.nodes.find((n) => n.id === currentIcd) || res.nodes[0]
          setSelectedNode(defaultNode || null)
        })
        .catch((err) => console.error('Lỗi tải patient subgraph:', err))
        .finally(() => setLoading(false))
    } else {
      // Đồ thị khám phá quanh focusNodeId
      clinicalApi
        .getKgSubgraph(focusNodeId, 1, 35)
        .then((res) => {
          setSubgraph(res)
          const focusNode = res.nodes.find((n) => n.id === focusNodeId) || res.nodes[0]
          setSelectedNode(focusNode || null)
        })
        .catch((err) => console.error('Lỗi tải explorer subgraph:', err))
        .finally(() => setLoading(false))
    }
  }, [isOpen, activeTab, focusNodeId, encounter, patient])

  // Tính toán vị trí các nodes dạng vòng tròn hướng tâm (Radial Layout)
  const nodeLayout = useMemo(() => {
    const positions: Record<string, { x: number; y: number }> = {}
    if (!subgraph || subgraph.nodes.length === 0) return positions

    const centerX = 360
    const centerY = 270

    // Đặt focus node ở trung tâm
    const centerNode = subgraph.nodes.find((n) => n.is_focus || n.id === focusNodeId) || subgraph.nodes[0]
    positions[centerNode.id] = { x: centerX, y: centerY }

    const others = subgraph.nodes.filter((n) => n.id !== centerNode.id)
    const totalOthers = others.length
    if (totalOthers === 0) return positions

    others.forEach((node, index) => {
      const angle = (index / totalOthers) * 2 * Math.PI
      let radius = 180
      if (['Symptom', 'Evidence'].includes(node.node_type)) radius = 130
      else if (['Condition', 'DrugClass'].includes(node.node_type)) radius = 190
      else if (['LabTest', 'Drug'].includes(node.node_type)) radius = 230
      else if (['NursingProtocol', 'HourlyTask'].includes(node.node_type)) radius = 260

      positions[node.id] = {
        x: centerX + radius * Math.cos(angle),
        y: centerY + radius * Math.sin(angle),
      }
    })

    return positions
  }, [subgraph, focusNodeId])

  if (!isOpen) return null

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-xs p-4 animate-in fade-in duration-150">
      <div className="flex h-[90vh] w-[95vw] max-w-[1300px] flex-col rounded-xl border border-line-strong bg-surface shadow-2xl overflow-hidden text-ink">
        {/* Modal Header */}
        <div className="flex items-center justify-between border-b border-line bg-surface px-6 py-3.5 shrink-0">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-600 text-white shadow-xs">
              <Network className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-[16px] font-bold tracking-tight text-ink">
                  Clinical Knowledge Graph Explorer
                </h2>
                <span className="rounded-full bg-indigo-50 dark:bg-indigo-950/60 border border-indigo-200 dark:border-indigo-800 px-2 py-0.5 text-[11px] font-semibold text-indigo-700 dark:text-indigo-300">
                  Chuẩn Bộ Y tế 2026
                </span>
                <span className="rounded-full bg-emerald-50 dark:bg-emerald-950/60 border border-emerald-200 dark:border-emerald-800 px-2 py-0.5 text-[11px] font-mono font-medium text-emerald-700 dark:text-emerald-300">
                  {stats ? `${stats.total_nodes} Nodes • ${stats.total_edges} Cạnh` : '479 Nodes • 508 Cạnh'}
                </span>
              </div>
              <p className="text-[12px] text-ink-2">
                Đồ thị tri thức tất định liên kết Bệnh lý (ICD-10), Triệu chứng, Ngưỡng xét nghiệm (LOINC), Tương tác thuốc (DDI) & Điều dưỡng (CP03)
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {/* Tab switchers */}
            <div className="flex rounded-lg border border-line bg-sunken p-0.5 text-[12px] font-medium">
              <button
                type="button"
                onClick={() => setActiveTab('patient')}
                className={`flex items-center gap-1.5 rounded-md px-3 py-1.5 transition-colors ${
                  activeTab === 'patient'
                    ? 'bg-surface text-ink font-semibold shadow-xs'
                    : 'text-ink-2 hover:text-ink'
                }`}
              >
                <Activity className="h-3.5 w-3.5 text-rose-500" />
                <span>Đồ thị Ca bệnh ({patient?.fullName || 'Bệnh nhân'})</span>
              </button>
              <button
                type="button"
                onClick={() => setActiveTab('explorer')}
                className={`flex items-center gap-1.5 rounded-md px-3 py-1.5 transition-colors ${
                  activeTab === 'explorer'
                    ? 'bg-surface text-ink font-semibold shadow-xs'
                    : 'text-ink-2 hover:text-ink'
                }`}
              >
                <Search className="h-3.5 w-3.5 text-indigo-500" />
                <span>Khám phá Toàn bộ KG</span>
              </button>
            </div>

            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-line p-2 text-ink-2 hover:bg-sunken hover:text-ink transition-colors"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        {/* Toolbar & Filter Bar */}
        <div className="flex items-center justify-between border-b border-line bg-sunken/60 px-6 py-2 shrink-0 gap-4 text-[12px]">
          {/* Node Type Legend */}
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-semibold text-ink-2 text-[11px] uppercase tracking-wider mr-1">
              Phân loại:
            </span>
            <button
              type="button"
              onClick={() => setTypeFilter('ALL')}
              className={`rounded-md px-2 py-0.5 text-[11px] font-medium border transition-colors ${
                typeFilter === 'ALL'
                  ? 'border-ink bg-ink text-surface'
                  : 'border-line bg-surface text-ink-2 hover:border-ink-2'
              }`}
            >
              Tất cả
            </button>
            {[
              { type: 'Condition', label: 'Bệnh lý', color: '#ef4444' },
              { type: 'Drug', label: 'Dược chất', color: '#3b82f6' },
              { type: 'LabTest', label: 'Xét nghiệm LOINC', color: '#10b981' },
              { type: 'Symptom', label: 'Triệu chứng', color: '#f59e0b' },
              { type: 'NursingProtocol', label: 'Điều dưỡng NANDA', color: '#8b5cf6' },
            ].map((item) => (
              <button
                key={item.type}
                type="button"
                onClick={() => setTypeFilter(typeFilter === item.type ? 'ALL' : item.type)}
                className={`inline-flex items-center gap-1.5 rounded-md px-2 py-0.5 text-[11px] font-medium border transition-colors ${
                  typeFilter === item.type
                    ? 'border-ink bg-ink text-surface font-semibold'
                    : 'border-line bg-surface text-ink-2 hover:border-ink-2'
                }`}
              >
                <span
                  className="h-2 w-2 rounded-full"
                  style={{ backgroundColor: item.color }}
                />
                <span>{item.label}</span>
              </button>
            ))}
          </div>

          {/* Search in Graph & Controls */}
          <div className="flex items-center gap-2">
            <div className="relative w-56">
              <Search className="absolute left-2.5 top-2 h-3.5 w-3.5 text-ink-2" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Lọc node trong đồ thị..."
                className="w-full rounded-md border border-line bg-surface pl-8 pr-3 py-1 text-[11px] text-ink focus:border-ink focus:outline-hidden"
              />
            </div>
            <div className="flex items-center rounded-md border border-line bg-surface">
              <button
                type="button"
                onClick={() => setZoomLevel((z) => Math.max(0.6, z - 0.1))}
                className="p-1.5 text-ink-2 hover:text-ink hover:bg-sunken"
                title="Thu nhỏ"
              >
                <ZoomOut className="h-3.5 w-3.5" />
              </button>
              <span className="px-2 font-mono text-[11px] text-ink-2">
                {Math.round(zoomLevel * 100)}%
              </span>
              <button
                type="button"
                onClick={() => setZoomLevel((z) => Math.min(1.8, z + 0.1))}
                className="p-1.5 text-ink-2 hover:text-ink hover:bg-sunken"
                title="Phóng to"
              >
                <ZoomIn className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                onClick={() => setZoomLevel(1)}
                className="p-1.5 text-ink-2 hover:text-ink hover:bg-sunken border-l border-line"
                title="Reset Zoom"
              >
                <RefreshCw className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        </div>

        {/* Modal Main Area: Graph Canvas (Left 70%) & Detail Panel (Right 30%) */}
        <div className="flex flex-1 overflow-hidden">
          {/* Graph Canvas */}
          <div className="relative flex-1 bg-ground/50 overflow-hidden flex items-center justify-center p-4">
            {loading ? (
              <div className="flex flex-col items-center gap-2 text-ink-2">
                <RefreshCw className="h-6 w-6 animate-spin text-indigo-600" />
                <span className="text-[13px] font-medium">Đang trích xuất đồ thị tri thức...</span>
              </div>
            ) : !subgraph || subgraph.nodes.length === 0 ? (
              <div className="flex flex-col items-center gap-2 text-ink-2">
                <AlertTriangle className="h-6 w-6 text-amber-500" />
                <span className="text-[13px]">Không tìm thấy node nào trong phân vùng đồ thị này.</span>
              </div>
            ) : (
              <div
                className="relative h-full w-full flex items-center justify-center transition-transform duration-100"
                style={{ transform: `scale(${zoomLevel})` }}
              >
                <svg className="h-[540px] w-[720px] overflow-visible">
                  <defs>
                    <marker
                      id="arrow"
                      viewBox="0 0 10 10"
                      refX="18"
                      refY="5"
                      markerWidth="6"
                      markerHeight="6"
                      orient="auto-start-reverse"
                    >
                      <path d="M 0 0 L 10 5 L 0 10 z" fill="#94a3b8" />
                    </marker>
                    <marker
                      id="arrow-red"
                      viewBox="0 0 10 10"
                      refX="18"
                      refY="5"
                      markerWidth="6"
                      markerHeight="6"
                      orient="auto-start-reverse"
                    >
                      <path d="M 0 0 L 10 5 L 0 10 z" fill="#ef4444" />
                    </marker>
                  </defs>

                  {/* Edges */}
                  {subgraph.edges.map((edge) => {
                    const src = nodeLayout[edge.source]
                    const tgt = nodeLayout[edge.target]
                    if (!src || !tgt) return null

                    const isDanger = edge.relation === 'INTERACTS_WITH' || edge.color === '#ef4444'

                    return (
                      <g key={edge.id} className="cursor-pointer group">
                        <line
                          x1={src.x}
                          y1={src.y}
                          x2={tgt.x}
                          y2={tgt.y}
                          stroke={edge.color || '#94a3b8'}
                          strokeWidth={edge.width || 1.5}
                          strokeDasharray={edge.dashed ? '4,4' : undefined}
                          markerEnd={isDanger ? 'url(#arrow-red)' : 'url(#arrow)'}
                          className="transition-all group-hover:stroke-width-3"
                        />
                        <text
                          x={(src.x + tgt.x) / 2}
                          y={(src.y + tgt.y) / 2 - 4}
                          textAnchor="middle"
                          className="fill-ink-2 text-[9px] font-mono select-none opacity-60 group-hover:opacity-100 group-hover:fill-ink font-semibold"
                        >
                          {edge.relation_vi || edge.relation}
                        </text>
                      </g>
                    )
                  })}

                  {/* Nodes */}
                  {subgraph.nodes.map((node) => {
                    const pos = nodeLayout[node.id]
                    if (!pos) return null

                    const isSelected = selectedNode?.id === node.id
                    const isFocus = node.is_focus || node.id === focusNodeId
                    const q = searchQuery.toLowerCase().trim()
                    const matchSearch =
                      !q ||
                      node.id.toLowerCase().includes(q) ||
                      node.label.toLowerCase().includes(q) ||
                      (node.full_label && node.full_label.toLowerCase().includes(q))
                    const matchType = typeFilter === 'ALL' || node.node_type === typeFilter
                    const isMuted = !matchSearch || !matchType

                    return (
                      <g
                        key={node.id}
                        transform={`translate(${pos.x}, ${pos.y})`}
                        onClick={() => setSelectedNode(node)}
                        className={`cursor-pointer transition-all ${
                          isMuted ? 'opacity-25' : 'opacity-100 hover:scale-110'
                        }`}
                      >
                        {isSelected && (
                          <circle
                            r={(node.size || 18) + 8}
                            fill="none"
                            stroke="#6366f1"
                            strokeWidth={3}
                            strokeDasharray="4,2"
                          />
                        )}

                        <circle
                          r={node.size || 18}
                          fill={node.color || '#64748b'}
                          stroke="#ffffff"
                          strokeWidth={isFocus ? 3 : 1.5}
                          className="shadow-sm"
                        />

                        <text
                          textAnchor="middle"
                          dy=".3em"
                          className="fill-white text-[9px] font-mono font-bold select-none pointer-events-none"
                        >
                          {node.id.length > 6 ? node.id.slice(0, 5) : node.id}
                        </text>

                        <text
                          y={(node.size || 18) + 12}
                          textAnchor="middle"
                          className={`text-[10px] select-none font-medium ${
                            isSelected
                              ? 'fill-indigo-600 font-bold'
                              : 'fill-ink font-medium'
                          }`}
                        >
                          {node.label}
                        </text>
                      </g>
                    )
                  })}
                </svg>
              </div>
            )}
          </div>

          {/* Right Detail Panel (30%) */}
          <div className="w-[380px] shrink-0 border-l border-line bg-surface p-5 flex flex-col justify-between overflow-y-auto">
            {selectedNode ? (
              <div className="space-y-4">
                <div>
                  <div className="flex items-center justify-between">
                    <span
                      className="rounded-full px-2 py-0.5 text-[10px] font-bold text-white uppercase tracking-wider"
                      style={{ backgroundColor: selectedNode.color }}
                    >
                      {selectedNode.type_label_vi || selectedNode.node_type}
                    </span>
                    <span className="font-mono text-[11px] text-ink-2 font-bold">
                      ID: {selectedNode.id}
                    </span>
                  </div>
                  <h3 className="mt-2 text-[16px] font-bold text-ink leading-tight">
                    {selectedNode.full_label || selectedNode.label}
                  </h3>
                  {Boolean(selectedNode.attributes?.category) && (
                    <p className="text-[12px] text-ink-2 mt-0.5">
                      Chuyên khoa: {String(selectedNode.attributes?.category)}
                    </p>
                  )}
                </div>

                {/* Key Attributes */}
                <div className="rounded-lg border border-line bg-sunken/60 p-3 space-y-2 text-[12px]">
                  <span className="text-[11px] font-bold text-ink-2 uppercase tracking-wider block">
                    Thông số Lâm sàng:
                  </span>
                  {selectedNode.node_type === 'Condition' && (
                    <>
                      <div className="flex justify-between">
                        <span className="text-ink-2">Mã ICD-10:</span>
                        <span className="font-mono font-bold">{selectedNode.id}</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-ink-2">Mức độ nguy cơ:</span>
                        <span className="font-bold text-rose-600">
                          {selectedNode.attributes?.must_not_miss ? 'BẮT BUỘC LOẠI TRỪ' : 'Tiêu chuẩn'}
                        </span>
                      </div>
                      {Boolean(selectedNode.attributes?.mandatory_diagnostic_criteria) && (
                        <div className="pt-1 border-t border-line">
                          <span className="text-ink-2 block text-[11px]">Tiêu chuẩn chẩn đoán:</span>
                          <span className="text-[11px] text-ink font-medium">
                            {String(selectedNode.attributes?.mandatory_diagnostic_criteria)}
                          </span>
                        </div>
                      )}
                    </>
                  )}

                  {selectedNode.node_type === 'Drug' && (
                    <>
                      <div className="flex justify-between">
                        <span className="text-ink-2">Tên dược chất:</span>
                        <span className="font-bold capitalize">{selectedNode.id}</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-ink-2">Cảnh báo An toàn:</span>
                        <span className="font-semibold text-amber-600">Kiểm tra DDI & eGFR</span>
                      </div>
                    </>
                  )}

                  {selectedNode.node_type === 'LabTest' && (
                    <>
                      <div className="flex justify-between">
                        <span className="text-ink-2">Mã LOINC:</span>
                        <span className="font-mono font-bold">{selectedNode.id}</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-ink-2">Đơn vị chuẩn SI:</span>
                        <span className="font-mono font-semibold">
                          {String(selectedNode.attributes?.unit || 'mg/L')}
                        </span>
                      </div>
                      {Boolean(selectedNode.attributes?.clinical_bounds) && (
                        <div className="pt-1 border-t border-line text-[11px]">
                          <span className="text-ink-2 block">Khoảng tham chiếu bình thường:</span>
                          <span className="font-mono font-bold text-emerald-600">
                            {String((selectedNode.attributes?.clinical_bounds as Record<string, unknown>)?.normal_min ?? '0')} –{' '}
                            {String((selectedNode.attributes?.clinical_bounds as Record<string, unknown>)?.normal_max ?? 'Max')} {String(selectedNode.attributes?.unit || '')}
                          </span>
                        </div>
                      )}
                    </>
                  )}
                </div>

                {/* Focus Button */}
                <button
                  type="button"
                  onClick={() => {
                    setFocusNodeId(selectedNode.id)
                    setActiveTab('explorer')
                  }}
                  className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-[13px] font-semibold text-white shadow-xs hover:bg-indigo-700 transition-colors"
                >
                  <Eye className="h-4 w-4" />
                  <span>Đặt làm Trọng tâm Đồ thị (Focus Node)</span>
                </button>

                {/* Node Degree and Neighbor Quick Access */}
                <div className="space-y-2">
                  <span className="text-[11px] font-bold text-ink-2 uppercase tracking-wider block">
                    Các liên kết trực tiếp trong Subgraph:
                  </span>
                  <div className="max-h-48 overflow-y-auto space-y-1.5 pr-1">
                    {subgraph?.edges
                      .filter(
                        (e) => e.source === selectedNode.id || e.target === selectedNode.id
                      )
                      .map((edge) => {
                        const otherId =
                          edge.source === selectedNode.id ? edge.target : edge.source
                        const otherNode = subgraph.nodes.find((n) => n.id === otherId)
                        const isOutgoing = edge.source === selectedNode.id

                        return (
                          <div
                            key={edge.id}
                            onClick={() => otherNode && setSelectedNode(otherNode)}
                            className="flex items-center justify-between rounded-md border border-line bg-surface p-2 hover:bg-sunken cursor-pointer transition-colors text-[11px]"
                          >
                            <div className="flex items-center gap-1.5 truncate">
                              <span
                                className="h-2 w-2 rounded-full shrink-0"
                                style={{ backgroundColor: otherNode?.color || '#94a3b8' }}
                              />
                              <span className="font-semibold text-ink truncate">
                                {otherNode?.label || otherId}
                              </span>
                            </div>
                            <span className="text-[10px] font-mono text-ink-2 shrink-0 ml-2">
                              {isOutgoing ? '➔ ' : '⬅ '} {edge.relation_vi || edge.relation}
                            </span>
                          </div>
                        )
                      })}
                  </div>
                </div>
              </div>
            ) : (
              <div className="flex h-full flex-col items-center justify-center text-center text-ink-2">
                <Network className="h-10 w-10 text-line-strong mb-2" />
                <p className="text-[13px] font-semibold text-ink">Chưa chọn Node</p>
                <p className="text-[11px] max-w-[200px] mt-1">
                  Nhấp vào một hình tròn trên đồ thị để xem chi tiết y khoa và các liên kết liên quan.
                </p>
              </div>
            )}

            {/* Bottom Citation */}
            <div className="border-t border-line pt-3 mt-4 text-[11px] text-ink-2">
              <span className="font-semibold text-ink block">CarePulse Clinical Knowledge Graph:</span>
              <span>NetworkX MultiDiGraph tĩnh tích hợp Bảng mã Bộ Y tế, LOINC SI & Dược thư Quốc gia.</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

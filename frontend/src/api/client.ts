/**
 * CarePulse Frontend API Client.
 * Tích hợp trực tiếp với FastAPI backend (Port 8000).
 * Cung cấp các hàm gọi AI Diagnostic Agent, Safety Shield, Human Gates, NLP & Event Store.
 */

const API_BASE = import.meta.env.VITE_API_BASE || '/api/v1'

export interface SafetyCheckPayload {
  proposed_drug: string
  active_meds: string[]
  egfr?: number | null
  allergies?: string[]
}

export interface SafetyCheckResult {
  drug_safety: {
    safe: boolean
    hard_blocks: Array<{
      type: string
      drug_pair: string[]
      severity: string
      mechanism: string
      management: string
    }>
    warnings: Array<{
      type: string
      drug_pair?: string[]
      drug?: string
      severity?: string
      mechanism?: string
      management?: string
      threshold?: number
      action?: string
      recommended_dose?: string
    }>
  }
  allergy_safety: {
    safe: boolean
    blocks: Array<{
      type: string
      allergy: string
      drug: string
      risk: string
      message: string
    }>
    warnings: Array<{
      type: string
      allergy: string
      drug: string
      risk_percentage: number
      severity: string
      message: string
      nursing_task?: string
    }>
  }
  is_safe_to_prescribe: boolean
}

export interface NLPResult {
  raw_text: string
  positive_symptoms: string[]
  negated_symptoms: string[]
  positive_antecedents: string[]
  entities: Array<{
    raw_term: string
    canonical_id: string
    evidence_code: string
    is_negated: boolean
    duration?: string | null
    severity?: string | null
    confidence: number
  }>
}

export interface DiagnosticAgentResult {
  agent_id: string
  status: 'ok' | 'warning' | 'blocked' | 'degraded'
  data: {
    curb65?: {
      score: number
      criteria_met?: string[]
      factors?: string[]
      recommendation: string
      severity?: string
    }
    psi?: {
      score: number
      psi_class: string
      mortality_30d: string
      recommendation: string
      breakdown?: Array<{ factor: string; points: number }>
    }
    smart_cop?: {
      score: number
      risk_tier: string
      irvs_risk: string
      recommendation: string
      factors?: string[]
    }
    qsofa?: {
      score: number
      is_positive: boolean
      recommendation: string
      factors?: string[]
    }
    red_flags?: Array<{ code?: string; type?: string; message: string; severity?: string }>
    primary_diagnosis?: {
      icd10: string
      title: string
      probability: number
      evidence_level?: string
      matching_score?: number
      matched_symptoms?: string[]
      is_pinned_emergency?: boolean
    }
    differential_diagnoses?: Array<{
      icd10: string
      title: string
      probability: number
      matching_score?: number
      matched_symptoms?: string[]
      is_pinned_emergency?: boolean
    }>
    active_questions?: Array<{
      evidence_code: string
      question_vi: string
      rationale: string
    }>
    workup_panel?: {
      urgent_stat: Array<{ loinc: string; name: string; priority: string; rationale: string }>
      diagnostic: Array<{ loinc: string; name: string; role: string; frequency: string }>
      baseline_safety: Array<{ loinc: string; name: string; priority: string; rationale: string }>
    }
    suggested_workup?: Array<{ test_name: string; reason: string }>
    requires_gate?: string
  }
  provenance?: {
    source_ids: string[]
    confidence: number
    model: string
  }
  warnings: string[]
  hard_blocks: string[]
  human_review_required: boolean
}

async function apiFetch<T>(endpoint: string, options?: RequestInit): Promise<T> {
  const url = `${API_BASE}${endpoint}`
  const response = await fetch(url, {
    headers: {
      'Content-Type': 'application/json',
      ...options?.headers,
    },
    ...options,
  })

  if (!response.ok) {
    let errorDetail = `Lỗi mạng (${response.status})`
    try {
      const errorJson = await response.json()
      errorDetail = errorJson.detail || errorDetail
    } catch {
      // Ignore JSON parse error on non-JSON response
    }
    throw new Error(errorDetail)
  }

  return response.json()
}

export const clinicalApi = {
  // 1. Phanh An Toàn Thuốc Tất Định (Safety Shield)
  checkDrugSafety: async (payload: SafetyCheckPayload): Promise<SafetyCheckResult> => {
    return apiFetch<SafetyCheckResult>('/safety/check', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },

  // 2. Trích xuất NLP Bệnh sử & Phủ định (Medical NegEx)
  extractNLP: async (text: string): Promise<NLPResult> => {
    return apiFetch<NLPResult>('/clinical/nlp/extract', {
      method: 'POST',
      body: JSON.stringify({ text }),
    })
  },

  // 3. Kích hoạt DiagnosticAgent (F0 -> F7 Hybrid RAG DDx)
  runDiagnosis: async (contextPayload: Record<string, unknown>): Promise<DiagnosticAgentResult> => {
    return apiFetch<DiagnosticAgentResult>('/agents/diagnostic.ddx/run', {
      method: 'POST',
      body: JSON.stringify(contextPayload),
    })
  },

  // 4. Quản lý trạng thái Human Gates
  getGates: async (encounterId?: string) => {
    const endpoint = encounterId ? `/encounters/${encounterId}/gates` : '/gates'
    return apiFetch<Record<string, unknown>>(endpoint)
  },

  approveGate: async (
    gateId: string,
    req: { actor_role: string; actor_id: string; payload?: Record<string, unknown>; override_reason?: string },
    encounterId?: string
  ) => {
    const endpoint = encounterId
      ? `/encounters/${encounterId}/gates/${gateId}/approve`
      : `/gates/${gateId}/approve`
    return apiFetch<{ status: string; gate: Record<string, unknown> }>(endpoint, {
      method: 'POST',
      body: JSON.stringify(req),
    })
  },

  // 5. Truy vấn Event Store
  getEvents: async (aggregateId?: string) => {
    const query = aggregateId ? `?aggregate_id=${aggregateId}` : ''
    return apiFetch<{ total: number; events: Array<Record<string, unknown>> }>(`/events${query}`)
  },

  // 6. Truy xuất Kế hoạch Chăm sóc NANDA-NIC-NOC (CP03 Clinical Database)
  listCarePlans: async () => {
    return apiFetch<{ procedures: Array<{ id: string; ten: string; chuyen_khoa: string; thu_muc: string; trang_tu: string; trang_den: string }> }>('/care-plans')
  },

  getCarePlan: async (qtId: string) => {
    return apiFetch<{
      quy_trinh: { id: string; ten: string; chuyen_khoa: string; tai_lieu: string }
      chan_doan_count: number
      chan_doan: Array<{
        id: string
        stt: string
        chan_doan: string
        ten_chan_doan: string
        lien_quan: string
        ma_nanda: string
        trang: string
        tai_lieu: string
        muc_tieu: Array<{
          id: string
          muc_tieu: string
          trang: string
          nhom_can_thiep: Array<{
            id: string
            ten_nhom: string
            ma_nic: string
            hanh_dong: Array<{ id: string; hanh_dong: string; ly_do: string; trang: string }>
          }>
          luong_gia: Array<{ id: string; ket_qua: string; ma_noc: string }>
        }>
      }>
    }>(`/care-plans/${qtId}`)
  },

  searchCarePlans: async (q: string, limit: number = 5) => {
    return apiFetch<{ query: string; total: number; chunks: Array<{ id: string; text: string; nguon: { tai_lieu: string; trang: string; quy_trinh: string } }> }>(`/care-plans/search?q=${encodeURIComponent(q)}&limit=${limit}`)
  },

  runNursingPlanner: async (contextPayload: Record<string, unknown>) => {
    return apiFetch<{
      agent_id: string
      status: string
      data: {
        verified_orders: Array<Record<string, unknown>>
        hourly_timeline: Array<{ time: string; task: string; authority: string; double_check?: boolean; nanda_code?: string; nic_code?: string; provenance?: Record<string, string> }>
        nanda_diagnosis: string
        cp03_available_diagnoses?: Array<Record<string, unknown>>
      }
      provenance: { source_ids: string[]; confidence: number }
      warnings: string[]
    }>('/agents/therapeutic.nursing_planner/run', {
      method: 'POST',
      body: JSON.stringify(contextPayload),
    })
  },

  // Health check
  checkHealth: async () => {
    const res = await fetch('/health')
    return res.json()
  },

  // 7. Knowledge Graph Service Endpoints
  getKgStats: async () => {
    return apiFetch<KgStatsResult>('/kg/stats')
  },

  getKgSubgraph: async (focus?: string, depth: number = 1, maxNodes: number = 40) => {
    const params = new URLSearchParams()
    if (focus) params.append('focus', focus)
    params.append('depth', depth.toString())
    params.append('max_nodes', maxNodes.toString())
    return apiFetch<KgSubgraphResult>(`/kg/subgraph?${params.toString()}`)
  },

  searchKgNodes: async (q: string = '', nodeType?: string, limit: number = 20) => {
    const params = new URLSearchParams()
    if (q) params.append('q', q)
    if (nodeType) params.append('node_type', nodeType)
    params.append('limit', limit.toString())
    return apiFetch<{ query: string; nodes: KgNode[] }>(`/kg/nodes?${params.toString()}`)
  },

  getKgNodeDetail: async (nodeId: string) => {
    return apiFetch<{
      id: string
      label: string
      node_type: string
      type_label_vi?: string
      color: string
      attributes: Record<string, unknown>
      outgoing_edges: Array<{ target: string; target_type: string; target_label: string; relation: string; relation_vi?: string; attributes: Record<string, unknown> }>
      incoming_edges: Array<{ source: string; source_type: string; source_label: string; relation: string; relation_vi?: string; attributes: Record<string, unknown> }>
    }>(`/kg/nodes/${encodeURIComponent(nodeId)}`)
  },

  getPatientKgSubgraph: async (params: {
    symptoms?: string[]
    condition_icd?: string
    active_meds?: string[]
    proposed_drug?: string
  }) => {
    return apiFetch<KgSubgraphResult>('/kg/patient-subgraph', {
      method: 'POST',
      body: JSON.stringify(params),
    })
  },
}

export interface KgNode {
  id: string
  label: string
  full_label?: string
  node_type: string
  type_label_vi?: string
  color: string
  size?: number
  is_focus?: boolean
  attributes?: Record<string, unknown>
}

export interface KgEdge {
  id: string
  source: string
  target: string
  relation: string
  relation_vi?: string
  color: string
  width?: number
  dashed?: boolean
  attributes?: Record<string, unknown>
}

export interface KgSubgraphResult {
  focus_node?: string
  condition?: string
  total_nodes: number
  total_edges: number
  nodes: KgNode[]
  edges: KgEdge[]
}

export interface KgStatsResult {
  total_nodes: number
  total_edges: number
  node_types: Record<string, number>
  edge_relations: Record<string, number>
  node_type_config: Record<string, { color: string; size: number; label_vi: string }>
  edge_relation_config: Record<string, { color: string; label_vi: string }>
}



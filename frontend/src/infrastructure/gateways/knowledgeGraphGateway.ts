import { UnifiedHttpClient } from '../http/httpClient'

export interface KGNodeTypeConfig {
  color: string
  size: number
  icon: string
  label_vi: string
}

export interface KGEdgeRelationConfig {
  color: string
  width: number
  dashed: boolean
  label_vi: string
}

export interface KGStats {
  total_nodes: number
  total_edges: number
  node_types: Record<string, number>
  edge_relations: Record<string, number>
  node_type_config?: Record<string, KGNodeTypeConfig>
  edge_relation_config?: Record<string, KGEdgeRelationConfig>
}

export interface KGNodeSummary {
  id: string
  label: string
  node_type: string
  type_label_vi?: string
  color?: string
  degree?: number
  attributes?: Record<string, unknown>
}

export interface KGOutgoingEdge {
  target: string
  target_type?: string
  target_label?: string
  relation: string
  relation_vi?: string
  attributes?: Record<string, unknown>
}

export interface KGIncomingEdge {
  source: string
  source_type?: string
  source_label?: string
  relation: string
  relation_vi?: string
  attributes?: Record<string, unknown>
}

export interface KGNodeDetail {
  id: string
  label: string
  node_type: string
  type_label_vi?: string
  color?: string
  attributes: Record<string, unknown>
  outgoing_edges: KGOutgoingEdge[]
  incoming_edges: KGIncomingEdge[]
}

export interface SystemArchitectureStatus {
  positioning: string
  operating_model: string
  planes: string[]
  special_clinical_supports: {
    stat_emergency_break_the_glass: string
    safety_grid_6_layers: string[]
    special_populations: string[]
    cls_turn_engine_and_iv_to_po: string
    zero_phi_and_grounded_rag: string
    human_gates_and_tt32_audit: string
  }
  copilot_drawer?: Record<string, unknown>
  kill_switches?: Record<string, boolean>
}

const kgHttp = new UnifiedHttpClient('/api/v1/kg')
const sysHttp = new UnifiedHttpClient('/api/v1/system')

export const knowledgeGraphGateway = {
  stats: () => kgHttp.get<KGStats>('/stats', 'Không tải được thống kê Knowledge Graph'),
  searchNodes: (q: string, nodeType?: string, limit = 30) => {
    const params = new URLSearchParams()
    if (q.trim()) params.set('q', q.trim())
    if (nodeType && nodeType !== 'ALL') params.set('node_type', nodeType)
    params.set('limit', String(limit))
    return kgHttp.get<{ query: string; nodes: KGNodeSummary[] }>(
      `/nodes?${params.toString()}`,
      'Không tìm kiếm được thực thể trong Knowledge Graph',
    )
  },
  nodeDetail: (nodeId: string) =>
    kgHttp.get<KGNodeDetail>(
      `/nodes/${encodeURIComponent(nodeId)}`,
      'Không tải được chi tiết thực thể',
    ),
  systemArchitecture: () =>
    sysHttp.get<SystemArchitectureStatus>(
      '/architecture',
      'Không tải được trạng thái kiến trúc hệ thống',
    ),
}

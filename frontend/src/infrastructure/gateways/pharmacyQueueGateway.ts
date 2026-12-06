import { UnifiedHttpClient } from '../http/httpClient'

export interface PharmacyExceptionTicket {
  ticket_id: string
  case_id: string
  encounter_id?: string
  ticket_type: string
  priority: 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW' | string
  drug_name: string
  reason: string
  created_at?: string
  status: 'PENDING_REVIEW' | 'REVIEWED' | string
  reviewed_by?: string | null
  reviewed_at?: string | null
  review_action?: 'confirm_safe' | 'recommend_adjustment' | string | null
  review_note?: string | null
  recommended_dose?: string | null
}

export interface PharmacyExceptionsResponse {
  exceptions: PharmacyExceptionTicket[]
  pending_count: number
  total: number
}

const pharmHttp = new UnifiedHttpClient('/api/v1/pharmacist')

export const pharmacyQueueGateway = {
  listExceptions: (status?: 'PENDING_REVIEW' | 'REVIEWED') =>
    pharmHttp.get<PharmacyExceptionsResponse>(
      status ? `/exceptions?status=${encodeURIComponent(status)}` : '/exceptions',
      'Không tải được hàng đợi ngoại lệ Dược lâm sàng',
    ),

  reviewTicket: (
    ticketId: string,
    body: {
      action: 'confirm_safe' | 'recommend_adjustment'
      note: string
      recommended_dose?: string
    },
  ) =>
    pharmHttp.postJson<{ ok: boolean; ticket: PharmacyExceptionTicket }>(
      `/exceptions/${encodeURIComponent(ticketId)}/review`,
      {
        action: body.action,
        note: body.note,
        recommended_dose: body.recommended_dose ?? '',
      },
      'Không lưu được kết quả thẩm định Dược',
    ),
}

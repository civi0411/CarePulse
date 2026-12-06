export interface FiveRightsState {
  right_patient: boolean
  right_drug: boolean
  right_dose: boolean
  right_route: boolean
  right_time: boolean
}

export interface FiveRightsValidationResult {
  valid: boolean
  missingCount: number
  errorMessage: string | null
}

/**
 * Pure Domain Policy (IEC 62366):
 * - Luôn khởi tạo toàn bộ 5 ô ở trạng thái false (cấm pre-check để tránh thói quen bấm nhầm).
 * - Bắt buộc điều dưỡng xác nhận đủ 5/5 (+ ký đôi với thuốc nguy cơ cao) trước khi mở khóa hoàn thành MAR.
 */
export class MarFiveRightsValidator {
  static createInitial(): FiveRightsState {
    return {
      right_patient: false,
      right_drug: false,
      right_dose: false,
      right_route: false,
      right_time: false,
    }
  }

  static validate(
    rights: FiveRightsState,
    requiresDoubleCheck: boolean,
    dualSignEnforced: boolean,
    secondNurseId: string,
  ): FiveRightsValidationResult {
    const values = Object.values(rights)
    const missingCount = values.filter((v) => !v).length
    if (missingCount > 0) {
      return {
        valid: false,
        missingCount,
        errorMessage: `Vui lòng kiểm tra và đánh dấu đủ 5 Đúng (còn thiếu ${missingCount}/5 mục).`,
      }
    }
    if (dualSignEnforced && requiresDoubleCheck && !secondNurseId.trim()) {
      return {
        valid: false,
        missingCount: 0,
        errorMessage: 'Thuốc nguy cơ cao bắt buộc nhập mã/tên điều dưỡng thứ 2 kiểm tra đối chiếu.',
      }
    }
    return { valid: true, missingCount: 0, errorMessage: null }
  }
}

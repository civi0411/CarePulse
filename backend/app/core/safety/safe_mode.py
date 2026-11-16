"""
CarePulse Safe Mode & Pipeline Fallback Mechanism.
Đảm bảo hệ thống không bao giờ sụp đổ hoặc tự ý suy đoán khi AI gặp sự cố.
"""
from typing import Literal, Optional, Dict, Any, Callable
from pydantic import BaseModel


class PipelineResult(BaseModel):
    status: Literal["ok", "degraded", "blocked"]
    reason: Optional[str] = None
    output: Optional[Dict[str, Any]] = None


def evaluate_with_fallback(pipeline_fn: Callable, *args, **kwargs) -> PipelineResult:
    """Bọc thực thi pipeline AI.
    - ok: Kết quả tin cậy cao, có đủ căn cứ y văn & tri thức graph.
    - degraded: Dữ liệu thiếu hoặc độ tin cậy thấp -> Nhắc nhở người dùng tự kiểm tra.
    - blocked: Lỗi kỹ thuật nghiêm trọng -> Tạm dừng tự động để bảo vệ an toàn.
    """
    try:
        result = pipeline_fn(*args, **kwargs)
        if not result or not result.get("confidence", 1.0) >= 0.5:
            return PipelineResult(
                status="degraded",
                reason="Dữ liệu tri thức không đủ hoặc độ tin cậy thấp. Yêu cầu Bác sĩ kiểm tra thủ công.",
                output=result if isinstance(result, dict) else None,
            )
        return PipelineResult(status="ok", output=result)
    except Exception as e:
        return PipelineResult(
            status="blocked",
            reason=f"Pipeline gặp sự cố kỹ thuật: {str(e)}. Tạm dừng để bảo đảm an toàn lâm sàng.",
            output=None,
        )


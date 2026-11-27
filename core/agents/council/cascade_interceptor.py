"""
Iatrogenic Prescribing Cascade Causal Interceptor (R&D Làn 2 — Zero LLM).

Phát hiện sớm "Xoắn ốc kê đơn do thầy thuốc" (Drug A -> Tác dụng phụ / Biến đổi CLS B ->
Định kê thêm Thuốc C để chữa B thay vì rà soát/ngưng Thuốc A).
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from core.domain.paraclinical import LOINCCanonicalResolver


class CascadeAlert(BaseModel):
    """Cảnh báo một chuỗi xoắn ốc kê đơn đang hình thành."""

    cascade_id: str
    culprit_drug: str
    iatrogenic_manifestation: str
    downstream_order_or_risk: str
    root_cause_recommendation: str
    severity: str = "WARNING"
    source_id: str = "src-vn-duoc-thu-2022"


_CORTICOSTEROIDS = ("methylprednisolone", "prednisolone", "prednisone", "dexamethasone", "hydrocortisone")
_NEPHROTOXIC_OR_HYPERK = ("diclofenac", "ketorolac", "ibuprofen", "meloxicam", "lisinopril", "enalapril", "losartan", "spironolactone")
_QT_DRUGS = ("levofloxacin", "moxifloxacin", "ciprofloxacin", "clarithromycin", "azithromycin", "haloperidol", "amiodarone")
_LOOP_DIURETICS = ("furosemide", "torsemide")
_CCBS = ("amlodipine", "nifedipine", "felodipine")
_ANTI_GOUT = ("colchicine", "allopurinol")


class PrescribingCascadeInterceptor:
    """Bộ dò chuỗi nhân quả Thuốc A -> Biến đổi CLS/Lâm sàng -> Thuốc C."""

    @staticmethod
    def _matches_any(meds: List[str], keywords: tuple[str, ...]) -> Optional[str]:
        for m in meds:
            low = m.lower()
            if any(k in low for k in keywords):
                return m
        return None

    @classmethod
    def evaluate(
        cls,
        *,
        active_meds: List[str],
        draft_meds: List[str],
        labs: Dict[str, Any],
        qtc_ms: Optional[float] = None,
        vitals: Optional[Dict[str, Any]] = None,
    ) -> List[CascadeAlert]:
        alerts: List[CascadeAlert] = []
        all_upstream = list(active_meds)
        all_downstream = list(draft_meds) + list(active_meds)

        # 1. Corticoid -> Tăng giả WBC / Đường huyết -> Nguy cơ leo thang kháng sinh / insulin
        steroid = cls._matches_any(all_upstream, _CORTICOSTEROIDS)
        if steroid:
            wbc = LOINCCanonicalResolver.get_value(labs, "wbc")
            pct = LOINCCanonicalResolver.get_value(labs, "procalcitonin")
            glu = LOINCCanonicalResolver.get_value(labs, "glucose")
            if (wbc is not None and wbc >= 11.5) and (pct is None or pct < 0.5):
                alerts.append(
                    CascadeAlert(
                        cascade_id="CASCADE-STEROID-WBC",
                        culprit_drug=steroid,
                        iatrogenic_manifestation=f"Bạch cầu tăng ({wbc} G/L) trong khi PCT chưa tăng",
                        downstream_order_or_risk="Nguy cơ leo thang kháng sinh phổ rộng do nhầm lẫn tăng WBC vì Corticoid",
                        root_cause_recommendation=f"Đối chiếu Procalcitonin / ổ nhiễm trước khi nâng bậc kháng sinh khi đang dùng {steroid}.",
                    )
                )
            if glu is not None and glu >= 11.1:
                alerts.append(
                    CascadeAlert(
                        cascade_id="CASCADE-STEROID-HYPERGLY",
                        culprit_drug=steroid,
                        iatrogenic_manifestation=f"Tăng đường huyết cấp ({glu} mmol/L) thứ phát sau Corticoid",
                        downstream_order_or_risk="Nguy cơ kê thêm phác đồ hạ đường huyết quá mức khi ngừng steroid",
                        root_cause_recommendation=f"Theo dõi đường huyết mao mạch 4 lần/ngày và giảm liều Insulin ngay khi giảm liều {steroid}.",
                    )
                )

        # 2. NSAID / ACEi / Spironolactone -> Tăng Creatinine / K+ -> Xoắn ốc bù/thải Kali hoặc lợi tiểu liều cao
        renal_culprit = cls._matches_any(all_upstream, _NEPHROTOXIC_OR_HYPERK)
        if renal_culprit:
            egfr = LOINCCanonicalResolver.get_value(labs, "egfr")
            k_val = LOINCCanonicalResolver.get_value(labs, "potassium")
            if (egfr is not None and egfr < 45.0) or (k_val is not None and k_val >= 5.5):
                diuretic_added = cls._matches_any(all_downstream, _LOOP_DIURETICS)
                alerts.append(
                    CascadeAlert(
                        cascade_id="CASCADE-RENAL-HYPERK",
                        culprit_drug=renal_culprit,
                        iatrogenic_manifestation=(
                            f"Suy giảm thận / Tăng Kali (eGFR={egfr if egfr is not None else '—'}, K+={k_val if k_val is not None else '—'})"
                        ),
                        downstream_order_or_risk=(
                            f"Đang phối hợp thêm {diuretic_added} xử trí quá tải / tăng K+"
                            if diuretic_added
                            else "Nguy cơ khởi phát chuỗi thuốc hạ Kali / lợi tiểu quai làm nặng thêm tổn thương thận"
                        ),
                        root_cause_recommendation=f"Ưu tiên tạm ngưng/rút {renal_culprit} thay vì chỉ kê thêm thuốc điều chỉnh triệu chứng.",
                        severity="CRITICAL" if (k_val is not None and k_val >= 6.0) else "WARNING",
                    )
                )

        # 3. Thuốc kéo dài QTc -> QTc >= 480ms trên ECG (Block 4)
        qt_culprit = cls._matches_any(all_upstream + draft_meds, _QT_DRUGS)
        if qt_culprit and qtc_ms is not None and qtc_ms >= 480.0:
            alerts.append(
                CascadeAlert(
                    cascade_id="CASCADE-QTC-TORSADES",
                    culprit_drug=qt_culprit,
                    iatrogenic_manifestation=f"Đoạn QTc kéo dài trên ECG ({qtc_ms:.0f} ms >= 480 ms)",
                    downstream_order_or_risk="Nguy cơ loạn nhịp xoắn đỉnh và phải dùng thuốc chống loạn nhịp / Magie cấp cứu",
                    root_cause_recommendation=f"Ngưng hoặc đổi {qt_culprit} sang nhóm an toàn tim mạch; không chồng thêm thuốc kéo dài QT.",
                    severity="CRITICAL" if qtc_ms >= 500.0 else "WARNING",
                )
            )

        # 4. Chẹn kênh Canxi -> Phù chi -> Kê thêm Lợi tiểu quai
        ccb = cls._matches_any(all_upstream, _CCBS)
        loop_d = cls._matches_any(draft_meds, _LOOP_DIURETICS)
        if ccb and loop_d:
            alerts.append(
                CascadeAlert(
                    cascade_id="CASCADE-CCB-EDEMA-LOOP",
                    culprit_drug=ccb,
                    iatrogenic_manifestation=f"Có thể phù ngoại vi do giãn tiểu động mạch từ {ccb}",
                    downstream_order_or_risk=f"Thêm mới {loop_d} dễ gây mất nước, hạ K+ và tụt huyết áp ở người cao tuổi",
                    root_cause_recommendation=f"Kiểm tra xem phù chi có phải do {ccb} trước khi duy trì lợi tiểu {loop_d}.",
                )
            )

        # 5. Lợi tiểu quai -> Tăng Acid Uric / Gút -> Kê thêm Colchicine (cảnh báo thận/độc tính)
        loop_up = cls._matches_any(all_upstream, _LOOP_DIURETICS)
        gout_added = cls._matches_any(all_downstream, _ANTI_GOUT)
        if loop_up and gout_added:
            alerts.append(
                CascadeAlert(
                    cascade_id="CASCADE-DIURETIC-GOUT",
                    culprit_drug=loop_up,
                    iatrogenic_manifestation=f"Lợi tiểu {loop_up} làm giảm thải acid uric dễ khởi phát Gút",
                    downstream_order_or_risk=f"Dùng {gout_added} trên nền lợi tiểu tăng nguy cơ độc thận/tiêu chảy",
                    root_cause_recommendation=f"Rà soát liều {gout_added} theo eGFR và đánh giá giảm liều {loop_up} nếu có thể.",
                )
            )

        return alerts


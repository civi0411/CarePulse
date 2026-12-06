"""
Clinical Retrieval Filter Engine (CarePulse Master Standard).
Implements Composable Faceted Pre-Filtering & Progressive Filter Relaxation (Levels 0..3)
for precision clinical knowledge retrieval across Doctor, Pharmacist, and Nurse.
"""

from __future__ import annotations

import enum
import logging
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
import yaml
from pydantic import BaseModel, Field

logger = logging.getLogger("ClinicalRetrievalFilterEngine")

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_PROFILES_PATH = REPO_ROOT / "knowledge" / "shared_standards" / "retrieval_filter_profiles.yaml"


class FilterRelaxationLevel(int, enum.Enum):
    """4 Nấc Nới lỏng Có kiểm soát (Progressive Relaxation Levels)."""
    SNIPER = 0            # Nấc 0: Gom nhỏ nhất (~10-30 chunks): Hard + Domain + DocType + Exact Entities + SourceID
    ONTOLOGY = 1          # Nấc 1: Giữ Hard + Domain + Exact Entities; nới bỏ source_id hẹp & mở rộng doc_type cùng miền
    PARENT_HIERARCHY = 2  # Nấc 2: Giữ Hard + Domain; nới ICD-10 con lên cha (J18.9 -> J18) / Drug lên Drug Class
    CROSS_ROLE = 3        # Nấc 3: Giữ Hard Invariants; nới sang domain liên kết hợp lệ (BS/ĐD mượn Dược)


class ClinicalFilterSpec(BaseModel):
    """Hợp đồng đặc tả bộ lọc lâm sàng (Clinical Filter Specification)."""
    preset_id: Optional[str] = None
    role: str = "doctor"  # "doctor" | "nurse" | "pharmacist" | "shared"
    task: Optional[str] = None
    domains: List[str] = Field(default_factory=lambda: ["doctor"])
    doc_types: List[str] = Field(default_factory=list)
    icd10_codes: List[str] = Field(default_factory=list)
    drug_generics: List[str] = Field(default_factory=list)
    nanda_codes: List[str] = Field(default_factory=list)
    cp03_codes: List[str] = Field(default_factory=list)
    syndrome_cluster: Optional[str] = None
    source_ids: List[str] = Field(default_factory=list)
    min_year: Optional[int] = None
    status: str = "current"
    allowed_access: List[str] = Field(default_factory=lambda: ["open", "licensed"])
    prohibit_phi: bool = True
    patient_context: Dict[str, Any] = Field(default_factory=dict)
    relaxation_level: FilterRelaxationLevel = FilterRelaxationLevel.SNIPER
    min_hits: int = 2
    top_k: int = 5
    cross_role_fallback_domains: List[str] = Field(default_factory=list)


class FilterExecutionTrace(BaseModel):
    """Bản ghi vết thực thi bộ lọc (Audit Trace)."""
    preset_id: Optional[str] = None
    initial_relaxation: int = 0
    final_relaxation: int = 0
    num_hits: int = 0
    applied_domains: List[str] = Field(default_factory=list)
    applied_doc_types: List[str] = Field(default_factory=list)
    applied_icd10: List[str] = Field(default_factory=list)
    applied_drugs: List[str] = Field(default_factory=list)
    applied_syndrome_cluster: Optional[str] = None
    warnings: List[str] = Field(default_factory=list)


class ClinicalRetrievalFilterEngine:
    """
    Động cơ điều phối bộ lọc truy xuất tri thức lâm sàng đa chiều.
    Tích hợp 6 bộ lọc:
    - F1: HardSafetyInvariantFilter
    - F2: RoleTaskPresetFilter
    - F3: GraphGuidedOntologyFilter
    - F4: IntentAspectAndBilingualFilter
    - F5: AuthorityAndTemporalFilter
    - F6: BudgetParentAndLITMFilter
    """

    def __init__(self, profiles_path: Optional[Path] = None):
        self.profiles_path = profiles_path or DEFAULT_PROFILES_PATH
        self._profiles: Dict[str, Any] = {}
        self._load_profiles()

    def _load_profiles(self) -> None:
        """Đọc file cấu hình YAML định nghĩa presets và ontology maps."""
        if not self.profiles_path.exists():
            logger.warning(f"Filter profiles not found at {self.profiles_path}, using defaults.")
            self._profiles = {
                "hard_invariants": {
                    "status": "current",
                    "allowed_access": ["open", "licensed"],
                    "prohibit_phi": True,
                },
                "presets": {},
                "parent_ontology_map": {"icd10": {}, "drug_classes": {}},
            }
            return

        try:
            content = self.profiles_path.read_text(encoding="utf-8")
            self._profiles = yaml.safe_load(content) or {}
        except Exception as e:
            logger.error(f"Error loading filter profiles from {self.profiles_path}: {e}")
            self._profiles = {}

    def get_preset(self, preset_id: str) -> Optional[Dict[str, Any]]:
        """Lấy thông tin preset theo ID."""
        presets = self._profiles.get("presets", {})
        return presets.get(preset_id)

    def resolve_parent_icd10(self, icd10: str) -> str:
        """Ánh xạ mã ICD-10 con lên mã khối 3 ký tự (VD: J18.9 -> J18, A97.1 -> A97)."""
        code = (icd10 or "").strip().upper()
        mapping = self._profiles.get("parent_ontology_map", {}).get("icd10", {})
        if code in mapping:
            return mapping[code]
        if "." in code:
            return code.split(".")[0]
        return code

    def resolve_drug_class(self, drug_generic: str) -> Optional[str]:
        """Ánh xạ hoạt chất sang nhóm dược lý (VD: levofloxacin -> fluoroquinolone)."""
        mapping = self._profiles.get("parent_ontology_map", {}).get("drug_classes", {})
        norm = drug_generic.lower().strip()
        return mapping.get(norm)

    def build_filter_spec(
        self,
        role: str,
        task: Optional[str] = None,
        encounter: Any = None,
        query: str = "",
        runtime_overrides: Optional[Dict[str, Any]] = None,
    ) -> ClinicalFilterSpec:
        """
        Khởi tạo ClinicalFilterSpec từ Role, Task, Encounter và Query.
        Tự động áp dụng Hard Safety Invariants và Role Task Preset.
        """
        runtime_overrides = runtime_overrides or {}
        preset_id = runtime_overrides.get("preset_id") or (f"{role}.{task}" if task else None)
        preset_data = self.get_preset(preset_id) if preset_id else None

        # 1. Base values từ Preset
        domains = list(preset_data.get("domains", [role])) if preset_data else [role]
        doc_types = list(preset_data.get("doc_types", [])) if preset_data else []
        cross_role = list(preset_data.get("cross_role_fallback_domains", [])) if preset_data else []
        min_hits = int(preset_data.get("min_hits", 2)) if preset_data else 2
        top_k = int(preset_data.get("default_top_k", 5)) if preset_data else 5

        # 2. Trích xuất thực thể từ Encounter (nếu có)
        icd10_codes: List[str] = []
        drug_generics: List[str] = []
        patient_context: Dict[str, Any] = {}

        if encounter is not None:
            # Lấy ICD-10 từ real Encounter (primary_diagnosis.icd10) lẫn legacy/mock (diagnosis.primary_icd10)
            for attr_name in ("primary_diagnosis", "diagnosis"):
                diag = getattr(encounter, attr_name, None)
                if diag is None:
                    continue
                for code_attr in ("icd10", "primary_icd10"):
                    code = getattr(diag, code_attr, None)
                    if isinstance(code, str) and code and code not in icd10_codes:
                        icd10_codes.append(code)
                sec_list = getattr(diag, "secondary_icd10", None)
                if isinstance(sec_list, (list, tuple)):
                    for s in sec_list:
                        if isinstance(s, str) and s and s not in icd10_codes:
                            icd10_codes.append(s)

            for sec_diag in getattr(encounter, "secondary_diagnoses", []) or []:
                code = getattr(sec_diag, "icd10", None)
                if isinstance(code, str) and code and code not in icd10_codes:
                    icd10_codes.append(code)

            # Lấy thuốc từ active orders
            if hasattr(encounter, "orders"):
                for ord_item in encounter.orders:
                    drug_name = getattr(ord_item, "drug_name", "") or getattr(ord_item, "medication", "")
                    if isinstance(drug_name, str) and drug_name and drug_name not in drug_generics:
                        drug_generics.append(drug_name)

            # Patient context
            patient_context = {
                "age": getattr(encounter, "age", 50),
                "gender": getattr(encounter, "gender", "UNKNOWN"),
                "is_pregnant": getattr(encounter, "is_pregnant", False),
                "is_lactating": getattr(encounter, "is_lactating", False),
                "egfr": getattr(encounter, "egfr", None),
            }

        # 3. Lọc query trích xuất thực thể khẩn nếu chưa có encounter
        q_lower = query.lower()
        if not icd10_codes:
            for icd, parent in self._profiles.get("parent_ontology_map", {}).get("icd10", {}).items():
                if icd.lower() in q_lower:
                    icd10_codes.append(icd)
        if not drug_generics:
            for drug in self._profiles.get("parent_ontology_map", {}).get("drug_classes", {}).keys():
                if drug in q_lower:
                    drug_generics.append(drug)

        # 4. Áp dụng runtime overrides (hỗ trợ cả bí danh icd10 / limit từ các Clinical Agents)
        if "domains" in runtime_overrides:
            domains = list(runtime_overrides["domains"])
        if "doc_types" in runtime_overrides:
            doc_types = list(runtime_overrides["doc_types"])
        if "icd10_codes" in runtime_overrides:
            icd10_codes = [str(c).strip().upper() for c in runtime_overrides["icd10_codes"] if c]
        elif "icd10" in runtime_overrides and runtime_overrides["icd10"]:
            raw_icd = runtime_overrides["icd10"]
            icd10_codes = [str(c).strip().upper() for c in (raw_icd if isinstance(raw_icd, (list, tuple)) else [raw_icd]) if c]
        if "drug_generics" in runtime_overrides:
            drug_generics = list(runtime_overrides["drug_generics"])
        elif "drugs" in runtime_overrides and runtime_overrides["drugs"]:
            drug_generics = list(runtime_overrides["drugs"])
        if "top_k" in runtime_overrides:
            top_k = int(runtime_overrides["top_k"])
        elif "limit" in runtime_overrides and runtime_overrides["limit"]:
            top_k = int(runtime_overrides["limit"])
        if "min_hits" in runtime_overrides:
            min_hits = int(runtime_overrides["min_hits"])

        # Chuẩn hóa tên thuốc về hoạt chất gốc để khớp payload `drug` / `drugs_mentioned` trong Qdrant
        if drug_generics:
            try:
                from core.infrastructure.kg.drug_normalizer import drug_normalizer

                norm_drugs: List[str] = []
                for dg in drug_generics:
                    res = drug_normalizer.normalize(dg)
                    canon = str(res["key"]).lower() if res.get("is_mapped") and res.get("key") else str(dg).strip().lower()
                    if canon and canon not in norm_drugs:
                        norm_drugs.append(canon)
                drug_generics = norm_drugs
            except Exception:
                drug_generics = [str(d).strip().lower() for d in drug_generics if d]

        # 5. F1: Hard Safety Invariants
        hard_inv = self._profiles.get("hard_invariants", {})
        status = hard_inv.get("status", "current")
        allowed_access = list(hard_inv.get("allowed_access", ["open", "licensed"]))
        prohibit_phi = bool(hard_inv.get("prohibit_phi", True))

        # Nếu bệnh nhân đang cho con bú, đảm bảo có lactmed nếu là dược
        if patient_context.get("is_lactating") and "pharmacy" in domains:
            if "lactmed" not in doc_types:
                doc_types.append("lactmed")

        spec = ClinicalFilterSpec(
            preset_id=preset_id,
            role=role,
            task=task,
            domains=domains,
            doc_types=doc_types,
            icd10_codes=icd10_codes,
            drug_generics=drug_generics,
            nanda_codes=[],
            cp03_codes=[],
            syndrome_cluster=runtime_overrides.get("syndrome_cluster"),
            source_ids=list(runtime_overrides.get("source_ids", [])),
            min_year=runtime_overrides.get("min_year"),
            status=status,
            allowed_access=allowed_access,
            prohibit_phi=prohibit_phi,
            patient_context=patient_context,
            relaxation_level=FilterRelaxationLevel.SNIPER,
            min_hits=min_hits,
            top_k=top_k,
            cross_role_fallback_domains=cross_role,
        )
        return spec

    def progressive_relax(
        self,
        spec: ClinicalFilterSpec,
        target_level: FilterRelaxationLevel,
    ) -> ClinicalFilterSpec:
        """
        Nới lỏng bộ lọc theo 4 nấc có kiểm soát (Progressive Relaxation).
        Bảo toàn 100% Hard Safety Invariants (status, access, PHI).
        """
        relaxed = spec.model_copy(deep=True)
        relaxed.relaxation_level = target_level

        if target_level == FilterRelaxationLevel.SNIPER:
            return relaxed

        if target_level == FilterRelaxationLevel.ONTOLOGY:
            # Nấc 1: Bỏ source_ids hẹp, mở rộng doc_types cùng miền
            relaxed.source_ids = []
            return relaxed

        if target_level == FilterRelaxationLevel.PARENT_HIERARCHY:
            # Nấc 2: Bỏ source_ids hẹp, mở rộng ICD-10 con lên cha, thuốc lên nhóm thuốc
            relaxed.source_ids = []
            new_icds: Set[str] = set()
            for code in relaxed.icd10_codes:
                parent = self.resolve_parent_icd10(code)
                new_icds.add(parent)
                new_icds.add(code)
            relaxed.icd10_codes = sorted(list(new_icds))

            new_drugs: Set[str] = set(relaxed.drug_generics)
            for d in relaxed.drug_generics:
                d_cls = self.resolve_drug_class(d)
                if d_cls:
                    new_drugs.add(d_cls)
            relaxed.drug_generics = sorted(list(new_drugs))
            return relaxed

        if target_level == FilterRelaxationLevel.CROSS_ROLE:
            # Nấc 3: Nấc 2 + Mở rộng sang Cross-Role Fallback Domains hợp lệ
            relaxed = self.progressive_relax(relaxed, FilterRelaxationLevel.PARENT_HIERARCHY)
            relaxed.relaxation_level = FilterRelaxationLevel.CROSS_ROLE
            combined_domains = set(relaxed.domains)
            for d in relaxed.cross_role_fallback_domains:
                combined_domains.add(d)
            relaxed.domains = sorted(list(combined_domains))
            # Nới lỏng doc_types nếu quá hẹp
            relaxed.doc_types = []
            return relaxed

        return relaxed

    def to_qdrant_filter(self, spec: ClinicalFilterSpec) -> Any:
        """
        Chuyển đổi ClinicalFilterSpec thành Qdrant models.Filter.
        Nếu qdrant_client không có sẵn, trả về dict cấu trúc tương đương.
        """
        must_list: List[Any] = []
        should_list: List[Any] = []

        try:
            from qdrant_client import models
            has_qdrant = True
        except ImportError:
            has_qdrant = False

        # 1. Hard Invariants (Bắt buộc)
        if has_qdrant:
            must_list.append(models.FieldCondition(key="status", match=models.MatchValue(value=spec.status)))
            if spec.allowed_access:
                must_list.append(models.FieldCondition(key="access", match=models.MatchAny(any=spec.allowed_access)))
        else:
            must_list.append({"key": "status", "match": {"value": spec.status}})
            if spec.allowed_access:
                must_list.append({"key": "access", "match": {"any": spec.allowed_access}})

        # 2. Domains
        if spec.domains:
            if len(spec.domains) == 1:
                if has_qdrant:
                    must_list.append(models.FieldCondition(key="domain", match=models.MatchValue(value=spec.domains[0])))
                else:
                    must_list.append({"key": "domain", "match": {"value": spec.domains[0]}})
            else:
                if has_qdrant:
                    must_list.append(models.FieldCondition(key="domain", match=models.MatchAny(any=spec.domains)))
                else:
                    must_list.append({"key": "domain", "match": {"any": spec.domains}})

        # 3. Doc Types (hỗ trợ bí danh nursing_sop <-> sop_procedure)
        if spec.doc_types:
            expanded_dt = list(spec.doc_types)
            if "nursing_sop" in expanded_dt and "sop_procedure" not in expanded_dt:
                expanded_dt.append("sop_procedure")
            elif "sop_procedure" in expanded_dt and "nursing_sop" not in expanded_dt:
                expanded_dt.append("nursing_sop")
            if len(expanded_dt) == 1:
                if has_qdrant:
                    must_list.append(models.FieldCondition(key="doc_type", match=models.MatchValue(value=expanded_dt[0])))
                else:
                    must_list.append({"key": "doc_type", "match": {"value": expanded_dt[0]}})
            else:
                if has_qdrant:
                    must_list.append(models.FieldCondition(key="doc_type", match=models.MatchAny(any=expanded_dt)))
                else:
                    must_list.append({"key": "doc_type", "match": {"any": expanded_dt}})

        # 4. Source IDs (Chỉ áp dụng ở Nấc 0)
        if spec.source_ids and spec.relaxation_level == FilterRelaxationLevel.SNIPER:
            if len(spec.source_ids) == 1:
                if has_qdrant:
                    must_list.append(models.FieldCondition(key="source_id", match=models.MatchValue(value=spec.source_ids[0])))
                else:
                    must_list.append({"key": "source_id", "match": {"value": spec.source_ids[0]}})
            else:
                if has_qdrant:
                    must_list.append(models.FieldCondition(key="source_id", match=models.MatchAny(any=spec.source_ids)))
                else:
                    must_list.append({"key": "source_id", "match": {"any": spec.source_ids}})

        # Ở Nấc 3 (CROSS_ROLE), gỡ bỏ điều kiện should cứng của Qdrant (vì Qdrant ép min_should=1 khi có should)
        # để đảm bảo các miền như nursing/doctor không bị 0 kết quả khi chunk chưa gắn nhãn thực thể hẹp.
        if spec.relaxation_level != FilterRelaxationLevel.CROSS_ROLE:
            # 4b. Syndrome Cluster (should condition ở Nấc 0-1)
            if spec.syndrome_cluster and spec.relaxation_level in (FilterRelaxationLevel.SNIPER, FilterRelaxationLevel.ONTOLOGY):
                if has_qdrant:
                    should_list.append(models.FieldCondition(key="syndrome_cluster", match=models.MatchValue(value=spec.syndrome_cluster)))
                else:
                    should_list.append({"key": "syndrome_cluster", "match": {"value": spec.syndrome_cluster}})

            # 5. Exact / Parent Entities
            if spec.icd10_codes:
                if has_qdrant:
                    should_list.append(models.FieldCondition(key="condition_icd10", match=models.MatchAny(any=spec.icd10_codes)))
                    should_list.append(models.FieldCondition(key="icd10_codes", match=models.MatchAny(any=spec.icd10_codes)))
                    should_list.append(models.FieldCondition(key="parent_block", match=models.MatchAny(any=spec.icd10_codes)))
                else:
                    should_list.append({"key": "icd10_codes", "match": {"any": spec.icd10_codes}})

            if spec.drug_generics:
                if has_qdrant:
                    should_list.append(models.FieldCondition(key="drug", match=models.MatchAny(any=spec.drug_generics)))
                    should_list.append(models.FieldCondition(key="drugs_mentioned", match=models.MatchAny(any=spec.drug_generics)))
                else:
                    should_list.append({"key": "drug", "match": {"any": spec.drug_generics}})

            if spec.cp03_codes:
                if has_qdrant:
                    should_list.append(models.FieldCondition(key="cp03_codes", match=models.MatchAny(any=spec.cp03_codes)))
                else:
                    should_list.append({"key": "cp03_codes", "match": {"any": spec.cp03_codes}})

        if has_qdrant:
            return models.Filter(must=must_list if must_list else None, should=should_list if should_list else None)
        return {"must": must_list, "should": should_list}

    def apply_litm(self, chunks: List[Any]) -> List[Any]:
        """
        Lost-in-the-Middle (LITM) Context Re-ranking.
        Đặt các chunk có điểm cao nhất ở đầu và cuối context window,
        giúp LLM không bị trôi mất thông tin quan trọng ở giữa.
        """
        if len(chunks) <= 2:
            return chunks

        # Sắp xếp chunk giảm dần theo score nếu có
        sorted_chunks = sorted(
            chunks,
            key=lambda x: getattr(x, "effective_score", getattr(x, "score", 0.0)) if not isinstance(x, dict) else x.get("effective_score", x.get("score", 0.0)),
            reverse=True,
        )

        reordered = [None] * len(sorted_chunks)
        left = 0
        right = len(sorted_chunks) - 1

        for i, chunk in enumerate(sorted_chunks):
            if i % 2 == 0:
                reordered[left] = chunk
                left += 1
            else:
                reordered[right] = chunk
                right -= 1

        return [c for c in reordered if c is not None]

    def execute_with_relaxation(
        self,
        search_fn: Callable[[ClinicalFilterSpec], List[Any]],
        spec: ClinicalFilterSpec,
    ) -> Tuple[List[Any], FilterExecutionTrace]:
        """
        Thực thi tìm kiếm với cơ chế nới lỏng tuần tự (Levels 0 -> 1 -> 2 -> 3).
        Dừng ngay khi số lượng kết quả đạt >= spec.min_hits.
        """
        current_spec = spec
        warnings: List[str] = []
        hits: List[Any] = []

        for level in [
            FilterRelaxationLevel.SNIPER,
            FilterRelaxationLevel.ONTOLOGY,
            FilterRelaxationLevel.PARENT_HIERARCHY,
            FilterRelaxationLevel.CROSS_ROLE,
        ]:
            if level > FilterRelaxationLevel.SNIPER:
                current_spec = self.progressive_relax(spec, level)
                warnings.append(f"Auto-relaxed to level {level.name} (level {level.value}) to satisfy min_hits={spec.min_hits}")

            hits = search_fn(current_spec)
            if len(hits) >= current_spec.min_hits:
                break

        trace = FilterExecutionTrace(
            preset_id=spec.preset_id,
            initial_relaxation=spec.relaxation_level.value,
            final_relaxation=current_spec.relaxation_level.value,
            num_hits=len(hits),
            applied_domains=current_spec.domains,
            applied_doc_types=current_spec.doc_types,
            applied_icd10=current_spec.icd10_codes,
            applied_drugs=current_spec.drug_generics,
            applied_syndrome_cluster=current_spec.syndrome_cluster,
            warnings=warnings,
        )

        # Áp dụng LITM nếu có kết quả
        ordered_hits = self.apply_litm(hits)
        return ordered_hits[:spec.top_k], trace


# Singleton instance
clinical_filter_engine = ClinicalRetrievalFilterEngine()


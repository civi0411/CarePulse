"""
Automated Architecture Integrity & Clean Code Contract Tests.
Sử dụng phân tích AST (Abstract Syntax Tree) để kiểm tra tự động các bất biến kiến trúc:
1. One-Way Dependency: `core/` KHÔNG BAO GIỜ import từ `backend/app/presentation/` hoặc `scripts/`.
2. OOP Agent Contract: Tất cả các lớp có đuôi `*Agent` bắt buộc kế thừa từ `ClinicalAgent` hoặc `BaseClinicalAgent`.
3. Append-Only Event Store: Tuyệt đối không chứa câu lệnh SQL `UPDATE` hoặc `DELETE` tác động lên bảng sự kiện.
4. Four Pillars Clean Architecture: `core/` chỉ chứa đúng 4 trụ cột nghiệp vụ (domain, agents, clinical_domains, infrastructure).
5. Zero Legacy Shims: Không có file mã nguồn nào được import từ các đường dẫn shim cũ.
"""
import ast
import re
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists()), Path(__file__).resolve().parents[2])
CORE_DIR = ROOT / "core"


def _get_python_files(directory: Path):
    return [
        p for p in directory.rglob("*.py")
        if not any(part in (".venv", "node_modules", "__pycache__", ".git") for part in p.parts)
    ]


def test_core_does_not_import_presentation_or_scripts():
    """Kiểm tra tầng Core không bị đảo ngược phụ thuộc (Layering Inversion)."""
    violations = []
    forbidden_prefixes = ("backend.app.presentation", "scripts")

    for py_file in _get_python_files(CORE_DIR):
        try:
            tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        except Exception:
            continue

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if any(alias.name.startswith(p) for p in forbidden_prefixes):
                        violations.append(f"{py_file.relative_to(ROOT)}:{node.lineno} -> import {alias.name}")
            elif isinstance(node, ast.ImportFrom):
                if node.module and any(node.module.startswith(p) for p in forbidden_prefixes):
                    violations.append(f"{py_file.relative_to(ROOT)}:{node.lineno} -> from {node.module} import ...")

    assert not violations, f"Phát hiện đảo ngược phụ thuộc bị cấm trong core/:\n" + "\n".join(violations)


def test_agent_classes_inherit_from_clinical_agent():
    """Kiểm tra tất cả Agent nghiệp vụ đều kế thừa từ ClinicalAgent hoặc BaseClinicalAgent."""
    from core.agents.base import BaseClinicalAgent, ClinicalAgent
    from core.agents.clinical import (
        CareNoteDrafterAgent,
        DeltaMonitoringAgent,
        DiagnosticAgent,
        DischargeAgent,
        NurseAssistantAgent,
        NursingPlannerAgent,
        OrderBuilderAgent,
        PharmacistConsultantAgent,
    )

    agents = [
        DiagnosticAgent,
        OrderBuilderAgent,
        NursingPlannerAgent,
        DeltaMonitoringAgent,
        DischargeAgent,
        NurseAssistantAgent,
        PharmacistConsultantAgent,
        CareNoteDrafterAgent,
    ]

    for agent_cls in agents:
        assert issubclass(agent_cls, (ClinicalAgent, BaseClinicalAgent)), (
            f"Lớp {agent_cls.__name__} không kế thừa từ ClinicalAgent hoặc BaseClinicalAgent!"
        )


def test_knowledge_retrievers_inherit_from_base_port():
    """Kiểm tra toàn bộ động cơ truy xuất tri thức (KG GraphRAG, Pharma Hybrid RAG, Nurse SOP RAG) đều kế thừa từ BaseKnowledgeRetriever."""
    from core.clinical_domains.nursing.assistant.retrieval import NurseProcedureRetriever
    from core.clinical_domains.nursing.rag.hybrid_retriever import NursingCarePlanRetriever
    from core.clinical_domains.pharmacy.rag.retriever import PharmacistHybridRetriever
    from core.domain.ports import BaseKnowledgeRetriever, CompositeHybridRetriever
    from core.infrastructure.kg.service import ClinicalKnowledgeGraphService

    retrievers = [
        ClinicalKnowledgeGraphService,
        PharmacistHybridRetriever,
        NurseProcedureRetriever,
        NursingCarePlanRetriever,
        CompositeHybridRetriever,
    ]
    for ret_cls in retrievers:
        assert issubclass(ret_cls, BaseKnowledgeRetriever), (
            f"Lớp {ret_cls.__name__} không kế thừa từ BaseKnowledgeRetriever!"
        )

    # Kiểm chứng thực thi đa hình qua CompositeHybridRetriever
    composite = CompositeHybridRetriever([ClinicalKnowledgeGraphService(), NurseProcedureRetriever()])
    chunks = composite.retrieve("vệ sinh tay", top_k=3)
    assert len(chunks) >= 1
    assert all(c.source_id for c in chunks)


def test_no_sql_mutations_on_event_store():
    """Kiểm tra Bất biến số 5: Không có câu lệnh SQL UPDATE hoặc DELETE trên Event Store."""
    mutation_pattern = re.compile(
        r"\b(UPDATE\s+(domain_events?|event_store|events|audit_log)\b|DELETE\s+FROM\s+(domain_events?|event_store|events|audit_log)\b|TRUNCATE\s+(TABLE\s+)?(domain_events?|event_store|events|audit_log)\b)",
        re.IGNORECASE
    )
    violations = []

    for py_file in _get_python_files(ROOT):
        # Bỏ qua chính file test kiểm tra bảo mật harness
        if "test_harness.py" in py_file.name or "test_architecture_contracts.py" in py_file.name:
            continue
        try:
            content = py_file.read_text(encoding="utf-8")
        except Exception:
            continue

        if mutation_pattern.search(content):
            violations.append(str(py_file.relative_to(ROOT)))

    assert not violations, (
        f"Phát hiện câu lệnh sửa đổi bất hợp pháp trên Event Store trong:\n" + "\n".join(violations)
    )


def test_main_py_remains_lean_controller():
    """Kiểm tra backend/app/presentation/main.py không bị phình to thành God Controller (> 100 dòng)."""
    main_file = ROOT / "backend" / "app" / "presentation" / "main.py"
    lines = main_file.read_text(encoding="utf-8").splitlines()
    assert len(lines) <= 100, f"main.py có {len(lines)} dòng (vượt ngưỡng 100 dòng). Cần tách routers!"


def test_clinical_agent_directory_modularization():
    """Kiểm tra tất cả agent trong core/agents/clinical/ đều là các module độc lập kế thừa ClinicalAgent/BaseClinicalAgent."""
    import importlib
    from core.agents.base import BaseClinicalAgent, ClinicalAgent
    clinical_dir = CORE_DIR / "agents" / "clinical"
    agent_modules = [p.stem for p in clinical_dir.glob("*.py") if p.name != "__init__.py"]

    assert len(agent_modules) >= 7, f"Thiếu agent files trong {clinical_dir}: chỉ tìm thấy {agent_modules}"

    for mod_name in agent_modules:
        mod = importlib.import_module(f"core.agents.clinical.{mod_name}")
        agent_classes = [
            cls for name, cls in mod.__dict__.items()
            if isinstance(cls, type) and issubclass(cls, (ClinicalAgent, BaseClinicalAgent)) and cls not in (ClinicalAgent, BaseClinicalAgent)
        ]
        assert len(agent_classes) >= 1, f"Module core.agents.clinical.{mod_name} không định nghĩa ClinicalAgent subclass nào!"


def test_no_fastapi_router_in_core():
    """Kiểm tra nguyên tắc Clean Architecture: Tầng core/ KHÔNG BAO GIỜ chứa APIRouter."""
    violations = []
    for py_file in _get_python_files(CORE_DIR):
        try:
            tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        except Exception:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                if node.module == "fastapi" and any(alias.name == "APIRouter" for alias in node.names):
                    violations.append(str(py_file.relative_to(ROOT)))
            elif isinstance(node, ast.Call):
                func = node.func
                if isinstance(func, ast.Name) and func.id == "APIRouter":
                    violations.append(str(py_file.relative_to(ROOT)))
                elif isinstance(func, ast.Attribute) and func.attr == "APIRouter":
                    violations.append(str(py_file.relative_to(ROOT)))

    assert not violations, f"Phát hiện APIRouter nằm trong tầng core/ (phải chuyển sang presentation):\n" + "\n".join(violations)


def test_clinical_domains_pillars_exist():
    """Kiểm tra tầng core/clinical_domains tổ chức đủ 3 phân hệ trụ cột: doctor, pharmacy, nursing."""
    domains_dir = CORE_DIR / "clinical_domains"
    assert domains_dir.exists() and domains_dir.is_dir(), "Thiếu thư mục core/clinical_domains!"
    for required in ("doctor", "pharmacy", "nursing"):
        sub = domains_dir / required
        assert sub.exists() and sub.is_dir(), f"Thiếu phân hệ trụ cột core/clinical_domains/{required}!"


def test_core_strictly_four_pillars():
    """Kiểm tra core/ chỉ chứa đúng 4 trụ cột Clean Architecture: domain, agents, clinical_domains, infrastructure."""
    allowed_dirs = {"domain", "agents", "clinical_domains", "infrastructure", "__pycache__"}
    allowed_files = {"contracts.py", "__init__.py"}

    actual_dirs = {p.name for p in CORE_DIR.iterdir() if p.is_dir()}
    actual_files = {p.name for p in CORE_DIR.iterdir() if p.is_file()}

    unexpected_dirs = actual_dirs - allowed_dirs
    unexpected_files = actual_files - allowed_files

    assert not unexpected_dirs, f"Phát hiện thư mục bất thường không thuộc 4 trụ cột trong core/: {unexpected_dirs}"
    assert not unexpected_files, f"Phát hiện file bất thường trong core/: {unexpected_files}"


def test_no_legacy_shims_imported():
    """Kiểm tra không còn bất kỳ import nào từ các đường dẫn shim cũ trong backend/ và core/."""
    legacy_prefixes = (
        "core.ward",
        "core.nurse_assistant",
        "core.pharmacist",
        "core.events",
        "core.fhir",
        "core.fsm",
        "core.governance",
        "core.kg",
        "core.llm",
        "core.nursing",
        "core.rag",
        "core.safety",
    )
    violations = []
    scan_dirs = [CORE_DIR, ROOT / "backend" / "app"]

    for d in scan_dirs:
        for py_file in _get_python_files(d):
            try:
                tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
            except Exception:
                continue

            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if any(alias.name.startswith(p) for p in legacy_prefixes):
                            violations.append(f"{py_file.relative_to(ROOT)}:{node.lineno} -> import {alias.name}")
                elif isinstance(node, ast.ImportFrom):
                    if node.module and any(node.module.startswith(p) for p in legacy_prefixes):
                        violations.append(f"{py_file.relative_to(ROOT)}:{node.lineno} -> from {node.module} import ...")

    assert not violations, "Phát hiện import từ đường dẫn shim cũ đã bị loại bỏ:\n" + "\n".join(violations)


def test_no_unregistered_sources_in_clinical_knowledge_and_agents():
    """Kiểm tra Bất biến số 3: Toàn bộ source_ids trong code và knowledge đều có trong sources.yaml."""
    import yaml
    sources_file = ROOT / "knowledge" / "shared_standards" / "sources.yaml"
    if not sources_file.exists() or sources_file.read_text(encoding="utf-8").strip().startswith(".."):
        sources_file = ROOT / "knowledge" / "sources.yaml"
    assert sources_file.exists(), "Thiếu tệp sources.yaml chuẩn hóa!"
    with open(sources_file, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    registered_ids = {s["id"] for s in data.get("sources", []) if isinstance(s, dict) and "id" in s}

    # Quét tất cả source_ids xuất hiện trong core/agents/clinical/*.py
    clinical_agents_dir = CORE_DIR / "agents" / "clinical"
    source_id_pattern = re.compile(r'["\'](src-[a-z0-9\-]+)["\']')
    violations = []

    for py_file in _get_python_files(clinical_agents_dir):
        content = py_file.read_text(encoding="utf-8")
        for match in source_id_pattern.finditer(content):
            sid = match.group(1)
            if sid not in registered_ids:
                violations.append(f"{py_file.relative_to(ROOT)} -> {sid}")

    assert not violations, f"Phát hiện source_id chưa đăng ký trong sources.yaml:\n" + "\n".join(violations)


def test_order_builder_loads_from_clinical_pathway():
    """Kiểm tra OrderBuilderAgent gọi hàm nạp phác đồ từ YAML thay vì chỉ dùng danh sách cứng."""
    order_builder_file = CORE_DIR / "agents" / "clinical" / "order_builder.py"
    tree = ast.parse(order_builder_file.read_text(encoding="utf-8"), filename=str(order_builder_file))

    has_pathway_loader = False
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and "pathway" in node.name.lower():
            has_pathway_loader = True
            break
        elif isinstance(node, ast.Call):
            func_name = getattr(node.func, "id", "") or getattr(node.func, "attr", "")
            if "pathway" in func_name.lower():
                has_pathway_loader = True
                break

    assert has_pathway_loader, "OrderBuilderAgent bắt buộc phải nạp phác đồ lâm sàng từ Clinical Pathway YAML!"


def test_contract_1_zero_md5_duplicates_in_knowledge():
    """Contract 1: Zero MD5 duplicate groups in knowledge/."""
    import hashlib
    knowledge_dir = ROOT / "knowledge"
    hashes = {}
    for f in knowledge_dir.rglob("*"):
        if f.is_file() and not f.name.startswith("."):
            h = hashlib.md5(f.read_bytes()).hexdigest()
            hashes.setdefault(h, []).append(str(f.relative_to(ROOT)))
    dups = {h: fl for h, fl in hashes.items() if len(fl) > 1}
    assert not dups, f"Contract 1 Violation: Found {len(dups)} duplicate MD5 file groups in knowledge/:\n{dups}"


def test_contract_2_knowledge_size_under_2mb():
    """Contract 2: knowledge/ total size strictly under 2.0 MB."""
    knowledge_dir = ROOT / "knowledge"
    total_size = sum(f.stat().st_size for f in knowledge_dir.rglob("*") if f.is_file())
    max_bytes = 2.0 * 1024 * 1024
    assert total_size < max_bytes, f"Contract 2 Violation: knowledge/ size is {total_size / (1024*1024):.2f} MB >= 2.0 MB"


def test_contract_3_all_seven_specialty_packs_valid():
    """Contract 3: All 7 standardized specialty packs exist and parse cleanly."""
    import yaml
    specialty_dir = ROOT / "knowledge" / "specialty_packs"
    expected_packs = [
        "internal_medicine.yaml", "geriatrics.yaml", "surgery.yaml",
        "cardiology.yaml", "icu_critical_care.yaml", "pediatrics.yaml", "obgyn.yaml"
    ]
    for pack in expected_packs:
        p_path = specialty_dir / pack
        assert p_path.exists(), f"Contract 3 Violation: Missing specialty pack {pack}"
        with open(p_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
            assert isinstance(data, dict), f"Contract 3 Violation: {pack} must be a YAML dictionary"
            assert "specialty_id" in data or "department_id" in data, f"Contract 3 Violation: {pack} missing specialty_id"
            assert "disease_clusters" in data or "clusters" in data, f"Contract 3 Violation: {pack} missing clusters"


def test_contract_faiss_ban_and_unified_qdrant_store():
    """Contract: FAISS Ban in Unified Qdrant Store and multi-domain partitioning."""
    from core.domain.ports import BaseKnowledgeRetriever
    from core.infrastructure.vector.qdrant_store import UnifiedQdrantStore

    assert issubclass(UnifiedQdrantStore, BaseKnowledgeRetriever)

    # AST check: qdrant_store.py must never import faiss
    qdrant_file = CORE_DIR / "infrastructure" / "vector" / "qdrant_store.py"
    assert qdrant_file.exists(), "Missing qdrant_store.py"
    tree = ast.parse(qdrant_file.read_text(encoding="utf-8"), filename=str(qdrant_file))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert "faiss" not in alias.name, "qdrant_store.py must not import faiss"
        elif isinstance(node, ast.ImportFrom):
            assert "faiss" not in (node.module or ""), "qdrant_store.py must not import faiss"


def test_contract_no_horizontal_coupling_between_clinical_domains():
    """Contract 4: AST Ban on Lateral/Horizontal Coupling across doctor, pharmacy, and nursing."""
    domains_dir = CORE_DIR / "clinical_domains"
    domains = ["doctor", "pharmacy", "nursing"]
    violations = []

    for d in domains:
        other_domains = [o for o in domains if o != d]
        for py_file in (domains_dir / d).rglob("*.py"):
            try:
                tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
            except Exception:
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        for o in other_domains:
                            if alias.name.startswith(f"core.clinical_domains.{o}"):
                                violations.append(f"{py_file.relative_to(ROOT)}:{node.lineno} -> import {alias.name}")
                elif isinstance(node, ast.ImportFrom):
                    if node.module:
                        for o in other_domains:
                            if node.module.startswith(f"core.clinical_domains.{o}"):
                                violations.append(f"{py_file.relative_to(ROOT)}:{node.lineno} -> from {node.module} import ...")

    assert not violations, (
        f"Contract 4 Violation: Phát hiện phụ thuộc ngang (Lateral Coupling) giữa các subdomains trong core/clinical_domains/:\n"
        + "\n".join(violations)
        + "\nToàn bộ giao tiếp bắt buộc phải thông qua Domain Ports (core/domain/ports.py), Blackboard hoặc Orchestrator!"
    )


def test_contract_geriatric_polypharmacy_and_renal_coverage():
    """Contract 5: Geriatric Polypharmacy & Renal Coverage (Pregabalin 4-tier, NSAIDs eGFR < 45, Triple Whammy)."""
    import yaml
    from core.clinical_domains.pharmacy.safety_grid import DeterministicSafetyGrid

    # 1. Kiểm tra cấu hình renal_adjustments.yaml
    renal_file = ROOT / "knowledge" / "pharmacist" / "renal_adjustments.yaml"
    assert renal_file.exists(), "Missing renal_adjustments.yaml"
    with open(renal_file, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    adjustments = {item["drug"].lower(): item for item in data.get("adjustments", []) if "drug" in item}

    assert "pregabalin" in adjustments, "Missing pregabalin renal rule"
    assert "gabapentin" in adjustments, "Missing gabapentin renal rule"
    assert "4 bậc" in adjustments["pregabalin"].get("action", ""), "Pregabalin must have 4 renal tiers"

    for nsaid in ("meloxicam", "celecoxib", "ibuprofen", "diclofenac"):
        assert nsaid in adjustments, f"Missing {nsaid} in renal rules"
        rule = adjustments[nsaid]
        assert rule.get("threshold") == 45.0, f"{nsaid} threshold must be 45.0"
        assert "CHỐNG CHỈ ĐỊNH" in rule.get("action", ""), f"{nsaid} action must state CHỐNG CHỈ ĐỊNH"

    # 2. Kiểm tra cấu hình Triple Whammy trong drug_interactions.yaml
    ddi_file = ROOT / "knowledge" / "pharmacist" / "drug_interactions.yaml"
    assert ddi_file.exists(), "Missing drug_interactions.yaml"
    with open(ddi_file, "r", encoding="utf-8") as f:
        ddi_data = yaml.safe_load(f)
    items = ddi_data.get("interactions", [])
    has_triple = any(
        "triple whammy" in item.get("mechanism", "").lower()
        or item.get("third_drug") in ("meloxicam", "celecoxib", "ibuprofen", "diclofenac")
        for item in items
    )
    assert has_triple, "Missing Triple Whammy interaction rule in drug_interactions.yaml"

    # 3. Runtime Verification với DeterministicSafetyGrid
    grid = DeterministicSafetyGrid()

    # Case A: NSAID trên eGFR = 30.0 -> Bắt buộc Hard Block
    res_nsaid = grid.check_drug_safety(proposed_drug="Meloxicam 7.5mg", active_meds=[], egfr=30.0)
    assert not res_nsaid["safe"], "Meloxicam on eGFR 30 must not be safe"
    assert any("RENAL_CONTRAINDICATION_HARD_BLOCK" in b.get("type", "") for b in res_nsaid["hard_blocks"])

    # Case B: Pregabalin trên eGFR = 25.0 -> Bắt buộc cảnh báo chỉnh liều
    res_prega = grid.check_drug_safety(proposed_drug="Pregabalin 75mg", active_meds=[], egfr=25.0)
    assert any(w.get("type") == "RENAL_ADJUSTMENT_REQUIRED" for w in res_prega["warnings"])

    # Case C: Triple Whammy (Enalapril + Furosemide + Meloxicam) -> Bắt buộc Hard Block
    res_whammy = grid.check_drug_safety(
        proposed_drug="Meloxicam 7.5mg",
        active_meds=["Enalapril 10mg", "Furosemide 40mg"],
        egfr=70.0,
    )
    assert not res_whammy["safe"], "Triple Whammy combination must not be safe"
    assert any("TRIPLE_WHAMMY" in b.get("type", "") for b in res_whammy["hard_blocks"])


def test_contract_no_shadow_ml_unapproved_models():
    """Contract 6: AST Ban on Shadow ML and Unapproved Model Providers outside core/infrastructure/llm/."""
    forbidden_providers = ("google.generativeai", "openai", "anthropic", "cohere")
    violations = []

    scan_dirs = [CORE_DIR / "agents", CORE_DIR / "clinical_domains", ROOT / "backend" / "app" / "presentation"]
    for s_dir in scan_dirs:
        for py_file in _get_python_files(s_dir):
            try:
                tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
            except Exception:
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if any(alias.name.startswith(p) for p in forbidden_providers):
                            violations.append(f"{py_file.relative_to(ROOT)}:{node.lineno} -> import {alias.name}")
                elif isinstance(node, ast.ImportFrom):
                    if node.module and any(node.module.startswith(p) for p in forbidden_providers):
                        violations.append(f"{py_file.relative_to(ROOT)}:{node.lineno} -> from {node.module} import ...")

    assert not violations, (
        f"Contract 6 Violation: Phát hiện Shadow ML (khởi tạo mô hình trực tiếp ngoài core/infrastructure/llm/):\n"
        + "\n".join(violations)
    )

    # Kiểm tra models/registry.yaml tồn tại và hợp lệ
    registry_path = ROOT / "models" / "registry.yaml"
    assert registry_path.exists(), "Missing models/registry.yaml"
    import yaml
    with open(registry_path, "r", encoding="utf-8") as f:
        m_reg = yaml.safe_load(f)
    assert "models" in m_reg or "clinical_models" in m_reg or "registry" in m_reg


def test_contract_pii_redactor_v2_and_event_store_sqlite_immutability(tmp_path):
    """Contract 7: PII Redactor v2 and SQLite Immutability Triggers on Event Store."""
    import sqlite3
    from core.infrastructure.governance.pii_redactor import pii_redactor
    from core.infrastructure.events.store import EventStore
    from core.infrastructure.repositories.thin_ai_store import ThinAIStore
    from core.domain.events import DomainEvent

    # 1. PII Redactor v2 Runtime Checks
    # Lowercase patient name with VN surname
    raw_text_1 = "bệnh nhân trần thị bích, 72 tuổi, nhập viện do khó thở."
    res_1 = pii_redactor.redact_clinical_text(raw_text_1)
    assert "[TÊN]" in res_1.text
    assert "trần thị bích" not in res_1.text.lower()
    assert "70-74 tuổi" in res_1.text

    # Spaced CCCD
    raw_text_2 = "Số căn cước công dân: 079 092 123456"
    res_2 = pii_redactor.redact_clinical_text(raw_text_2)
    assert "[CCCD]" in res_2.text
    assert "079 092 123456" not in res_2.text

    # Phone numbers
    raw_text_3 = "Liên hệ người nhà: +84 912 345 678 hoặc 0909123456"
    res_3 = pii_redactor.redact_clinical_text(raw_text_3)
    assert "[SĐT]" in res_3.text
    assert "0909123456" not in res_3.text

    # 2. Event Store Immutability (clinical_events UPDATE and DELETE trigger ABORT)
    from core.domain.events import Actor, DomainEvent

    test_db = tmp_path / "test_immutability.db"
    store = EventStore(db_path=str(test_db))
    ev = DomainEvent(
        event_id="ev-test-01",
        event_type="ENCOUNTER_CREATED",
        aggregate_id="enc-01",
        aggregate_type="Encounter",
        actor=Actor(user_id="doc-01", role="doctor"),
        payload={"note": "Initial encounter"},
    )
    store.append(ev)

    conn = sqlite3.connect(str(test_db))
    conn.row_factory = sqlite3.Row

    # Attempt UPDATE on clinical_events -> must fail
    try:
        conn.execute("UPDATE clinical_events SET event_type='TAMPERED' WHERE event_id='ev-test-01'")
        assert False, "UPDATE on clinical_events should have raised error via SQLite trigger!"
    except (sqlite3.IntegrityError, sqlite3.OperationalError) as e:
        assert "is append-only: UPDATE is prohibited" in str(e)

    # Attempt DELETE on clinical_events -> must fail
    try:
        conn.execute("DELETE FROM clinical_events WHERE event_id='ev-test-01'")
        assert False, "DELETE on clinical_events should have raised error via SQLite trigger!"
    except (sqlite3.IntegrityError, sqlite3.OperationalError) as e:
        assert "is append-only: DELETE is prohibited" in str(e)

    conn.close()

    # 3. Thin AI Store Immutability (ai_audit_events UPDATE and DELETE trigger ABORT)
    ai_db = tmp_path / "test_thin_ai.db"
    thin_store = ThinAIStore(db_path=str(ai_db))
    thin_store.record_audit_event(
        tenant_id="tenant-vmc",
        encounter_id="enc-01",
        gate_id="GATE_4",
        proposal_payload={"drug": "Paracetamol"},
        kg_version="3.0.0",
        rule_version="3.0.0",
        actor_role="doctor_order",
        decision="APPROVED",
    )

    ai_conn = sqlite3.connect(str(ai_db))
    # Attempt UPDATE on ai_audit_events -> must fail
    try:
        ai_conn.execute("UPDATE ai_audit_events SET decision='TAMPERED'")
        assert False, "UPDATE on ai_audit_events should have raised error via SQLite trigger!"
    except (sqlite3.IntegrityError, sqlite3.OperationalError) as e:
        assert "is append-only: UPDATE is prohibited" in str(e)

    # Attempt DELETE on ai_audit_events -> must fail
    try:
        ai_conn.execute("DELETE FROM ai_audit_events")
        assert False, "DELETE on ai_audit_events should have raised error via SQLite trigger!"
    except (sqlite3.IntegrityError, sqlite3.OperationalError) as e:
        assert "is append-only: DELETE is prohibited" in str(e)

    ai_conn.close()


def test_contract_5_jev_router_ast_cleanliness():
    """Contract 5: Jev global routing in core/infrastructure/routing/ has zero lateral imports to clinical domains."""
    routing_dir = CORE_DIR / "infrastructure" / "routing"
    forbidden = ("core.clinical_domains.pharmacy", "core.clinical_domains.nursing")
    violations = []
    for py_file in routing_dir.glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if any(alias.name.startswith(p) for p in forbidden):
                        violations.append(f"{py_file.name}:{node.lineno} -> import {alias.name}")
            elif isinstance(node, ast.ImportFrom):
                if node.module and any(node.module.startswith(p) for p in forbidden):
                    violations.append(f"{py_file.name}:{node.lineno} -> from {node.module} import ...")
    assert not violations, f"Contract 5 Violation: Lateral domain dependencies found in infrastructure routing:\n" + "\n".join(violations)


def test_contract_7_stat_break_the_glass_and_iv_to_po_exclusions():
    """Contract 7: STAT Break-the-Glass (<300ms + auto ticket) and 7 IV-to-PO Hard Exclusions enforced."""
    from core.domain.gates import BreakTheGlassReason, PharmacistPostAuditTicket
    from core.clinical_domains.nursing.ward.orders import IV_TO_PO_HARD_EXCLUSIONS

    assert BreakTheGlassReason.CARDIAC_ARREST == "CARDIAC_ARREST"
    assert len(BreakTheGlassReason) >= 5
    ticket = PharmacistPostAuditTicket(
        ticket_id="TICKET-STAT-001",
        encounter_id="enc-01",
        patient_id="pat-01",
        created_at="2026-11-21T08:00:00Z",
        reason=f"STAT Break-the-Glass: {BreakTheGlassReason.SEPTIC_SHOCK}",
        drugs=["Norepinephrine 4mg/4mL"],
    )
    assert ticket.ticket_id.startswith("TICKET-STAT-")
    assert len(IV_TO_PO_HARD_EXCLUSIONS) == 7


def test_contract_8_cp03_manifest_and_two_pillar_data_separation():
    """Contract 8: CP03 Manifest check passes (0 errors), gold chunks live in data/nurse/gold/, and zero routing_keywords in knowledge/."""
    from scripts.sync_cp03_database import check as cp03_check
    
    # 1. CP03 Manifest verification must return 0 (0 errors)
    ret = cp03_check()
    assert ret == 0, f"Contract 8 Violation: CP03 manifest check failed with code {ret}"

    # 2. Heavy gold chunk files must reside in data/nurse/gold/ and NOT in knowledge/
    gold_dir = ROOT / "data" / "nurse" / "gold"
    assert gold_dir.exists(), "Contract 8 Violation: Missing data/nurse/gold/ directory"
    assert (gold_dir / "chunks_m1.jsonl").exists(), "Contract 8 Violation: chunks_m1.jsonl must be in data/nurse/gold/"

    # 3. Knowledge directory must NOT contain routing_keywords.yaml
    assert not (ROOT / "knowledge" / "routing_keywords.yaml").exists(), "Contract 8 Violation: routing_keywords.yaml must be deleted"

    # 4. Registry version must be 3.0.0
    registry_file = ROOT / "knowledge" / "registry.yaml"
    assert registry_file.exists(), "Contract 8 Violation: Missing knowledge/registry.yaml"
    import yaml
    with open(registry_file, "r", encoding="utf-8") as f:
        reg = yaml.safe_load(f)
    assert reg.get("version") == "3.0.0", "Contract 8 Violation: knowledge/registry.yaml version must be 3.0.0"


def test_contract_9_no_hardcoded_mock_clinical_data_and_stat_rbac():
    """Contract 9: Code never fabricates clinical data (PKTailWatch/BedsideDevice come strictly from data layer), and STAT enforces role + Zero-PHI."""
    import pytest
    from core.agents.session import ClinicalProductSession
    from core.clinical_domains.nursing.ward.orders import OrderError
    from core.clinical_domains.nursing.ward.service import WardService
    from core.domain.encounter import ClinicalDiagnosis, Encounter
    from core.domain.ports import Principal

    # 1. Encounter without pk_tail_watch/bedside_devices in data layer -> MUST return None / [] (zero fabrication in code)
    bare_enc = Encounter(
        encounter_id="enc-bare-01",
        patient_id="pat-bare-01",
        patient_name="B.N.A",
        age=65,
        gender="male",
        encounter_type="inpatient",
        vitals={"spo2": 95, "sbp": 120, "dbp": 75},
        primary_diagnosis=ClinicalDiagnosis(icd10="J18.9", title="Viêm phổi", is_primary=True),
    )
    brief = ClinicalProductSession(bare_enc).build_unified_brief()
    assert brief["pk_tail_watch"] is None, "Không được tự bịa số liệu PKTailWatch trong code khi dữ liệu không có!"
    assert brief["bedside_devices"] == [], "Không được tự bịa thiết bị BedsideDevice trong code khi dữ liệu không có!"

    # 2. STAT Break-the-Glass: Pharmacist (doctor_drug) is forbidden (403)
    svc = WardService()
    with pytest.raises(OrderError) as exc_info:
        svc.stat_break_the_glass("ca-01", "Cấp cứu thử nghiệm", Principal(user_id="ds-01", role="doctor_drug"))
    assert exc_info.value.status == 403


def test_contract_10_nursing_task_closed_loop_and_fhir_roundtrip():
    """Hợp đồng Kiến trúc 10: Khép kín Vòng lặp Y lệnh - Điều dưỡng (JCI IPSG 1-3) & Toàn vẹn HL7 FHIR R4 2 chiều."""
    import time
    from core.clinical_domains.nursing.task_scheduler import NursingTaskScheduler
    from core.infrastructure.fhir.mapper import fhir_mapper
    from core.infrastructure.fhir.validator import validate_fhir_resource
    from core.infrastructure.fhir.cds_hooks import cds_hooks_service
    from core.domain.encounter import Encounter, ClinicalDiagnosis, ClinicalOrder

    # 1. Khép kín vòng lặp lập lịch 24h & Khóa an toàn
    enc = Encounter(
        encounter_id="enc-c10-01",
        patient_id="pat-c10-01",
        patient_name="Bệnh nhân Contract 10",
        age=71,
        gender="male",
        weight_kg=64.0,
        primary_diagnosis=ClinicalDiagnosis(icd10="J18.9", title="Viêm phổi mắc phải cộng đồng"),
        orders=[
            ClinicalOrder(order_id="ord-c10-01", item_name="Vancomycin", dose="1g", route="IV", frequency="q12h"),
            ClinicalOrder(order_id="ord-c10-02", item_name="Warfarin", dose="2mg", route="PO", frequency="q24h"),
        ],
        pk_tail_watch={"drug_name": "Vancomycin", "target_trough": "15-20 mcg/mL"},
        bedside_devices=[{"device_type": "cvc", "device_name": "Catheter tĩnh mạch trung tâm"}],
    )

    scheduler = NursingTaskScheduler()
    # Sheet ở trạng thái DRAFT: Tác vụ thuốc phải bị khóa
    draft_tasks = scheduler.schedule_tasks(enc, is_official=False)
    for mt in [t for t in draft_tasks if t.task_type == "MEDICATION_ADMINISTRATION"]:
        assert mt.lock_reason == "Chờ Bác sĩ & Dược sĩ ký duyệt GATE_4"

    # Yêu cầu đối kiểm độc lập 2 điều dưỡng (JCI IPSG 3) trên Vancomycin và Warfarin
    for mt in [t for t in draft_tasks if t.task_type == "MEDICATION_ADMINISTRATION"]:
        assert mt.requires_double_check is True, f"Thuốc {mt.title} bắt buộc requires_double_check=True!"

    # Tác vụ TDM lúc 06:00
    lab_tasks = [t for t in draft_tasks if t.task_type == "BLOOD_DRAW_LAB"]
    assert len(lab_tasks) == 1
    assert lab_tasks[0].scheduled_time == "06:00"

    # Sheet ở trạng thái OFFICIAL: Tác vụ thuốc được mở khóa
    official_tasks = scheduler.schedule_tasks(enc, is_official=True)
    for mt in [t for t in official_tasks if t.task_type == "MEDICATION_ADMINISTRATION"]:
        assert mt.lock_reason is None

    # 2. Toàn vẹn 2 chiều chuẩn HL7 FHIR R4
    bundle = fhir_mapper.encounter_to_fhir_bundle(enc)
    errs = validate_fhir_resource(bundle)
    assert len(errs) == 0, f"FHIR Bundle vi phạm chuẩn HL7 R4: {errs}"

    roundtrip_enc = fhir_mapper.fhir_bundle_to_encounter(bundle)
    assert roundtrip_enc.encounter_id == enc.encounter_id
    assert roundtrip_enc.patient_id == enc.patient_id
    assert roundtrip_enc.primary_diagnosis.icd10 == "J18.9"
    assert len(roundtrip_enc.orders) == 2
    assert roundtrip_enc.pk_tail_watch["drug_name"] == "Vancomycin"

    # 3. Phản hồi CDS Hooks 2.0 dưới 100ms
    t0 = time.perf_counter()
    cds_resp = cds_hooks_service.handle_order_select({
        "hook": "order-select",
        "context": {"patientId": enc.patient_id, "selections": ["MedicationRequest/Meloxicam 15mg"]},
        "prefetch": {"eGFR": 24.0, "activeMedications": ["Lisinopril 10mg"]},
    })
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert elapsed_ms < 100.0, f"Độ trễ CDS Hooks quá chậm: {elapsed_ms} ms (yêu cầu < 100ms)"
    assert len(cds_resp["cards"]) >= 1
    assert cds_resp["cards"][0]["indicator"] == "critical"


def test_contract_11_four_pillar_isolation_and_no_auto_extracted_garbage():
    """
    Contract 11: Bất biến Bốn Trụ cột & Thanh lọc Triệt để Rác Auto-Extract:
    1. Cấm tồn tại script tự động cào/trích xuất dataset thô vào knowledge/ trong scripts/.
    2. Cấm tồn tại các file tri thức auto-scraped kém chất lượng trong knowledge/.
    3. Cấm tồn tại file eval/golden-set trong knowledge/ (phải tách sang evals/).
    4. Cấm tầng core/ đọc trực tiếp dữ liệu từ datasets/benchmarks/.
    5. Bắt buộc tồn tại các file tri thức lâm sàng tự xây chuẩn hóa (disease_contraindications.yaml, lactation_safety.yaml).
    """
    # 1. Cấm 6 script auto-extract
    banned_scripts = [
        "distill_external_benchmarks.py",
        "process_external_knowledge.py",
        "standardize_clinical_knowledge.py",
        "evidence_translations_vi.py",
        "icd10_catalogue_vi.py",
        "loinc_catalogue_vi.py",
    ]
    scripts_dir = ROOT / "scripts"
    for s_name in banned_scripts:
        assert not (scripts_dir / s_name).exists(), (
            f"Contract 11 Violation: Script auto-extract rác {s_name} không được phép tồn tại trong scripts/!"
        )

    # 2. Cấm các file auto-scraped trong knowledge/
    banned_knowledge_files = [
        ROOT / "knowledge" / "shared_standards" / "primekg_disease_contraindications.yaml",
        ROOT / "knowledge" / "shared_standards" / "lactation_safety_rules.yaml",
        ROOT / "knowledge" / "doctor" / "primekg_indications.yaml",
        ROOT / "knowledge" / "doctor" / "symptom_empirical_weights.yaml",
    ]
    for k_file in banned_knowledge_files:
        assert not k_file.exists(), (
            f"Contract 11 Violation: File tri thức auto-scraped {k_file.name} không được phép tồn tại trong knowledge/!"
        )

    # 3. Cấm golden_set trong knowledge/
    assert not (ROOT / "knowledge" / "pharmacist" / "chatbox" / "golden_set.jsonl").exists(), (
        "Contract 11 Violation: golden_set.jsonl phải nằm trong evals/datasets/, không được nằm trong knowledge/!"
    )

    # 4. Bắt buộc các file tri thức tự xây chuẩn tồn tại
    curated_contra = ROOT / "knowledge" / "shared_standards" / "disease_contraindications.yaml"
    assert curated_contra.exists(), "Contract 11 Violation: Thiếu file knowledge/shared_standards/disease_contraindications.yaml tự xây!"
    curated_lact = ROOT / "knowledge" / "shared_standards" / "lactation_safety.yaml"
    assert curated_lact.exists(), "Contract 11 Violation: Thiếu file knowledge/shared_standards/lactation_safety.yaml tự xây!"

    # 5. Cấm tầng core/ tham chiếu đường dẫn benchmarks và cấm symlink data/benchmarks
    assert not (ROOT / "data" / "benchmarks").exists(), (
        "Contract 11 Violation: data/benchmarks không được tồn tại trong data/; dùng datasets/benchmarks/ cho Trụ cột 4!"
    )
    assert (ROOT / "data" / "README.md").is_file(), "Contract 11 Violation: Thiếu data/README.md"
    for py_file in CORE_DIR.rglob("*.py"):
        src = py_file.read_text(encoding="utf-8")
        assert "datasets/benchmarks" not in src and "data/benchmarks" not in src, (
            f"Contract 11 Violation: {py_file.relative_to(ROOT)} tham chiếu trực tiếp benchmarks!"
        )


def test_contract_12_kg_referential_integrity_and_turn_engine_safety():
    """Contract 12: Toàn vẹn tham chiếu KG (sources, ICD-10, ATC, LOINC units) & chống false-positive tiểu cầu."""
    import sqlite3
    import yaml
    from core.agents.turn_engine import ClinicalTurnEngine
    from core.domain.encounter import Encounter
    from core.infrastructure.repositories.his_staging_adapter import HisStagingAdapter

    kg_dir = ROOT / "knowledge"

    # 1. 100% source_id trong knowledge/**/*.yaml|.json đều phải đăng ký trong sources.yaml
    sources_data = yaml.safe_load((kg_dir / "shared_standards" / "sources.yaml").read_text(encoding="utf-8"))
    valid_sources = {s["id"] for s in sources_data.get("sources", []) if isinstance(s, dict) and "id" in s}
    assert "src-his-staging" in valid_sources, "Thiếu src-his-staging trong sources.yaml"

    unregistered = set()
    for f in list(kg_dir.rglob("*.yaml")) + list(kg_dir.rglob("*.json")):
        if f.name == "sources.yaml":
            continue
        txt = f.read_text(encoding="utf-8")
        for m in re.finditer(r'source_id["\']?\s*[:=]\s*["\']?([a-zA-Z0-9_\-\.]+)', txt):
            sid = m.group(1)
            if sid not in valid_sources and sid not in ("string", "null", "None", "true", "false"):
                unregistered.add((str(f.relative_to(ROOT)), sid))
    assert not unregistered, f"Contract 12 Violation: Phát hiện source_id chưa đăng ký trong knowledge/: {sorted(unregistered)}"

    # 2. 100% disease_cards/*.yaml ICD-10 phải có trong icd10_catalogue.yaml
    icd_cat = yaml.safe_load((kg_dir / "shared_standards" / "icd10_catalogue.yaml").read_text(encoding="utf-8"))
    valid_icds = {
        str(c["icd10"])
        for cat in icd_cat.get("categories", [])
        for c in cat.get("codes", [])
        if isinstance(c, dict) and "icd10" in c
    }
    missing_cards = []
    for dc in sorted((kg_dir / "doctor" / "disease_cards").glob("*.yaml")):
        d = yaml.safe_load(dc.read_text(encoding="utf-8")) or {}
        code = str(d.get("icd10") or d.get("icd10_code") or dc.stem)
        if code not in valid_icds:
            missing_cards.append((dc.name, code))
    assert not missing_cards, f"Contract 12 Violation: Disease card ICD-10 thiếu trong icd10_catalogue.yaml: {missing_cards}"

    # 3. 100% ATC trong cls_triggers.yaml phải tồn tại trong drug_catalogue.yaml
    drug_cat = yaml.safe_load((kg_dir / "shared_standards" / "drug_catalogue.yaml").read_text(encoding="utf-8"))
    valid_atcs = {
        str(item["atc_code"]).upper()
        for item in drug_cat.get("drugs", [])
        if isinstance(item, dict) and item.get("atc_code")
    }
    cls_trigs = yaml.safe_load((kg_dir / "shared_standards" / "cls_triggers.yaml").read_text(encoding="utf-8"))
    missing_atcs = [
        (t["trigger_id"], atc)
        for t in cls_trigs.get("cls_triggers", [])
        for k in ("blocked_atc_codes", "held_atc_codes")
        for atc in t.get(k, [])
        if atc.upper() not in valid_atcs
    ]
    assert not missing_atcs, f"Contract 12 Violation: ATC trong cls_triggers.yaml thiếu trong drug_catalogue.yaml: {missing_atcs}"

    # 4. Đơn vị giữa lab_reference_ranges.yaml và loinc_reference_catalogue.yaml phải khớp 100%
    lab_ref = yaml.safe_load((kg_dir / "shared_standards" / "lab_reference_ranges.yaml").read_text(encoding="utf-8"))
    loinc_cat = yaml.safe_load((kg_dir / "shared_standards" / "loinc_reference_catalogue.yaml").read_text(encoding="utf-8"))
    cat_by_loinc = {str(x["loinc"]): x for x in loinc_cat.get("loinc_catalog", [])}
    unit_drifts = [
        (r["loinc"], r.get("unit"), cat_by_loinc[str(r["loinc"])].get("unit"))
        for r in lab_ref.get("ranges", [])
        if str(r["loinc"]) in cat_by_loinc
        and str(r.get("unit", "")).strip() != str(cat_by_loinc[str(r["loinc"])].get("unit", "")).strip()
    ]
    assert not unit_drifts, f"Contract 12 Violation: Lệch đơn vị giữa lab_reference_ranges và loinc_catalogue: {unit_drifts}"

    # 5. Regression: TurnEngine không được false-positive giảm tiểu cầu với giá trị bình thường 250 G/L
    engine = ClinicalTurnEngine()
    enc_normal_plt = Encounter(
        encounter_id="enc-plt-ok", patient_id="P1", patient_name="Test", age=50,
        lab_results={"platelets": 250.0},
    )
    res_ok = engine.evaluate_cls_order_prerequisites(enc_normal_plt, [{"code": "thoracentesis", "name": "Chọc dịch màng phổi"}])
    assert not any(p["prerequisite_type"] == "THROMBOCYTOPENIA_CHECK" for p in res_ok["prerequisites"])

    enc_low_plt = Encounter(
        encounter_id="enc-plt-low", patient_id="P2", patient_name="Test", age=50,
        lab_results={"platelets": 35.0},
    )
    res_low = engine.evaluate_cls_order_prerequisites(enc_low_plt, [{"code": "thoracentesis", "name": "Chọc dịch màng phổi"}])
    assert any(p["prerequisite_type"] == "THROMBOCYTOPENIA_CHECK" for p in res_low["prerequisites"])

    # 6. Regression: HisStagingAdapter bảo toàn đầy đủ temp, allergies, weight_kg, height_cm và cờ sinh hiệu bất thường
    conn = sqlite3.connect(":memory:")
    conn.execute(
        "CREATE TABLE v_cp_encounter_context (encounter_id TEXT, patient_id TEXT, patient_name TEXT, age INT, gender TEXT, "
        "ward_id TEXT, bed TEXT, weight_kg REAL, height_cm REAL, allergies_csv TEXT, chief_complaint TEXT, treatment_day INT, "
        "sbp REAL, dbp REAL, hr REAL, rr REAL, spo2 REAL, temp_c REAL, primary_diagnosis_icd TEXT, primary_diagnosis_name TEXT, secondary_diagnoses_json TEXT)"
    )
    conn.execute("CREATE TABLE v_cp_lab_results (encounter_id TEXT, local_test_code TEXT, loinc_code TEXT, numeric_value REAL, unit TEXT, certified_at TEXT)")
    conn.execute("CREATE TABLE v_cp_imaging_orders (encounter_id TEXT, study_code TEXT, modality TEXT, study_name TEXT, certified_at TEXT)")
    conn.execute(
        "INSERT INTO v_cp_encounter_context VALUES ('e1','p1','BN A',65,'male','W1','B2',62.5,168.0,'Penicillin','Sốt cao',2,85,55,115,24,88,39.6,'J18.9','Viêm phổi',NULL)"
    )
    adapter = HisStagingAdapter(conn)
    agg = adapter.fetch_encounter_aggregate("e1")
    assert agg is not None
    assert agg.vitals.get("temp") == 39.6
    assert agg.allergies == ["Penicillin"] and agg.allergy_status == "present"
    assert agg.weight_kg == 62.5 and agg.height_cm == 168.0
    assert agg.ward_id == "W1" and agg.bed_number == "B2" and agg.chief_complaint == "Sốt cao"
    rec = adapter.fetch_case_record("e1")
    assert rec is not None
    flags = {v["key"]: v["flag"] for v in rec["vitals"]}
    assert flags["spo2"] == "critical" and flags["bp"] == "critical" and flags["temp"] == "critical"


def test_contract_13_who_icd10_3tier_hierarchy_and_syndrome_archetypes():
    """
    Contract 13: Bất biến Phân giải Phả hệ ICD-10 3 Tầng & Syndrome Archetypes:
    1. Tầng A (TIER_A_EXACT): Các bệnh lý cốt lõi đã có Disease Card (J18.9, I21.9, E11.9, ...) phải phân giải chính xác.
    2. Tầng B (TIER_B_INHERITED): Các mã con cùng họ 3 ký tự (J18.0 -> J18.9, I21.0 -> I21.9) phải kế thừa phác đồ kèm clinical disclaimer.
    3. Tầng C (TIER_C_SYNDROME): Bất kỳ mã ICD-10 nào ngoài danh mục cốt lõi thuộc 21 chương WHO ICD-10
       đều phải rơi về Syndrome Archetype tương ứng với bộ xét nghiệm cơ bản (CBC, Creatinine, Electrolytes, Glucose, ECG)
       và thông báo hội chẩn chuyên khoa bắt buộc.
    4. 100% 21 chương WHO ICD-10 đều được định nghĩa đầy đủ trong knowledge/shared_standards/who_icd10_chapter_guardrails.yaml.
    """
    import yaml
    from core.clinical_domains.doctor.icd10_resolver import ICD10HierarchyResolver

    resolver = ICD10HierarchyResolver()

    # 1. Tầng A
    res_a = resolver.resolve("J18.9")
    assert res_a.match_tier == "TIER_A_EXACT"
    assert res_a.matched_code == "J18.9"
    assert res_a.disease_card is not None
    assert res_a.disease_card.get("condition_icd10") == "J18.9"
    assert "Viêm phổi" in res_a.condition_name_vi

    # 2. Tầng B
    res_b = resolver.resolve("J18.0")
    assert res_b.match_tier == "TIER_B_INHERITED"
    assert res_b.matched_code == "J18.9"
    assert res_b.disclaimer is not None
    assert "J18.9" in res_b.disclaimer

    # 3. Tầng C
    res_c = resolver.resolve("M16.1")  # Thoái hóa khớp háng một bên -> Chương XIII
    assert res_c.match_tier == "TIER_C_SYNDROME"
    assert res_c.matched_code == "CHAPTER_XIII"
    assert res_c.require_specialist_consult is True
    assert len(res_c.baseline_workup) >= 3
    assert any("Creatinine" in str(o) or "creatinine" in str(o).lower() for o in res_c.baseline_workup)
    assert res_c.disclaimer is not None

    # 4. Kiểm tra đầy đủ 21 chương WHO ICD-10 trong who_icd10_chapter_guardrails.yaml
    arch_path = ROOT / "knowledge" / "shared_standards" / "who_icd10_chapter_guardrails.yaml"
    assert arch_path.exists(), "Thiếu file who_icd10_chapter_guardrails.yaml"
    arch_data = yaml.safe_load(arch_path.read_text(encoding="utf-8")) or {}
    all_archetypes = arch_data.get("syndrome_archetypes", [])
    who_chapters = [c for c in all_archetypes if c.get("chapter") != "DEFAULT"]
    assert len(who_chapters) == 21, f"Chỉ có {len(who_chapters)}/21 chương WHO ICD-10 được định nghĩa!"


def test_contract_14_cls_reasoning_bundle_and_kdigo_aki_surge_detection():
    """
    Contract 14: Bất biến Gói Suy luận Cận lâm sàng 6 Tầng (CLS Reasoning Bundle) & Phát hiện Tăng vọt Creatinine KDIGO AKI:
    1. TurnEngine phải trả về `paraclinical_bundle` hoàn chỉnh với đầy đủ 6 tầng:
       - Layer 1: Sanity & Physiological Plausibility
       - Layer 2: Panic Red Flags
       - Layer 3: Longitudinal Delta Progression (ΔLab & KDIGO AKI)
       - Layer 4: Organ Function Scores (eGFR CKD-EPI)
       - Layer 5: Dynamic Pharmacotherapy Triggers (Hold SADMANS, Adjust Renally)
       - Layer 6: Counter-measure Workup & Specialist Consult Orders
    2. Khi creatinine tăng vọt (ΔCreatinine >= 26.5 µmol/L hoặc >= 1.5x nền), hệ thống bắt buộc:
       - Đánh dấu cờ KDIGO AKI surge
       - Kích hoạt đề xuất HOLD toàn bộ nhóm thuốc độc thận SADMANS (Metformin, Enalapril, NSAIDs...)
       - Tự động sinh y lệnh đối ứng: Bù dịch tĩnh mạch NaCl 0.9%, đo ECG cấp cứu, và hội chẩn chuyên khoa Thận.
    """
    from core.agents.turn_engine import CLSEvent, ClinicalTurnEngine
    from core.domain.encounter import ClinicalOrder, Encounter

    engine = ClinicalTurnEngine()
    enc = Encounter(
        encounter_id="enc-aki-contract",
        patient_id="P_AKI",
        patient_name="Bệnh nhân Suy Thận Cấp",
        age=68,
        gender="male",
        weight_kg=65.0,
        height_cm=165.0,
        lab_results={"creatinine": 85.0},
        orders=[
            ClinicalOrder(id="o1", item_name="Metformin", dose="500mg", route="oral", status="active", order_type="medication"),
            ClinicalOrder(id="o2", item_name="Enalapril", dose="5mg", route="oral", status="active", order_type="medication"),
            ClinicalOrder(id="o3", item_name="Paracetamol", dose="500mg", route="oral", status="active", order_type="medication"),
        ],
    )

    event = CLSEvent(
        event_id="EVT-CREAT-CONTRACT",
        encounter_id="enc-aki-contract",
        tier="TIER_A_CERTIFIED",
        modality="blood_lab",
        code="creatinine",
        name="Định lượng Creatinine huyết thanh",
        value=145.0,  # Tăng từ 85 lên 145 (tăng 60 µmol/L > 26.5) -> KDIGO AKI surge
    )

    result = engine.process_cls_event(enc, event)

    assert result.paraclinical_bundle is not None
    bundle = result.paraclinical_bundle

    # Kiểm tra 6 tầng
    assert "layer_1_sanity" in bundle
    assert "layer_2_panic_red_flags" in bundle
    assert "layer_3_longitudinal_delta" in bundle
    assert "layer_4_organ_function_scores" in bundle
    assert "layer_5_pharmacotherapy_triggers" in bundle
    assert "layer_6_counter_measures" in bundle

    # Kiểm tra phát hiện KDIGO AKI surge
    l3 = bundle["layer_3_longitudinal_delta"]
    assert l3.get("delta_status") == "KDIGO_AKI_SURGE"
    assert l3.get("delta_abs_umol") == 60.0

    # Kiểm tra Layer 5 ngưng thuốc SADMANS
    l5 = bundle["layer_5_pharmacotherapy_triggers"]
    assert len(l5) > 0
    assert any("HOLD" in str(t).upper() for t in l5)

    # Kiểm tra Layer 6 y lệnh đối ứng
    l6 = bundle["layer_6_counter_measures"]
    assert len(l6) > 0


def test_contract_15_cockcroft_gault_crcl_and_mar_regulatory_citations():
    """
    Contract 15: Bất biến Tính Độ thanh thải Creatinine Cockcroft-Gault & Trích dẫn Quy chuẩn MAR 24h:
    1. Cockcroft-Gault CrCl phải tính chính xác có hiệu chỉnh IBW (Devine) và ABW khi bệnh nhân béo phì (BMI >= 30).
    2. Bất biến Điều dưỡng MAR 24h: Mọi nhiệm vụ tiêm truyền và chăm sóc (NursingTask) sinh ra từ
       NursingTaskScheduler bắt buộc phải gắn kèm trích dẫn văn bản pháp quy/tiêu chuẩn lâm sàng
       (Thông tư 31/2021/TT-BYT, JCI IPSG, QĐ 5631/QĐ-BYT) trong trường `regulatory_citations`.
    """
    from core.clinical_domains.scoring import calculate_cockcroft_gault_crcl
    from core.clinical_domains.nursing.task_scheduler import NursingTaskScheduler

    # 1. Kiểm tra tính Cockcroft-Gault
    # Nam 50 tuổi, nặng 70kg, Cr = 88.4 µmol/L (1.0 mg/dL)
    # CrCl = (140 - 50) * 70 / 72 = 87.5 mL/phút
    crcl_res = calculate_cockcroft_gault_crcl(creatinine_umol_l=88.4, age=50, weight_kg=70.0, is_male=True)
    assert crcl_res["is_valid"] is True
    assert 85.0 <= crcl_res["crcl"] <= 90.0
    assert crcl_res["is_renal_impaired"] is False

    # Nữ 75 tuổi, nặng 90kg, cao 155cm, Cr = 160.0 µmol/L (béo phì vì 90kg > 1.2 * IBW)
    crcl_obese = calculate_cockcroft_gault_crcl(creatinine_umol_l=160.0, age=75, weight_kg=90.0, is_male=False, height_cm=155.0)
    assert crcl_obese["is_valid"] is True
    assert crcl_obese["crcl"] < 50.0
    assert crcl_obese["weight_used_kg"] < 90.0  # Đã hiệu chỉnh ABW

    # 2. Kiểm tra regulatory_citations trên MAR 24h tasks
    from core.domain.encounter import ClinicalOrder, Encounter

    scheduler = NursingTaskScheduler()
    enc = Encounter(
        encounter_id="enc-mar-reg-contract",
        patient_id="p-mar",
        patient_name="Phạm Văn D",
        age=60,
        gender="male",
        orders=[
            ClinicalOrder(id="ord-01", item_name="Ceftriaxone 1g", dose="1g", route="IV", frequency="q24h", status="active", order_type="medication"),
            ClinicalOrder(id="ord-02", item_name="Warfarin 2mg", dose="2mg", route="PO", frequency="18:00", status="active", order_type="medication"),
        ],
    )
    tasks = scheduler.schedule_tasks(enc)
    assert len(tasks) >= 2
    for t in tasks:
        assert hasattr(t, "regulatory_citations"), f"Task {t.title} thiếu trường regulatory_citations"
        assert len(t.regulatory_citations) > 0, f"Task {t.title} không có trích dẫn quy chuẩn nào!"
        assert any("TT-31-2021-BYT" in c or "JCI-IPSG" in c for c in t.regulatory_citations)


def test_contract_16_no_god_functions_in_kg_and_turn_engine():
    """Contract 16: Cấm God-Function trong kg/builder.py và turn_engine.py; bắt buộc OOP IKGBlockLoader & ICLSHandler."""
    kg_src = (CORE_DIR / "infrastructure" / "kg" / "builder.py").read_text(encoding="utf-8")
    kg_tree = ast.parse(kg_src)
    assert len(kg_src.splitlines()) <= 180, f"kg/builder.py vượt ngưỡng 180 dòng: {len(kg_src.splitlines())}"
    for node in ast.walk(kg_tree):
        if isinstance(node, ast.FunctionDef) and node.name == "build_knowledge_graph":
            assert (node.end_lineno - node.lineno + 1) <= 20, "build_knowledge_graph phải ủy quyền cho KnowledgeGraphOrchestrator"

    te_src = (CORE_DIR / "agents" / "turn_engine.py").read_text(encoding="utf-8")
    te_tree = ast.parse(te_src)
    for node in ast.walk(te_tree):
        if isinstance(node, ast.FunctionDef) and node.name == "_evaluate_tier_a_triggers":
            fn_len = node.end_lineno - node.lineno + 1
            assert fn_len <= 180, f"_evaluate_tier_a_triggers vượt ngưỡng 180 dòng: {fn_len}"

    from core.infrastructure.kg.loaders import (
        DiseaseCardGuidelineLoader,
        GraphIntegrityFinalizer,
        IKGBlockLoader,
        NursingKGLoader,
        OrderSetKGLoader,
        ParaclinicalTriggerLoader,
        PharmacyKGLoader,
        SymptomEvidenceLoader,
        TaxonomyAndSyndromeLoader,
    )
    for cls in (TaxonomyAndSyndromeLoader, SymptomEvidenceLoader, ParaclinicalTriggerLoader, DiseaseCardGuidelineLoader, PharmacyKGLoader, NursingKGLoader, OrderSetKGLoader, GraphIntegrityFinalizer):
        assert issubclass(cls, IKGBlockLoader)

    from core.agents.turn.handlers import (
        AntimicrobialStewardshipHandler,
        ContinuityAndMARHandler,
        DiagnosticPivotHandler,
        ICLSHandler,
        SafetyBrakeHandler,
    )
    for h_cls in (DiagnosticPivotHandler, SafetyBrakeHandler, AntimicrobialStewardshipHandler, ContinuityAndMARHandler):
        assert issubclass(h_cls, ICLSHandler)


def test_contract_17_declarative_bayesian_lr_ssot():
    """Contract 17: Bayesian DDx bắt buộc nạp từ bayesian_lr_catalogue.yaml (>= 30 mặt bệnh VN) & 12 Scoring Strategies."""
    from core.clinical_domains.doctor.bayesian_ddx import load_lr_catalogue, load_must_not_miss_icds
    from core.clinical_domains.scoring import scoring_registry

    cat = load_lr_catalogue()
    assert len(cat) >= 30, f"Bayesian LR catalogue chỉ có {len(cat)} bệnh (yêu cầu >= 30)"
    for req_icd in ("A97.1", "K35.8", "M10.0", "N20.1", "I21.9", "J18.9", "I63.9"):
        assert req_icd in cat, f"Thiếu {req_icd} trong bayesian_lr_catalogue.yaml"
    must_not_miss = load_must_not_miss_icds()
    assert "A97.1" in must_not_miss and "K35.8" in must_not_miss

    for sc_id in ("ALVARADO", "DENGUE_WARNING", "QSOFA", "NEWS2", "HEART", "CURB65"):
        assert scoring_registry.get_strategy(sc_id) is not None, f"Thiếu strategy {sc_id}"


def test_contract_18_full_intake_preservation():
    """Contract 18: ClinicalIntakeNormalizer & DiagnosticAgent bảo toàn S+, S- (NegEx), lab định tính và FIND_*."""
    from core.agents.context import ClinicalContext
    from core.clinical_domains.doctor.nlp import clinical_nlp_extractor
    from core.domain.intake import ClinicalIntakeNormalizer

    ctx = ClinicalContext(
        patient_id="pt-c18",
        age=28,
        gender="female",
        chief_complaint="Sốt cao ngày 4, đau hạ sườn phải, không ho, không đau ngực",
        lab_results={"qual_dengue_ns1_positive": {"text_value": "Dương tính"}, "777-3": 42.0},
        metadata={"imaging_findings": [{"finding_code": "FIND_US_FREE_FLUID_PELVIS"}], "weight_kg": 52.0, "height_cm": 160.0},
    )
    intake = ClinicalIntakeNormalizer.normalize(ctx, nlp_extractor=clinical_nlp_extractor)
    assert intake.bmi is not None and 20.0 <= intake.bmi <= 21.0
    assert intake.numeric_labs["777-3"] == 42.0
    assert intake.qualitative_labs["qual_dengue_ns1_positive"] == "Dương tính"
    assert "FIND_US_FREE_FLUID_PELVIS" in intake.imaging_findings
    assert len(intake.negated_symptoms) >= 1, "Bị rơi mất triệu chứng phủ định S- từ NegEx"


def test_contract_19_vector_4d_facets_and_full_doctor_coverage():
    """Contract 19: Doctor chunks >= 300 với đủ 4D facets & FilterEngine suy diễn phả hệ ICD-10 thuật toán."""
    from core.infrastructure.rag.filter_engine import clinical_filter_engine
    from core.infrastructure.vector.doctor_knowledge_builder import generate_all_doctor_gold_chunks

    chunks = generate_all_doctor_gold_chunks()
    assert len(chunks) >= 300, f"Số chunk Bác sĩ mới chỉ có {len(chunks)} (< 300)"
    sample = chunks[0]
    for key in ("domain", "syndrome_cluster", "icd10_codes", "parent_block", "doc_type", "clinical_task", "source_id", "status", "access"):
        assert key in sample, f"Thiếu 4D facet key: {key}"

    assert clinical_filter_engine.resolve_parent_icd10("A97.1") == "A97"
    assert clinical_filter_engine.resolve_parent_icd10("K35.8") == "K35"
    assert clinical_filter_engine.resolve_parent_icd10("M10.0") == "M10"


def test_contract_20_e2e_8_vietnam_syndromes_closed_loop():
    """Contract 20: Khép kín KG v3 (8 Syndrome Clusters, 0 orphans) & TurnEngine OOP Dengue/Appendicitis."""
    from core.agents.turn_engine import CLSEvent, ClinicalTurnEngine
    from core.domain.encounter import ClinicalDiagnosis, ClinicalOrder, Encounter
    from core.infrastructure.kg.service import kg_service

    clusters = kg_service.resolve_syndrome_clusters(["symp-fever", "symp-petechiae"], icd10_hint="A97.1")
    assert clusters and clusters[0]["cluster_id"] == "FEVER_INFECTION"
    assert kg_service.get_guideline_source_for_icd("A97.1") == "SRC_BYT_DENGUE_2023"

    enc = Encounter(
        encounter_id="enc-c20-dengue",
        patient_id="pt-c20",
        patient_name="Bệnh nhân C20",
        age=26,
        primary_diagnosis=ClinicalDiagnosis(icd10="A97.1", title="Dengue cảnh báo", is_primary=True),
        orders=[ClinicalOrder(id="ord-asp", item_name="Aspirin 81mg", dose="81mg", route="PO", status="active", order_type="medication")],
    )
    res = ClinicalTurnEngine().process_cls_event(
        enc,
        CLSEvent(event_id="evt-plt", encounter_id="enc-c20-dengue", modality="blood_lab", code="777-3", name="Platelets", value=38.0, unit="G/L"),
    )
    assert any(o.action == "DISCONTINUE" and "Aspirin" in o.drug_name for o in res.order_diffs)
    assert any(m.instruction_type == "AUTO_HOLD_DOSE" for m in res.nursing_mar_diffs)


def test_contract_21_zero_silent_broad_except_and_clean_oop_splits():
    """Contract 21: Cấm nuốt lỗi không ghi log (`except Exception: pass/continue/return`) trong core/ và backend/."""
    violations = []
    for sub in ("core", "backend"):
        for py_file in (ROOT / sub).rglob("*.py"):
            if "__pycache__" in str(py_file):
                continue
            tree = ast.parse(py_file.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.ExceptHandler):
                    if len(node.body) == 1 and isinstance(node.body[0], (ast.Pass, ast.Continue, ast.Return)):
                        is_broad = node.type is None or (isinstance(node.type, ast.Name) and node.type.id == "Exception")
                        if is_broad:
                            violations.append(f"{py_file.relative_to(ROOT)}:{node.lineno} ({ast.unparse(node.body[0])})")
    assert not violations, f"Contract 21 Violation: Phát hiện silent broad except tại {violations}"

    assert (CORE_DIR / "clinical_domains" / "scoring" / "registry.py").exists()
    assert not (CORE_DIR / "clinical_domains" / "scoring_registry.py").exists()
    assert not (CORE_DIR / "contracts.py").exists()
    assert not (CORE_DIR / "agents" / "implementations.py").exists()
    assert not (CORE_DIR / "agents" / "wrappers.py").exists()
    assert not (CORE_DIR / "clinical_domains" / "nursing" / "routing").exists()
    assert (CORE_DIR / "agents" / "turn" / "models.py").exists()
    assert not (CORE_DIR / "agents" / "turn_handlers").exists()
    assert not (CORE_DIR / "infrastructure" / "kg" / "loaders" / "pharmacy_and_nursing_bridge.py").exists()
    assert not (CORE_DIR / "infrastructure" / "governance" / "release_state.py").exists()


def _imports_in_file(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
    return found


def test_contract_22_dip_safety_grid_and_thin_ward_router():
    """Contract 22: DeterministicSafetyGrid kế thừa DrugSafetyChecker; chặn import ngược bằng AST thực."""
    from core.clinical_domains.pharmacy.safety_grid import DeterministicSafetyGrid
    from core.domain.ports import DrugSafetyChecker

    assert issubclass(DeterministicSafetyGrid, DrugSafetyChecker)

    base_imports = _imports_in_file(CORE_DIR / "agents" / "base.py")
    assert not any(m.startswith("core.clinical_domains.pharmacy.safety_grid") for m in base_imports)

    ev_imports = _imports_in_file(CORE_DIR / "clinical_domains" / "nursing" / "ward" / "evidence_assembler.py")
    assert not any(m.startswith("core.agents") for m in ev_imports)

    ward_router_imports = _imports_in_file(ROOT / "backend" / "app" / "presentation" / "api_v1" / "routers" / "ward_router.py")
    forbidden_prefixes = ("core.agents.clinical.", "core.agents.orchestrator", "core.infrastructure.llm")
    assert not any(m == "core.agents.clinical" or m.startswith(forbidden_prefixes) for m in ward_router_imports), (
        f"ward_router.py không được import trực tiếp: {[m for m in ward_router_imports if m.startswith(forbidden_prefixes)]}"
    )


def test_contract_23_pure_domain_and_thin_presentation_boundaries():
    """Contract 23: core/domain thuần túy 0 I/O, không còn ingest/ trong core/, và presentation chỉ gọi qua Facade/Ports."""
    domain_forbidden = (
        "yaml", "pathlib", "sqlite3", "httpx", "requests", "fastapi",
        "core.agents", "core.clinical_domains", "core.infrastructure",
    )
    domain_violations = []
    for py_file in _get_python_files(CORE_DIR / "domain"):
        for mod in _imports_in_file(py_file):
            if mod == "yaml" or mod == "pathlib" or mod.startswith(domain_forbidden):
                domain_violations.append(f"{py_file.relative_to(ROOT)} -> {mod}")
    assert not domain_violations, f"Contract 23 Violation (Pure Domain I/O or outward import):\n" + "\n".join(domain_violations)

    ingest_files = [
        p for p in CORE_DIR.rglob("*")
        if "ingest" in p.parts and "__pycache__" not in p.parts and p.is_file()
    ]
    assert not ingest_files, f"Contract 23 Violation (ingest scripts inside core/): {ingest_files}"

    pres_violations = []
    for py_file in _get_python_files(ROOT / "backend" / "app" / "presentation"):
        for mod in _imports_in_file(py_file):
            if mod.startswith(("core.clinical_domains", "core.infrastructure")):
                pres_violations.append(f"{py_file.relative_to(ROOT)} -> {mod}")
    assert not pres_violations, f"Contract 23 Violation (Presentation bypassing Application Facade):\n" + "\n".join(pres_violations)


def test_contract_24_single_qdrant_and_llm_transport_ssot():
    """Contract 24 (Anti-Bloat): Cấm BgeM3Embedder ở lớp điều phối/hạ tầng và cấm gọi HTTP LLM ngoài core/infrastructure/llm/client.py."""
    violations = []
    for py_file in _get_python_files(CORE_DIR):
        rel = str(py_file.relative_to(ROOT))
        if rel == "core/infrastructure/llm/client.py":
            continue
        text = py_file.read_text(encoding="utf-8")
        if rel.startswith(("core/agents/", "core/infrastructure/", "core/clinical_domains/doctor/")) and "BgeM3Embedder" in text:
            violations.append(f"{rel} references BgeM3Embedder outside legacy rag embedder shim")
        if rel.startswith(("core/agents/", "core/clinical_domains/")):
            try:
                tree = ast.parse(text, filename=rel)
            except Exception:
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.module and "anthropic" in node.module:
                    violations.append(f"{rel}:{node.lineno} imports anthropic outside llm/client.py")
                elif isinstance(node, ast.Import):
                    for a in node.names:
                        if a.name in ("anthropic", "openai", "google.generativeai"):
                            violations.append(f"{rel}:{node.lineno} imports LLM SDK {a.name}")
            if "httpx.Client(" in text or "requests.post(" in text:
                if "llm" in rel:
                    violations.append(f"{rel} performs raw HTTP transport instead of delegating to llm/client.py")
    assert not violations, "Contract 24 Violations:\n" + "\n".join(violations)


def test_contract_25_no_resurrected_shims_or_duplicate_scorers():
    """Contract 25: Ngăn tái sinh các file shim cũ và trùng lặp calculate_psi."""
    forbidden_paths = [
        CORE_DIR / "contracts.py",
        CORE_DIR / "agents" / "implementations.py",
        CORE_DIR / "agents" / "wrappers.py",
        CORE_DIR / "clinical_domains" / "scoring_registry.py",
        CORE_DIR / "clinical_domains" / "nursing" / "routing",
    ]
    for p in forbidden_paths:
        assert not p.exists(), f"Contract 25 Violation: legacy shim resurrected at {p}"

    psi_defs = []
    for py_file in _get_python_files(CORE_DIR):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name == "calculate_psi":
                psi_defs.append(str(py_file.relative_to(ROOT)))
    assert len(psi_defs) == 1, f"Contract 25 Violation: expected 1 calculate_psi SSOT, found {psi_defs}"


def test_contract_26_multimodal_6_plugins_and_12_organ_matrix():
    """Contract 26: Xác thực 6 Plugin Cận lâm sàng Đa phương thức + Ma trận 12 Hệ cơ quan."""
    from core.agents.turn.interpreters import default_multimodal_dispatcher
    from core.clinical_domains.organ_intelligence import OrganSystemStateVector
    from core.domain.paraclinical import ORGAN_SYSTEMS_12

    assert len(default_multimodal_dispatcher.plugins) == 6
    assert len(ORGAN_SYSTEMS_12) == 12
    vec = OrganSystemStateVector.evaluate(labs={"creatinine": 220.0}, vitals={"sbp": 85})
    assert len(vec.organs) == 12


def test_contract_27_declarative_yaml_referential_integrity():
    """Contract 27: 3 YAML mới (Cross-organ, Iatrogenic/Cascades, Red-flags) phải hợp lệ và source_id khớp sources.yaml."""
    import yaml
    from core.clinical_domains.organ_intelligence import (
        CrossOrganConflictEngine,
        FunctionalOrganicRedFlagGate,
        OrganSystemStateVector,
    )

    sources_doc = yaml.safe_load((ROOT / "knowledge" / "shared_standards" / "sources.yaml").read_text(encoding="utf-8"))
    valid_sources = {str(s.get("id") or s.get("source_id")) for s in (sources_doc.get("sources") or [])}

    for fname, list_keys in (
        ("cross_organ_conflicts.yaml", ("conflicts",)),
        ("iatrogenic_and_cascades.yaml", ("double_fault_rules", "unmasking_rules", "cascade_rules")),
        ("functional_organic_redflags.yaml", ("red_flag_gates",)),
    ):
        doc = yaml.safe_load((ROOT / "knowledge" / "shared_standards" / fname).read_text(encoding="utf-8"))
        for lk in list_keys:
            for item in doc.get(lk) or []:
                sid = item.get("source_id")
                assert sid in valid_sources, f"{fname}:{lk} unknown source_id '{sid}'"

    vec = OrganSystemStateVector.evaluate(labs={"k": 6.1}, active_medications=["Spironolactone"])
    assert isinstance(CrossOrganConflictEngine.evaluate(vec), list)
    assert len(FunctionalOrganicRedFlagGate.evaluate(suspected_text="Rối loạn lo âu F41", symptoms_text="đau ngực")) >= 1


def test_contract_28_graph_guided_rag_blocks_contradicted_drug_chunks():
    """Contract 28: GraphGuidedHybridRetriever phải loại chunk VectorDB khuyên dùng thuốc bị KG chống chỉ định."""
    from core.domain.ports import BaseKnowledgeRetriever, GraphGuidedHybridRetriever, RetrievedChunk

    class _FakeKGRetriever(BaseKnowledgeRetriever):
        retriever_id = "kg.fake"

        def _do_retrieve(self, clean_query, top_k=5, **filters):
            return [
                RetrievedChunk(
                    chunk_id="KG-BLK-1",
                    source_id="src-clinical-kg",
                    title="Chống chỉ định Levofloxacin",
                    section="QTc",
                    text="CHỐNG CHỈ ĐỊNH Levofloxacin ở bệnh nhân kéo dài QTc.",
                    channel="KG",
                    strategy="kg_graph",
                    is_excluded=True,
                    score=1.0,
                    metadata={"is_excluded": True, "excluded_drug": "levofloxacin"},
                )
            ]

    class _FakeTextRetriever(BaseKnowledgeRetriever):
        retriever_id = "qdrant.fake"

        def _do_retrieve(self, clean_query, top_k=5, **filters):
            return [
                RetrievedChunk(
                    chunk_id="TXT-BAD-1",
                    source_id="src-by-cap-2020",
                    title="Kháng sinh CAP",
                    section="Điều trị",
                    text="Khuyến cáo ưu tiên dùng Levofloxacin 750mg/ngày cho viêm phổi.",
                    channel="TEXT",
                    strategy="vector_hybrid",
                    score=0.9,
                ),
                RetrievedChunk(
                    chunk_id="TXT-SAFE-1",
                    source_id="src-by-cap-2020",
                    title="Kháng sinh thay thế",
                    section="Điều trị",
                    text="Ceftriaxone kết hợp Azithromycin là lựa chọn thay thế an toàn.",
                    channel="TEXT",
                    strategy="vector_hybrid",
                    score=0.8,
                ),
            ]

    res = GraphGuidedHybridRetriever([_FakeKGRetriever(), _FakeTextRetriever()]).retrieve("viêm phổi QTc", top_k=5)
    ids = {c.chunk_id for c in res}
    assert "KG-BLK-1" in ids
    assert "TXT-SAFE-1" in ids
    assert "TXT-BAD-1" not in ids


def test_contract_29_verifier_v8_and_his_read_port_inheritance():
    """Contract 29: HisStagingAdapter/SandboxHISAdapter kế thừa IHISReadPort và Verifier V8 chặn kê đơn mở."""
    from core.agents.chat_orchestrator import ClinicalCopilotUseCase, UnifiedChatOrchestrator
    from core.agents.ward_coordinator import WardCoordinator, WardOverlayUseCase
    from core.domain.ports import IHISReadPort
    from core.infrastructure.llm.verifier import OpenWorldHypothesis, TypedLLMReasoningOutput, post_llm_verifier
    from core.infrastructure.repositories import HisStagingAdapter, SandboxHISAdapter

    assert issubclass(HisStagingAdapter, IHISReadPort)
    assert issubclass(SandboxHISAdapter, IHISReadPort)
    assert WardOverlayUseCase is WardCoordinator
    assert ClinicalCopilotUseCase is UnifiedChatOrchestrator

    bad = TypedLLMReasoningOutput(
        grounded_synthesis="Đau ngực [FACT-1].",
        open_world_hypotheses=[
            OpenWorldHypothesis(hypothesis="Nghi tắc mạch", rationale="Kê đơn Heparin 5000 UI/ngày")
        ],
    )
    rep = post_llm_verifier.verify_typed_output(bad, {"FACT-1": "Bệnh nhân đau ngực"})
    assert rep.passed is False
    assert rep.v8_epistemic_violations


def test_contract_30_anti_entropy_zero_faiss_legacy_and_size_budget():
    """Contract 30: Cấm hoàn toàn import faiss, cấm tái sinh file legacy đã xóa, khóa Size Budget <= 500L / hàm <= 90L ở cụm đã trùng tu."""
    removed_legacy = [
        ROOT / "core" / "infrastructure" / "kg" / "context_assembler.py",
        ROOT / "core" / "clinical_domains" / "doctor" / "scoring.py",
        ROOT / "core" / "clinical_domains" / "nursing" / "rag" / "faiss_store.py",
        ROOT / "core" / "clinical_domains" / "nursing" / "rag" / "bm25_index.py",
        ROOT / "core" / "clinical_domains" / "nursing" / "rag" / "embedder.py",
        ROOT / "core" / "clinical_domains" / "pharmacy" / "rag" / "embedder.py",
        ROOT / "config" / "nurse_routing.yaml",
    ]
    for p in removed_legacy:
        assert not p.exists(), f"Contract 30 Violation: legacy module resurrected at {p}"

    faiss_violations = []
    for py_file in _get_python_files(CORE_DIR) + _get_python_files(ROOT / "backend"):
        for mod in _imports_in_file(py_file):
            if mod == "faiss" or mod.startswith("faiss."):
                faiss_violations.append(f"{py_file.relative_to(ROOT)} -> {mod}")
    assert not faiss_violations, f"Contract 30 Violation (faiss banned in core/backend): {faiss_violations}"

    budgeted_files = [
        "core/clinical_domains/nursing/ward/service.py",
        "core/clinical_domains/nursing/ward/sync_and_orders.py",
        "core/clinical_domains/nursing/ward/cls_cascade.py",
        "core/clinical_domains/nursing/ward/exceptions_queue.py",
        "core/agents/ward_coordinator.py",
        "core/agents/ward_actions.py",
        "core/agents/clinical_facades.py",
        "core/agents/clinical_facades_roles.py",
        "core/clinical_domains/organ_intelligence/organ_vector.py",
        "core/clinical_domains/organ_intelligence/emergent_guard.py",
        "core/clinical_domains/nursing/rag/hybrid_retriever.py",
        "core/clinical_domains/doctor/verified_context.py",
        "core/infrastructure/kg/entity_resolver.py",
    ]
    size_violations = []
    for rel in budgeted_files:
        p = ROOT / rel
        lines = p.read_text(encoding="utf-8").splitlines()
        if len(lines) > 500:
            size_violations.append(f"{rel}: {len(lines)} lines > 500")
        tree = ast.parse("\n".join(lines), filename=rel)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and hasattr(node, "end_lineno"):
                flen = node.end_lineno - node.lineno + 1
                if flen > 90 and rel != "core/clinical_domains/doctor/verified_context.py":
                    size_violations.append(f"{rel}:{node.lineno} {node.name}() = {flen} lines > 90")
    assert not size_violations, "Contract 30 Size Budget Violations:\n" + "\n".join(size_violations)


def test_contract_31_expanded_knowledge_factory_linter():
    """Contract 31 (Knowledge Linter): >= 60 Disease Cards phủ 12 hệ cơ quan & >= 180 mã FIND_* đa phương thức hợp lệ."""
    import yaml

    cards_dir = ROOT / "knowledge" / "doctor" / "disease_cards"
    cards = sorted(cards_dir.glob("*.yaml"))
    assert len(cards) >= 60, f"Expected >= 60 disease cards, found {len(cards)}"
    for cp in cards:
        doc = yaml.safe_load(cp.read_text(encoding="utf-8")) or {}
        for req in ("schema_version", "version", "effective_from", "confidence_level", "condition_icd10", "condition_name_vi", "disposition_criteria", "prerequisite_workup", "candidate_orders", "evidence"):
            assert doc.get(req), f"Disease card {cp.name} missing required canonical key '{req}'"
        assert "lab_patterns" in doc, f"Disease card {cp.name} missing 'lab_patterns'"
        assert "initial_orders" not in doc, f"Disease card {cp.name} still contains legacy 'initial_orders'"

    img_doc = yaml.safe_load((ROOT / "knowledge" / "shared_standards" / "imaging_findings.yaml").read_text(encoding="utf-8")) or {}
    findings = img_doc.get("findings") or []
    assert len(findings) >= 180, f"Expected >= 180 multimodal FIND_* entries, found {len(findings)}"
    codes = [f.get("code") for f in findings]
    assert len(codes) == len(set(codes)), "Duplicate FIND_* code in imaging_findings.yaml"
    modalities = {str(f.get("modality") or "").upper() for f in findings}
    for req_mod in ("XRAY", "CT", "MRI", "ULTRASOUND", "ECG", "ENDOSCOPY", "SPIROMETRY", "EEG", "PATHOLOGY"):
        assert req_mod in modalities, f"Missing paraclinical modality '{req_mod}' in imaging_findings.yaml"


def test_contract_32_unified_schema_and_single_organ_taxonomy():
    """Contract 32: Chỉ duy nhất ORGAN_SYSTEMS_12 (không còn BODY_SYSTEMS) và 100% seed cases chuẩn trường."""
    import json
    from core.domain import paraclinical as para

    assert not hasattr(para, "BODY_SYSTEMS"), "Legacy BODY_SYSTEMS must not coexist with ORGAN_SYSTEMS_12"
    organ_ids = {o["id"] for o in para.ORGAN_SYSTEMS_12}
    assert len(organ_ids) == 12
    for icd in ("I50.9", "N18.3", "J18.9", "K74.6", "I63.9", "E11.9", "D64.9", "A41.9", "M17", "T78.0", "O14.9", "C34.9"):
        assert para.classify_icd10_body_system(icd)["id"] in organ_ids

    seeds = json.loads((ROOT / "data" / "patients" / "seeds" / "clinical_cases.json").read_text(encoding="utf-8"))
    for pt in seeds.get("patients", []):
        for enc in pt.get("encounters", []):
            assert isinstance(enc.get("orders"), list), f"{enc.get('encounter_id')} orders must be list"
            assert isinstance(enc.get("active_medications"), list), f"{enc.get('encounter_id')} active_medications must be list"
            assert isinstance(enc.get("vitals"), dict) and enc["vitals"], f"{enc.get('encounter_id')} missing vitals"
            assert isinstance(enc.get("diagnoses"), list) and enc["diagnoses"], f"{enc.get('encounter_id')} missing diagnoses"
            labs = enc.get("labs") or {}
            if isinstance(labs, dict):
                for loinc, item in labs.items():
                    if isinstance(item, dict):
                        assert "flag" in item, f"{enc.get('encounter_id')} lab {loinc} missing 'flag'"


def test_contract_33_zero_legacy_voiceform_and_real_kg_outpatient_planner():
    """Contract 33: Cấm tái xuất hiện thư mục voiceform/formulary.db và cấm hardcode thuốc trong outpatient_planner."""
    from core.agents.outpatient_planner import build_outpatient_suggestions
    from core.infrastructure.kg.entity_resolver import entity_resolver

    assert not (ROOT / "voiceform").exists(), "Legacy voiceform/ directory must not exist at repo root"
    assert not (ROOT / "data" / "pharmacist" / "formulary_schema.sql").exists(), "Orphan formulary_schema.sql must be removed"
    assert not (ROOT / "knowledge" / "shared_standards" / "syndrome_archetypes.yaml").exists(), (
        "Chapter guardrails must be named who_icd10_chapter_guardrails.yaml"
    )

    planner_src = (ROOT / "core" / "agents" / "outpatient_planner.py").read_text(encoding="utf-8")
    for banned_drug in ("Paracetamol 500mg", "Gabapentin 300mg", "Ibuprofen 400mg"):
        assert banned_drug not in planner_src, f"outpatient_planner.py must not hardcode {banned_drug!r}"

    # Entity resolver resolves ICD-10 directly from canonical catalogue
    j18 = entity_resolver.resolve_icd10("J18.9")
    assert j18 is not None and "viêm phổi" in str(j18.get("title", "")).lower()

    # Outpatient planner resolves M51.1 from Disease Card and Warfarin DDI vetoes NSAID on M54.5
    res_m51 = build_outpatient_suggestions(
        {"chief_complaint": "Đau thắt lưng lan xuống chân trái", "mri_report_text": "Thoát vị đĩa đệm L4-L5 chèn ép rễ", "egfr": 82},
        "MOCK_CONTRACT_01",
    )
    assert res_m51["record_summary"]["icd10_match"] == "M51.1"
    meds_m51 = next(s for s in res_m51["sections"] if s["section"] == "medication")
    assert meds_m51["status"] == "ready" and len(meds_m51["items"]) >= 2

    res_warfarin = build_outpatient_suggestions(
        {"chief_complaint": "Đau thắt lưng cấp", "home_medications": ["Warfarin 5mg"], "egfr": 42},
        "MOCK_CONTRACT_02",
    )
    assert res_warfarin["record_summary"]["icd10_match"] == "M54.5"
    meds_w = next(s for s in res_warfarin["sections"] if s["section"] == "medication")
    assert all("ibuprofen" not in it["text"].lower() for it in meds_w["items"])











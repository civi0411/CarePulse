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
    from core.agents.implementations import (
        CareNoteDrafterAgent,
        DeltaMonitoringAgent,
        DiagnosticAgent,
        DischargeAgent,
        NursingPlannerAgent,
        OrderBuilderAgent,
    )
    from core.agents.wrappers import NurseAssistantAgent, PharmacistConsultantAgent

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


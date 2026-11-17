# CarePulse — Clinical AI Co-Pilot & Workflow Operating System

Hệ thống Trợ lý Lâm sàng Đa tác nhân (Multi-Agent Clinical AI Co-Pilot) và Hệ điều hành Quy trình Bệnh viện nội trú dựa trên chuẩn quốc tế **HL7 FHIR R4**, **Hybrid GraphRAG (Symbolic + Sub-symbolic AI)** và **LangGraph Human Gates**.

## 1. Kiến trúc 6 Tầng (Master Architecture)
- **Tầng 6: MLOps & Algorithmovigilance** (Drift detection, model registry, cost tracking, A/B test)
- **Tầng 5: Governance & Safety** (Deterministic Safety Grid, Human Gates FSM, Event Sourcing)
- **Tầng 4: Knowledge Layer** (Root 1 Diagnostic, Root 2 Therapeutic, Shared Standards, Full Knowledge Graph)
- **Tầng 3: AI Orchestration** (LangGraph 5 Phases, 5 RAG Pipelines, NetworkX Graph Engine)
- **Tầng 2: Application Core** (FastAPI, Redis Streams CQRS, SSE Realtime, FHIR Client)
- **Tầng 1: Multi-Surface Frontend** (Doctor Workstation, Pharmacist Console, Nurse Station)

## 2. Khởi chạy nhanh (Quickstart)
```bash
# Khởi động hạ tầng HAPI FHIR R4 + Postgres Event Store + Redis Streams
docker compose up -d

# Nạp đồ thị tri thức
python3 scripts/build_knowledge_graph.py

# Nạp bệnh nhân mẫu Golden Patient V2611-0042
python3 scripts/seed_golden_patient.py
```

## 3. Bản quyền & An toàn
Tuân thủ nghiêm ngặt 7 Bất biến kiến trúc trong [AGENTS.md](AGENTS.md).


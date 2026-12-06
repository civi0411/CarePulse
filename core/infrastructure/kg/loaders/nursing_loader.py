"""Nursing Protocols & NANDA/NIC/NOC Knowledge Graph Block Loader (Clean OOP)."""
from __future__ import annotations

import csv
import json
import logging
from pathlib import Path
import networkx as nx
import yaml

from core.infrastructure.kg.loaders.base import IKGBlockLoader

logger = logging.getLogger("NursingKGLoader")


class NursingKGLoader(IKGBlockLoader):
    """Loader nạp quy trình chăm sóc điều dưỡng NANDA/NIC/NOC vào Knowledge Graph."""

    @property
    def block_name(self) -> str:
        return "nursing"

    def load(self, graph: nx.MultiDiGraph, base_path: Path) -> None:
        self._load_nanda_nic_edges(graph, base_path)
        self._load_nanda_nic_noc_csvs(graph, base_path)
        self._load_functional_modules(graph, base_path)

    def _load_functional_modules(self, G: nx.MultiDiGraph, base_path: Path) -> None:
        mod_path = base_path / "nurse" / "protocols" / "nursing_functional_modules.yaml"
        if not mod_path.exists():
            return
        try:
            with open(mod_path, encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
            for mod in data.get("functional_modules", data.get("modules", [])):
                mid = str(mod.get("module_id") or mod.get("id") or "").strip()
                if not mid:
                    continue
                G.add_node(
                    mid,
                    node_type="NursingProtocol",
                    name_vi=mod.get("name_vi") or mod.get("title") or mid,
                    domain=mod.get("domain", ""),
                )
                for nc in mod.get("nanda_codes", []):
                    nid = str(nc).strip()
                    if nid:
                        if nid not in G:
                            G.add_node(nid, node_type="NANDADiagnosis", display_name=nid)
                        G.add_edge(mid, nid, key=f"MOD_NANDA_{mid}_{nid}", relation="TRIGGERS")
                if G.has_node("SPEC_Nội tổng quát") and G.degree(mid) == 0:
                    G.add_edge(mid, "SPEC_Nội tổng quát", key=f"MOD_SPEC_{mid}", relation="BELONGS_TO_SPECIALTY")
        except Exception as e:
            logger.warning("Failed loading nursing_functional_modules.yaml: %s", e)

    def _load_nanda_nic_edges(self, graph: nx.MultiDiGraph, base_path: Path) -> None:
        nursing_path = base_path / "nurse" / "protocols" / "nanda_nic_edges.json"
        if not nursing_path.exists():
            return
        try:
            with open(nursing_path, encoding="utf-8") as f:
                data = json.load(f)
                for mapping in data.get("mappings", []):
                    icd10 = mapping["icd10"].upper()
                    nanda = mapping["nanda_code"]
                    graph.add_node(icd10, node_type="Condition", display_name=mapping.get("diagnosis_label"))
                    graph.add_node(nanda, node_type="NANDADiagnosis", display_name=mapping.get("diagnosis_label"), label=mapping.get("diagnosis_label"))
                    graph.add_edge(icd10, nanda, key=f"TRIG_{icd10}_{nanda}", relation="TRIGGERS")
                    for task in mapping.get("nic_tasks", []):
                        t_id = task["task_id"]
                        graph.add_node(t_id, node_type="HourlyTask", description=task.get("action_description"))
                        graph.add_edge(
                            nanda,
                            t_id,
                            key="SCHEDULES",
                            relation="SCHEDULES",
                            default_hour=task.get("default_hour", 8),
                            interval_hours=task.get("interval_hours", 4),
                            authority=task.get("authority", "autonomous"),
                        )
        except (OSError, json.JSONDecodeError, KeyError) as e:
            logger.warning("Failed loading nursing protocols: %s", e)

    def _load_nanda_nic_noc_csvs(self, G: nx.MultiDiGraph, base_path: Path) -> None:
        nanda_dir = base_path / "nurse" / "care_plans" / "nanda_nic_noc"
        if not nanda_dir.exists() or not nanda_dir.is_dir():
            return
        # Ánh xạ các quy trình chăm sóc NANDA/NIC/NOC CSV vào đúng mã bệnh ICD-10 nguồn
        proc_to_icds = {
            "qt01_copd": ("J44.1", "J44.9"),
            "qt03_suy_tim_nmct": ("I50.9", "I21.9"),
            "qt04_can_thiep_mach_vanh": ("I21.9", "I20.0", "I25.1"),
        }
        for sub, icds in proc_to_icds.items():
            sub_dir = nanda_dir / sub
            cd_file, mt_file, nh_file = sub_dir / "chan_doan.csv", sub_dir / "muc_tieu.csv", sub_dir / "nhom_can_thiep.csv"
            if not (cd_file.exists() and mt_file.exists() and nh_file.exists()):
                continue
            for icd in icds:
                if icd not in G:
                    G.add_node(icd, node_type="Condition")
            try:
                cd_map: dict[str, str] = {}
                with open(cd_file, encoding="utf-8-sig") as f:
                    for row in csv.DictReader(f):
                        row_id = (row.get("id") or "").strip()
                        nid = (row.get("ma_nanda") or row_id).strip()
                        if not nid:
                            continue
                        if row_id:
                            cd_map[row_id] = nid
                        if nid not in G:
                            G.add_node(nid, node_type="NANDADiagnosis", display_name=row.get("ten_chan_doan", nid), procedure=sub)
                        else:
                            G.nodes[nid]["node_type"] = "NANDADiagnosis"
                            G.nodes[nid].setdefault("display_name", row.get("ten_chan_doan", nid))
                        for icd in icds:
                            G.add_edge(icd, nid, key=f"TRIG_NANDA_{icd}_{nid}", relation="TRIGGERS", procedure=sub)
                mt_map: dict[str, str] = {}
                with open(mt_file, encoding="utf-8-sig") as f:
                    for row in csv.DictReader(f):
                        mt_id, cd_id = (row.get("id") or "").strip(), (row.get("chan_doan_id") or "").strip()
                        nid = cd_map.get(cd_id)
                        if mt_id and nid:
                            if mt_id not in G:
                                G.add_node(mt_id, node_type="NOCOutcome", text=row.get("muc_tieu", ""))
                            G.add_edge(nid, mt_id, key=f"NOC_{nid}_{mt_id}", relation="NOC_OUTCOME", outcome_text=row.get("muc_tieu", ""))
                            mt_map[mt_id] = nid
                with open(nh_file, encoding="utf-8-sig") as f:
                    for row in csv.DictReader(f):
                        nh_id, mt_id = (row.get("id") or "").strip(), (row.get("muc_tieu_id") or "").strip()
                        nid = mt_map.get(mt_id)
                        if nh_id and nid:
                            if nh_id not in G:
                                G.add_node(nh_id, node_type="NICIntervention", text=row.get("ten_nhom", ""))
                            G.add_edge(nid, nh_id, key=f"NIC_{nid}_{nh_id}", relation="NANDA_INTERVENTION", intervention_name=row.get("ten_nhom", ""))
            except (OSError, csv.Error) as e:
                logger.warning("Error parsing NANDA/NIC/NOC CSVs from %s: %s", sub_dir, e)

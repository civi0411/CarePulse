"""
Base interface for Knowledge Graph Block Loaders.
Mỗi loader chịu trách nhiệm nạp một phân hệ tri thức chuẩn hóa độc lập vào đồ thị NetworkX.
"""
from __future__ import annotations

import abc
from pathlib import Path
import networkx as nx


class IKGBlockLoader(abc.ABC):
    """Interface trừu tượng cho các khối nạp tri thức vào Knowledge Graph."""

    @property
    @abc.abstractmethod
    def block_name(self) -> str:
        """Tên định danh khối nạp (vd: 'pharmacy', 'disease_symptom', ...)."""
        pass

    @abc.abstractmethod
    def load(self, graph: nx.MultiDiGraph, base_path: Path) -> None:
        """Thực hiện nạp các node và edge vào đồ thị NetworkX."""
        pass


"""Prompt Builder cho module Dieu duong (CP03 -> CarePulse).

- Ap dung thu tu Lost-in-the-Middle (1 -> 3 -> 5 -> 4 -> 2) len ngu canh chunks.
- Dung cua so truot (Sliding Window + bisect theo thoi gian) cho lich su dieu duong de giu prompt gon (~4-5k token).
- Gioi han do dai tung chunk de khong tran context va tranh cat cut JSON dau ra.
"""
from __future__ import annotations

import bisect
import json
from pathlib import Path
from typing import Any

from core.clinical_domains.nursing.rag.context_order import reorder_lost_in_middle

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"


class NursingPromptBuilder:
    """Dung cap (system_prompt, user_prompt) nhat quan tu templates/prompts/."""

    def __init__(self, prompts_dir: Path | None = None):
        self.prompts_dir = prompts_dir or PROMPTS_DIR
        self._cache: dict[str, str] = {}

    def _load(self, name: str) -> str:
        if name not in self._cache:
            self._cache[name] = (self.prompts_dir / name).read_text(encoding="utf-8").strip()
        return self._cache[name]

    def system_prompt(self, mode: str) -> str:
        mapping = {
            "qa": "system_qa.txt",
            "care_plan": "system_care_plan.txt",
            "phieu_cham_soc": "system_phieu_cham_soc.txt",
        }
        return self._load(mapping.get(mode, "system_qa.txt"))

    @staticmethod
    def filter_history_before(
        entries: list[dict[str, Any]],
        *,
        as_of: str = "",
        max_entries: int = 4,
    ) -> list[dict[str, Any]]:
        """Loc lich su dieu duong TRUOC moc as_of bang bisect (O(log N)) va lay cua so gan nhat."""
        if not entries:
            return []
        sortable = sorted(
            entries,
            key=lambda e: str(e.get("timestamp") or e.get("thoi_gian") or ""),
        )
        if as_of:
            keys = [str(e.get("timestamp") or e.get("thoi_gian") or "") for e in sortable]
            cut = bisect.bisect_left(keys, as_of)
            sortable = sortable[:cut]
        return sortable[-max_entries:]

    @staticmethod
    def format_chunks(
        chunks_in_llm_order: list[dict[str, Any]],
        *,
        max_chunk_chars: int = 1200,
    ) -> str:
        """Dinh dang 5 chunk theo dung thu tu 1 -> 3 -> 5 -> 4 -> 2."""
        if not chunks_in_llm_order:
            return "(Khong co doan quy trinh khop ngu canh)"
        blocks: list[str] = []
        for pos, item in enumerate(chunks_in_llm_order, start=1):
            nguon = item.get("nguon") or {}
            src = item.get("carepulse_source_id") or nguon.get("tai_lieu", "")
            page_or_sec = nguon.get("trang") or nguon.get("muc") or ""
            body = str(item.get("text") or item.get("noi_dung") or "").strip()
            if len(body) > max_chunk_chars:
                body = body[:max_chunk_chars].rstrip() + " [...]"
            blocks.append(
                f"[ViTri={pos} | Rank={item.get('rank', pos)} | ID={item.get('id', '')} | "
                f"Module={item.get('module', '')} | Nguon={src} | Muc/Trang={page_or_sec}]\n"
                f"Tieu de: {item.get('tieu_de', '')}\n{body}"
            )
        return "\n\n---\n\n".join(blocks)

    def build_messages(
        self,
        *,
        mode: str,
        user_query: str,
        llm_ordered_chunks: list[dict[str, Any]],
        db_candidates: dict[str, Any] | None = None,
        clinical_context: dict[str, Any] | None = None,
        current_note: str = "",
        history_entries: list[dict[str, Any]] | None = None,
        as_of: str = "",
    ) -> tuple[str, str]:
        """Tra ve (system_prompt, user_prompt) da sap xep dung 1->3->5->4->2."""
        # Dam bao thu tu 1->3->5->4->2 neu caller truyen danh sach theo rank 1..5
        chunks = llm_ordered_chunks
        if chunks and [c.get("rank") for c in chunks] == list(range(1, len(chunks) + 1)) and len(chunks) >= 3:
            chunks = reorder_lost_in_middle(chunks)

        ctx_block = json.dumps(clinical_context or {}, ensure_ascii=False, indent=2)
        db_block = json.dumps(db_candidates or {}, ensure_ascii=False, indent=2)
        hist_window = self.filter_history_before(history_entries or [], as_of=as_of, max_entries=4)
        hist_block = json.dumps(hist_window, ensure_ascii=False, indent=2) if hist_window else "[]"
        chunks_block = self.format_chunks(chunks)

        template = self._load("user_context.txt")
        user_prompt = template.format(
            as_of=as_of or "(hien tai)",
            user_query=user_query.strip(),
            clinical_context=ctx_block,
            current_note=current_note.strip() or "(khong cung cap)",
            history_entries=hist_block,
            db_candidates=db_block,
            chunks_block=chunks_block,
        )
        return self.system_prompt(mode), user_prompt

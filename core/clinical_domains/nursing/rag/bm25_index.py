"""Chi muc BM25Okapi (k1=1.2, b=0.75) co pure-Python fallback de khong phu thuoc cung rank_bm25."""
from __future__ import annotations

import math
from collections import Counter
from typing import Any, Sequence

from core.clinical_domains.nursing.rag.text_utils import expand_medical_query, tokenize_vi

try:
    from rank_bm25 import BM25Okapi as _RankBM25Okapi
except ImportError:  # pragma: no cover - fallback khi chua cai rank-bm25
    _RankBM25Okapi = None


class _PureBM25Okapi:
    """Okapi BM25 chuan (khop cong thuc rank_bm25) dung thu vien chuan Python."""

    def __init__(self, corpus: list[list[str]], k1: float = 1.2, b: float = 0.75, epsilon: float = 0.25):
        self.k1 = k1
        self.b = b
        self.corpus_size = len(corpus)
        self.doc_len = [len(d) for d in corpus]
        self.avgdl = (sum(self.doc_len) / self.corpus_size) if self.corpus_size else 1.0
        self.doc_freqs = [Counter(d) for d in corpus]
        df: Counter[str] = Counter()
        for freq in self.doc_freqs:
            for term in freq:
                df[term] += 1
        idf_sum = 0.0
        neg_terms: list[str] = []
        self.idf: dict[str, float] = {}
        for term, count in df.items():
            val = math.log(self.corpus_size - count + 0.5) - math.log(count + 0.5)
            self.idf[term] = val
            idf_sum += val
            if val < 0:
                neg_terms.append(term)
        avg_idf = (idf_sum / len(df)) if df else 0.0
        for term in neg_terms:
            self.idf[term] = epsilon * avg_idf

    def score_subset(self, q_tokens: list[str], positions: Sequence[int]) -> list[float]:
        scores: list[float] = []
        for pos in positions:
            dl = self.doc_len[pos]
            freqs = self.doc_freqs[pos]
            denom_base = self.k1 * (1.0 - self.b + self.b * dl / self.avgdl)
            s = 0.0
            for q in q_tokens:
                tf = freqs.get(q, 0)
                if tf:
                    s += self.idf.get(q, 0.0) * (tf * (self.k1 + 1.0)) / (tf + denom_base)
            scores.append(s)
        return scores


class BM25Index:
    """Cham diem BM25 (k1, b tinh chinh duoc) tren tap ung vien Top-50 voi IDF toan kho."""

    def __init__(
        self,
        chunks: Sequence[dict[str, Any]],
        k1: float = 1.2,
        b: float = 0.75,
        qt_titles: dict[str, str] | None = None,
    ):
        self.k1 = k1
        self.b = b
        self.qt_titles = qt_titles or {}
        self.ids: list[str] = [c["id"] for c in chunks]
        self.id_to_pos: dict[str, int] = {cid: idx for idx, cid in enumerate(self.ids)}
        self.corpus_tokens: list[list[str]] = [
            tokenize_vi(self.searchable_text(c, self.qt_titles)) for c in chunks
        ]
        self._engine: Any = None
        if self.corpus_tokens:
            self._engine = (
                _RankBM25Okapi(self.corpus_tokens, k1=k1, b=b)
                if _RankBM25Okapi is not None
                else _PureBM25Okapi(self.corpus_tokens, k1=k1, b=b)
            )

    @staticmethod
    def searchable_text(chunk: dict[str, Any], qt_titles: dict[str, str] | None = None) -> str:
        nguon = chunk.get("nguon") or {}
        meta = chunk.get("meta") or {}
        qt_code = str(nguon.get("quy_trinh", "")).lower()
        extras = [
            qt_code,
            (qt_titles or {}).get(qt_code, ""),
            str(nguon.get("ma_van_ban", "")),
            str(meta.get("ma_nanda", "")),
            str(meta.get("ma_nic", "")),
            str(meta.get("chapter_title") or ""),
            str(meta.get("section_title") or ""),
        ]
        return f"{chunk.get('text', '')} {' '.join(x for x in extras if x)}"

    def score_candidates(self, query: str, candidate_ids: Sequence[str]) -> list[tuple[str, float]]:
        if not self._engine or not candidate_ids:
            return []
        q_tokens = tokenize_vi(expand_medical_query(query))
        if not q_tokens:
            return [(cid, 0.0) for cid in candidate_ids]

        valid_pairs = [(cid, self.id_to_pos[cid]) for cid in candidate_ids if cid in self.id_to_pos]
        if not valid_pairs:
            return []
        if isinstance(self._engine, _PureBM25Okapi):
            sub_scores = self._engine.score_subset(q_tokens, [pos for _, pos in valid_pairs])
            scored = [(cid, float(sc)) for (cid, _), sc in zip(valid_pairs, sub_scores)]
        else:
            all_scores = self._engine.get_scores(q_tokens)
            scored = [(cid, float(all_scores[pos])) for cid, pos in valid_pairs]

        scored.sort(key=lambda x: -x[1])
        return scored

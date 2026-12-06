"""
Unified Qdrant Local Store for CarePulse Clinical Co-Pilot (Master Standard v2).
Consolidates all role-based vector search into 1 local Qdrant instance
at `data/vector_store/qdrant_local/`, filtered by metadata `domain: "pharmacy" | "nursing" | "doctor"`.
Powered by Dual-Vector architecture:
- Dense: FastEmbed ONNX INT8 Multilingual MiniLM (384-dimensional)
- Sparse: FastEmbed BM25 Lexical Sparse Vectors (Qdrant/bm25)
- Hybrid Fusion: Reciprocal Rank Fusion (Fusion.RRF)
- Quality Gate: PreEmbeddingSanitizer & Contextual Header Prefix
- Precision Gate: ClinicalRetrievalFilterEngine (Levels 0..3) & Lost-in-the-Middle (LITM)
"""

from __future__ import annotations

import json
import logging
import os
import re
import threading
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from core.domain.ports import BaseKnowledgeRetriever, RetrievedChunk
from core.infrastructure.rag.filter_engine import (
    ClinicalFilterSpec,
    FilterExecutionTrace,
    FilterRelaxationLevel,
    clinical_filter_engine,
)
from core.infrastructure.rag.retrieval_fabric import unified_retrieval_fabric
from core.infrastructure.rag.sanitizer import PreEmbeddingSanitizer
from core.infrastructure.vector.doctor_knowledge_builder import (
    generate_all_doctor_gold_chunks,
)

logger = logging.getLogger("UnifiedQdrantStore")

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_QDRANT_PATH = REPO_ROOT / "data" / "vector_store" / "qdrant_local"
DEFAULT_COLLECTION = "carepulse_clinical_v1"
EMBEDDING_MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
SPARSE_MODEL_NAME = "Qdrant/bm25"
VECTOR_DIM = 384

_EMBED_MODEL = None
_SPARSE_MODEL = None
_EMBED_LOCK = threading.Lock()
_LOCAL_QDRANT_CLIENTS: Dict[str, Any] = {}


def get_embedding_model():
    """Lấy hoặc khởi tạo FastEmbed dense model (lazy loading, INT8 ONNX, thread-safe)."""
    global _EMBED_MODEL
    if _EMBED_MODEL is None:
        with _EMBED_LOCK:
            if _EMBED_MODEL is None:
                try:
                    from fastembed import TextEmbedding
                    _EMBED_MODEL = TextEmbedding(EMBEDDING_MODEL_NAME)
                except Exception as e:
                    logger.warning(f"FastEmbed dense initialization note: {e}")
                    _EMBED_MODEL = None
    return _EMBED_MODEL


def get_sparse_embedding_model():
    """Lấy hoặc khởi tạo FastEmbed sparse model (lazy loading, BM25, thread-safe)."""
    global _SPARSE_MODEL
    if _SPARSE_MODEL is None:
        with _EMBED_LOCK:
            if _SPARSE_MODEL is None:
                try:
                    from fastembed import SparseTextEmbedding
                    _SPARSE_MODEL = SparseTextEmbedding(SPARSE_MODEL_NAME)
                except Exception as e:
                    logger.warning(f"FastEmbed sparse BM25 initialization note: {e}")
                    _SPARSE_MODEL = None
    return _SPARSE_MODEL


class UnifiedQdrantStore(BaseKnowledgeRetriever):
    """
    Kho vector cục bộ duy nhất cho toàn bộ hệ thống CarePulse.
    Kế thừa chuẩn OOP từ `BaseKnowledgeRetriever` (Hexagonal Port/Adapter & Strategy Pattern).
    Hỗ trợ tìm kiếm Dual-Vector (Dense + Sparse BM25 + RRF) và lọc phân tầng linh hoạt.
    """

    retriever_id = "vector.unified_qdrant"
    domain_scope = "all"

    def __init__(
        self,
        storage_path: Optional[Path] = None,
        collection_name: Optional[str] = None,
    ) -> None:
        super().__init__()
        self.storage_path = Path(storage_path or os.getenv("CAREPULSE_QDRANT_PATH", str(DEFAULT_QDRANT_PATH)))
        self.collection_name = collection_name or os.getenv("QDRANT_COLLECTION", DEFAULT_COLLECTION)
        self._client = None
        self._gold_cache: Dict[str, List[Dict[str, Any]]] = {}
        self.last_retrieval_mode: Optional[str] = None
        self._init_client()

    @property
    def retrieval_mode(self) -> str:
        """Kiểm tra chế độ truy xuất: REAL_HYBRID (Vector Qdrant + FastEmbed) hoặc DEGRADED (Lexical)."""
        if self._client is not None and get_embedding_model() is not None:
            return "REAL_HYBRID"
        return "DEGRADED"

    @staticmethod
    def _normalize_domain(domain: Optional[str]) -> Optional[str]:
        if not domain:
            return None
        d = domain.strip().lower()
        return {"pharmacist": "pharmacy", "nurse": "nursing"}.get(d, d)

    def _do_retrieve(
        self,
        clean_query: str,
        top_k: int = 5,
        **filters: Any
    ) -> List[RetrievedChunk]:
        """Hiện thực hợp đồng BaseKnowledgeRetriever."""
        domain = self._normalize_domain(filters.get("domain"))
        doc_type = filters.get("doc_type")
        doc_types = filters.get("doc_types")
        drugs = list(filters.get("drugs") or filters.get("active_meds") or [])
        if filters.get("proposed_drug") and filters.get("proposed_drug") not in drugs:
            drugs.append(filters.get("proposed_drug"))

        allowed_payload_keys = {"source_id", "status", "condition_icd10", "access", "lang", "quy_trinh"}
        payload_filters = {k: v for k, v in filters.items() if k in allowed_payload_keys and v is not None}
        payload_filters.setdefault("status", "current")

        # Chuẩn hóa tên thuốc & tránh khóa cứng `should` trên miền doctor/nursing (vốn nhiều chunk không gắn nhãn drug)
        norm_drugs: List[str] = []
        if drugs and domain == "pharmacy":
            try:
                from core.infrastructure.kg.drug_normalizer import drug_normalizer
                for d in drugs:
                    r = drug_normalizer.normalize(d)
                    canon = str(r["key"]).lower() if r.get("is_mapped") and r.get("key") else str(d).strip().lower()
                    if canon and canon not in norm_drugs:
                        norm_drugs.append(canon)
            except Exception:
                norm_drugs = [str(d).strip().lower() for d in drugs if d]

        hits = self.search_chunks(
            query=clean_query,
            domain=domain,
            doc_type=doc_type,
            doc_types=doc_types,
            drugs=norm_drugs or None,
            limit=top_k,
            filters=payload_filters or None,
        )
        chunks: List[RetrievedChunk] = []
        for idx, h in enumerate(hits, 1):
            chunks.append(
                RetrievedChunk(
                    chunk_id=str(h.get("id") or h.get("chunk_id") or f"qdrant-{domain or 'all'}-{idx}"),
                    source_id=str(h.get("source_id") or f"src-qdrant-{domain or 'all'}"),
                    title=str(h.get("title") or h.get("doc_title") or "Tài liệu Y khoa"),
                    section=str(h.get("section_title") or h.get("section") or ""),
                    text=str(h.get("text") or h.get("content") or ""),
                    score=float(h.get("score", 1.0)),
                    strategy="qdrant_dual_vector",
                    channel="TEXT",
                    metadata=h,
                )
            )
        return chunks

    def _init_client(self) -> None:
        """Khởi tạo QdrantClient: ưu tiên QDRANT_URL (Server mode đa worker) trước khi fallback local path."""
        try:
            import os
            from qdrant_client import QdrantClient

            qdrant_url = os.getenv("QDRANT_URL", "").strip()
            if not qdrant_url:
                qdrant_host = os.getenv("QDRANT_HOST", "").strip()
                if qdrant_host:
                    qdrant_port = os.getenv("QDRANT_PORT", "6333").strip()
                    qdrant_url = f"http://{qdrant_host}:{qdrant_port}"
            if qdrant_url:
                api_key = os.getenv("QDRANT_API_KEY") or None
                client = _LOCAL_QDRANT_CLIENTS.get(qdrant_url)
                if client is None:
                    client = QdrantClient(url=qdrant_url, api_key=api_key)
                    _LOCAL_QDRANT_CLIENTS[qdrant_url] = client
                self._client = client
                self._ensure_collection()
                return

            self.storage_path.mkdir(parents=True, exist_ok=True)
            resolved = str(self.storage_path.resolve())
            with _EMBED_LOCK:
                client = _LOCAL_QDRANT_CLIENTS.get(resolved)
                if client is None:
                    client = QdrantClient(path=resolved)
                    _LOCAL_QDRANT_CLIENTS[resolved] = client
            self._client = client
            self._ensure_collection()
        except Exception as e:
            logger.warning(f"QdrantClient local initialization note: {e}. Sẽ dùng fallback gold JSONL.")
            self._client = None
            self.last_retrieval_mode = "DEGRADED"

    def _ensure_collection(self) -> None:
        """Đảm bảo collection tồn tại với cấu hình Dual-Vector (Dense 384 + Sparse BM25)."""
        if self._client is None:
            return
        try:
            from qdrant_client import models
            collections = self._client.get_collections().collections
            exists = any(c.name == self.collection_name for c in collections)
            if exists:
                info = self._client.get_collection(self.collection_name)
                vectors_cfg = info.config.params.vectors
                dense_size = None
                if isinstance(vectors_cfg, dict) and "dense" in vectors_cfg:
                    dense_size = vectors_cfg["dense"].size
                elif hasattr(vectors_cfg, "size"):
                    dense_size = vectors_cfg.size

                sparse_cfg = getattr(info.config.params, "sparse_vectors", None)

                # Nếu thiếu sparse hoặc sai kích thước vector, tái tạo collection
                if dense_size != VECTOR_DIM or sparse_cfg is None:
                    logger.info(f"Recreating {self.collection_name} to enable dual-vector Sparse BM25 + Dense 384")
                    self._client.delete_collection(self.collection_name)
                    exists = False

            if not exists:
                self._client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config={
                        "dense": models.VectorParams(size=VECTOR_DIM, distance=models.Distance.COSINE)
                    },
                    sparse_vectors_config={
                        "sparse": models.SparseVectorParams(modifier=models.Modifier.IDF)
                    },
                )
                for field in ("domain", "doc_type", "source_id", "status", "drug", "condition_icd10", "access", "lang"):
                    try:
                        self._client.create_payload_index(
                            collection_name=self.collection_name,
                            field_name=field,
                            field_schema=models.PayloadSchemaType.KEYWORD,
                        )
                    except Exception as e:
                        logger.debug("Failed creating payload index for %s: %s", field, e)
        except Exception as e:
            logger.debug(f"Collection check or creation handled: {e}")

    def count(self, domain: Optional[str] = None) -> int:
        """Đếm số chunk theo domain hoặc toàn bộ."""
        norm_domain = self._normalize_domain(domain)
        if self._client is not None:
            try:
                from qdrant_client import models
                filt = None
                if norm_domain:
                    filt = models.Filter(
                        must=[models.FieldCondition(key="domain", match=models.MatchValue(value=norm_domain))]
                    )
                res = self._client.count(collection_name=self.collection_name, count_filter=filt)
                cnt = int(res.count)
                if cnt > 0:
                    return cnt
            except Exception as e:
                logger.debug(f"Qdrant count error: {e}")

        chunks = self._get_gold_chunks(norm_domain)
        return len(chunks)

    def _embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Mã hóa văn bản thành dense vectors 384 chiều."""
        model = get_embedding_model()
        if model is None:
            return [[0.0] * VECTOR_DIM for _ in texts]
        try:
            embeddings = list(model.embed(texts))
            return [e.tolist() for e in embeddings]
        except Exception as e:
            logger.warning(f"Dense embed error: {e}")
            return [[0.0] * VECTOR_DIM for _ in texts]

    def _embed_sparse_texts(self, texts: List[str]) -> List[Any]:
        """Mã hóa văn bản thành sparse BM25 vectors."""
        model = get_sparse_embedding_model()
        if model is None:
            return [None for _ in texts]
        try:
            embeddings = list(model.embed(texts))
            return embeddings
        except Exception as e:
            logger.warning(f"Sparse embed error: {e}")
            return [None for _ in texts]

    def _embed_query(self, query: str) -> List[float]:
        """Mã hóa câu truy vấn dense."""
        vecs = self._embed_texts([query])
        return vecs[0] if vecs else [0.0] * VECTOR_DIM

    def _embed_query_sparse(self, query: str) -> Any:
        """Mã hóa câu truy vấn sparse BM25."""
        vecs = self._embed_sparse_texts([query])
        return vecs[0] if vecs else None

    def _purge_stale_domain_points(self, domain: str, valid_ids: set[str]) -> int:
        """Xóa các point mồ côi của một domain không còn tồn tại trong bộ Gold Chunks hiện hành."""
        if self._client is None:
            return 0
        try:
            from qdrant_client import models

            flt = models.Filter(must=[models.FieldCondition(key="domain", match=models.MatchValue(value=domain))])
            existing: set[str] = set()
            offset = None
            while True:
                pts, offset = self._client.scroll(
                    collection_name=self.collection_name,
                    scroll_filter=flt,
                    limit=512,
                    offset=offset,
                    with_payload=False,
                    with_vectors=False,
                )
                existing.update(str(p.id) for p in pts)
                if offset is None:
                    break
            stale = list(existing - valid_ids)
            if stale:
                self._client.delete(
                    collection_name=self.collection_name,
                    points_selector=models.PointIdsList(points=stale),
                )
                logger.info("Purged %d stale %s points from %s", len(stale), domain, self.collection_name)
            return len(stale)
        except Exception as e:
            logger.debug("Stale point cleanup skipped for %s: %s", domain, e)
            return 0

    def ingest_doctor_knowledge(self) -> int:
        """Nạp đồng bộ toàn bộ tri thức Bác sĩ & Rào Liên cơ quan vào Qdrant (kèm dọn điểm mồ côi)."""
        if self._client is None:
            return 0
        from qdrant_client import models

        chunks = generate_all_doctor_gold_chunks()
        if not chunks:
            return 0

        batch_size = 64
        total = 0
        valid_ids: set[str] = set()
        for i in range(0, len(chunks), batch_size):
            batch = chunks[i : i + batch_size]
            texts = [
                PreEmbeddingSanitizer.sanitize_text(
                    b.get("text") or f"{b.get('title', '')} | {b.get('section_title', '')}"
                )
                for b in batch
            ]
            dense_vectors = self._embed_texts(texts)
            sparse_vectors = self._embed_sparse_texts(texts)

            points = []
            for b, txt, d_vec, s_vec in zip(batch, texts, dense_vectors, sparse_vectors):
                cid = str(b.get("chunk_id") or uuid.uuid4())
                pt_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"carepulse-doctor-{cid}"))
                valid_ids.add(pt_id)
                payload = dict(b)
                payload["chunk_id"] = cid
                payload["domain"] = "doctor"
                payload["text"] = txt

                vector_dict: Dict[str, Any] = {"dense": d_vec}
                if s_vec is not None and hasattr(s_vec, "indices") and len(s_vec.indices) > 0:
                    vector_dict["sparse"] = models.SparseVector(
                        indices=s_vec.indices.tolist(),
                        values=s_vec.values.tolist(),
                    )

                points.append(models.PointStruct(id=pt_id, vector=vector_dict, payload=payload))

            self._client.upsert(collection_name=self.collection_name, points=points)
            total += len(points)

        self._purge_stale_domain_points("doctor", valid_ids)
        self._gold_cache.pop("doctor", None)
        self._gold_cache.pop("all", None)
        logger.info(f"Ingested {total} Doctor chunks into {self.collection_name}")
        return total

    ingest_doctor_disease_cards = ingest_doctor_knowledge

    @staticmethod
    def _classify_pharmacy_doc_type(d: Dict[str, Any]) -> str:
        raw_dt = str(d.get("doc_type") or "drug_monograph").lower()
        sid = str(d.get("source_id") or "").upper()
        sec = str(d.get("section_type") or "").lower()
        if "LACTMED" in sid or sec == "lactation" or raw_dt == "lactmed":
            return "lactmed"
        if "LIVERTOX" in sid or sec == "hepatotoxicity" or raw_dt == "livertox":
            return "livertox"
        if raw_dt in ("label", "monograph"):
            return "drug_monograph"
        return raw_dt

    @staticmethod
    def _extract_effective_year(d: Dict[str, Any], default: int = 2024) -> int:
        if d.get("effective_year"):
            try:
                return int(d["effective_year"])
            except (ValueError, TypeError):
                pass
        pub = str(d.get("published_date") or d.get("source_id") or "")
        m = re.search(r"(20\d{2})", pub)
        return int(m.group(1)) if m else default

    def _build_curated_pharmacy_yaml_chunks(self) -> List[Dict[str, Any]]:
        """Bổ sung chunks Dược chuẩn hóa từ iv_compatibility.yaml và lactation_safety.yaml."""
        import yaml

        out: List[Dict[str, Any]] = []
        iv_path = REPO_ROOT / "knowledge" / "pharmacist" / "iv_compatibility.yaml"
        if iv_path.exists():
            iv_data = yaml.safe_load(iv_path.read_text(encoding="utf-8")) or {}
            for idx, rule in enumerate(iv_data.get("iv_rules", iv_data.get("iv_compatibility_rules", []))):
                da = str(rule.get("drug_a") or "").strip().lower()
                b_list = [str(x).strip().lower() for x in (rule.get("drug_b_keywords") or ([rule.get("drug_b")] if rule.get("drug_b") else [])) if x]
                rid = rule.get("rule_id") or f"IV-RULE-{idx+1}"
                txt = (
                    f"[Nguồn: Hướng dẫn Tương kỵ Đường truyền Tĩnh mạch Y-Site (2024) | Mục: An toàn Tiêm truyền]\n"
                    f"Tương kỵ truyền tĩnh mạch ({rid}): {da} với {', '.join(b_list)}. "
                    f"Cảnh báo người lớn ({rule.get('adult_severity', 'WARNING')}): {rule.get('adult_message', rule.get('mechanism', ''))}. "
                    + (f"Cảnh báo sơ sinh <= {rule.get('neonate_cutoff_days', 28)} ngày ({rule.get('neonate_severity', 'CRITICAL')}): {rule.get('neonate_message', '')}. " if rule.get("age_dependent") else "")
                    + f"Thực hành điều dưỡng bắt buộc: {rule.get('nursing_action', rule.get('management', ''))}."
                )
                out.append({
                    "chunk_id": f"chk-pharm-iv-{rid}",
                    "domain": "pharmacy",
                    "doc_type": "guideline",
                    "drug": da,
                    "drugs_mentioned": [da] + b_list,
                    "title": f"Tương kỵ Tĩnh mạch Y-Site: {da}",
                    "section_title": "Tương kỵ Đường truyền Tĩnh mạch",
                    "text": txt,
                    "source_id": rule.get("source_id", "src-vn-duoc-thu-2022"),
                    "status": "current",
                    "access": "open",
                    "effective_year": 2022,
                })

        lact_path = REPO_ROOT / "knowledge" / "shared_standards" / "lactation_safety.yaml"
        if lact_path.exists():
            ldata = yaml.safe_load(lact_path.read_text(encoding="utf-8")) or {}
            for r in ldata.get("lactation_safety_rules", []):
                rlvl = str(r.get("risk_level") or "").upper()
                if rlvl not in ("CONTRAINDICATED", "CAUTION"):
                    continue
                dname = str(r.get("drug_name") or "").strip().lower()
                if not dname:
                    continue
                txt = (
                    f"[Nguồn: Cơ sở dữ liệu An toàn Cho con bú NCBI LactMed (2024) | Áp dụng: {dname}]\n"
                    f"Phân tầng an toàn cho con bú của {dname}: {rlvl}. {r.get('summary', '')}"
                )
                out.append({
                    "chunk_id": f"chk-pharm-lact-{dname.replace(' ', '_')}",
                    "domain": "pharmacy",
                    "doc_type": "lactmed",
                    "drug": dname,
                    "drugs_mentioned": [dname],
                    "title": f"An toàn Cho con bú (LactMed): {dname}",
                    "section_title": f"Mức nguy cơ: {rlvl}",
                    "text": txt,
                    "source_id": "SRC_NCBI_LACTMED_2024",
                    "status": "current",
                    "access": "open",
                    "effective_year": 2024,
                })
        return out

    def ingest_pharmacy_gold_chunks(self) -> int:
        """Nạp toàn bộ chunks Dược vào Qdrant (giữ nguyên lactmed/livertox, lọc rác PUA/stub, dọn điểm mồ côi)."""
        if self._client is None:
            return 0
        from qdrant_client import models

        pharm_gold = REPO_ROOT / "data" / "pharmacist" / "gold" / "chunks.jsonl"
        chunks: List[Dict[str, Any]] = []
        if pharm_gold.exists():
            for line in pharm_gold.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                d = json.loads(line)
                clean_body = PreEmbeddingSanitizer.sanitize_text(d.get("text") or "")
                if not PreEmbeddingSanitizer.is_valid_chunk(clean_body, min_len=50):
                    continue
                d["domain"] = "pharmacy"
                d["doc_type"] = self._classify_pharmacy_doc_type(d)
                d["text"] = clean_body
                d["effective_year"] = self._extract_effective_year(d, default=2024)
                chunks.append(d)

        chunks.extend(self._build_curated_pharmacy_yaml_chunks())
        if not chunks:
            return 0

        batch_size = 64
        total = 0
        valid_ids: set[str] = set()
        for i in range(0, len(chunks), batch_size):
            batch = chunks[i : i + batch_size]
            texts = [
                PreEmbeddingSanitizer.sanitize_text(
                    b.get("embed_text")
                    or f"{b.get('doc_title') or b.get('title') or ''} | {b.get('section_title') or ''} | {b.get('text') or ''}"
                )
                for b in batch
            ]
            dense_vectors = self._embed_texts(texts)
            sparse_vectors = self._embed_sparse_texts(texts)

            points = []
            for b, _, d_vec, s_vec in zip(batch, texts, dense_vectors, sparse_vectors):
                cid = str(b.get("chunk_id") or uuid.uuid4())
                pt_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"carepulse-pharmacy-{cid}"))
                valid_ids.add(pt_id)
                payload = {k: v for k, v in b.items() if k != "embed_text"}
                payload["chunk_id"] = cid
                payload["domain"] = "pharmacy"
                payload["title"] = b.get("doc_title") or b.get("title") or "Dược thư Quốc gia"
                payload["section_title"] = b.get("section_title") or ""
                payload["text"] = b.get("text") or ""
                payload["source_id"] = b.get("source_id") or "S-BYT-2147-2026"
                payload["status"] = b.get("status", "current")
                payload["access"] = b.get("access", "open")
                payload["effective_year"] = b.get("effective_year", 2024)

                vector_dict: Dict[str, Any] = {"dense": d_vec}
                if s_vec is not None and hasattr(s_vec, "indices") and len(s_vec.indices) > 0:
                    vector_dict["sparse"] = models.SparseVector(
                        indices=s_vec.indices.tolist(),
                        values=s_vec.values.tolist(),
                    )

                points.append(models.PointStruct(id=pt_id, vector=vector_dict, payload=payload))

            self._client.upsert(collection_name=self.collection_name, points=points)
            total += len(points)

        self._purge_stale_domain_points("pharmacy", valid_ids)
        self._gold_cache.pop("pharmacy", None)
        self._gold_cache.pop("all", None)
        logger.info(f"Ingested {total} Pharmacy chunks into {self.collection_name}")
        return total

    def ingest_nursing_gold_chunks(self) -> int:
        """
        Nạp chunks Điều dưỡng vào Qdrant (gắn đủ meta/ICD-10/CP03 và tách nháp OCR chưa kiểm chứng sang status='draft_ocr').
        """
        if self._client is None:
            return 0
        from qdrant_client import models

        nurse_gold = REPO_ROOT / "data" / "nurse" / "gold"
        if not nurse_gold.exists():
            return 0

        qt_icd_map = {
            "qt01": ["J44.1", "J44.9", "J18.9"],
            "qt03": ["I50.9", "I21.9"],
            "qt04": ["I21.9", "I20.0", "I25.1"],
        }

        all_chunks: List[Dict[str, Any]] = []
        for jf in sorted(nurse_gold.glob("*.jsonl")):
            fname = jf.name
            for line in jf.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                d = json.loads(line)
                d["domain"] = "nursing"
                d["source_file"] = fname
                raw_text = d.get("text", "")
                clean_text = PreEmbeddingSanitizer.sanitize_text(raw_text)
                meta = d.get("meta") if isinstance(d.get("meta"), dict) else {}
                is_unverified_ocr = d.get("trang_thai") == "nhap_ocr_chua_kiem" or meta.get("trang_thai") == "nhap_ocr_chua_kiem"

                if "m1" in fname:
                    d["doc_type"] = "sop_procedure"
                    d["source_id"] = "src-nurse-cp03"
                    van_ban = d.get("nguon", {}).get("ma_van_ban", "Quy trình Điều dưỡng CP03")
                    d["title"] = f"Quy trình {van_ban}"
                    d["section_title"] = f"Mục {d.get('nguon', {}).get('muc', '1')}"
                    d["cp03_codes"] = [van_ban]
                elif "qt" in fname:
                    d["doc_type"] = "nursing_care_pathway"
                    d["source_id"] = "src-nurse-cp03"
                    d["title"] = d.get("title") or f"Lộ trình Chăm sóc {fname}"
                    for qt_key, icd_list in qt_icd_map.items():
                        if qt_key in fname:
                            d["cp03_codes"] = [qt_key]
                            d["icd10_codes"] = icd_list
                            d["quy_trinh"] = qt_key
                            break
                elif "nic" in fname:
                    d["doc_type"] = "nic_handbook"
                    d["source_id"] = "src-nic-noc-7th"
                    d["title"] = d.get("title") or "Sổ tay Can thiệp Điều dưỡng NIC"
                else:
                    if not PreEmbeddingSanitizer.is_valid_chunk(clean_text, min_len=120):
                        continue
                    d["doc_type"] = "nanda_care_plan"
                    d["source_id"] = "src-nanda-i-2023"
                    d["title"] = d.get("title") or "Kế hoạch Chăm sóc NANDA-I / NIC / NOC"
                    d["section_title"] = meta.get("ma_nanda") or ""
                    is_unverified_ocr = True

                d["text"] = clean_text
                d["is_ocr_draft"] = bool(is_unverified_ocr)
                d["status"] = "draft_ocr" if is_unverified_ocr else d.get("status", "current")
                d["access"] = d.get("access", "open")
                d["effective_year"] = 2023
                all_chunks.append(d)

        batch_size = 64
        total = 0
        valid_ids: set[str] = set()
        for i in range(0, len(all_chunks), batch_size):
            batch = all_chunks[i : i + batch_size]
            texts = [
                f"{b.get('title', '')} | {b.get('section_title', '')} | {b.get('text', '')}"
                for b in batch
            ]
            dense_vectors = self._embed_texts(texts)
            sparse_vectors = self._embed_sparse_texts(texts)

            points = []
            for b, _, d_vec, s_vec in zip(batch, texts, dense_vectors, sparse_vectors):
                cid = str(b.get("id") or b.get("chunk_id") or uuid.uuid4())
                pt_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"carepulse-nursing-{cid}"))
                valid_ids.add(pt_id)
                payload = dict(b)
                payload["chunk_id"] = cid
                payload["domain"] = "nursing"
                payload["text"] = b.get("text", "")

                vector_dict: Dict[str, Any] = {"dense": d_vec}
                if s_vec is not None and hasattr(s_vec, "indices") and len(s_vec.indices) > 0:
                    vector_dict["sparse"] = models.SparseVector(
                        indices=s_vec.indices.tolist(),
                        values=s_vec.values.tolist(),
                    )

                points.append(models.PointStruct(id=pt_id, vector=vector_dict, payload=payload))

            self._client.upsert(collection_name=self.collection_name, points=points)
            total += len(points)

        self._purge_stale_domain_points("nursing", valid_ids)
        self._gold_cache.pop("nursing", None)
        self._gold_cache.pop("all", None)
        logger.info(f"Ingested {total} Nursing chunks into {self.collection_name}")
        return total

    def ingest_all(self) -> Dict[str, int]:
        """Nạp đồng bộ toàn bộ dữ liệu 3 phân hệ vào Qdrant."""
        logger.info("Starting ingest_all into UnifiedQdrantStore...")
        p_cnt = self.ingest_pharmacy_gold_chunks()
        n_cnt = self.ingest_nursing_gold_chunks()
        d_cnt = self.ingest_doctor_knowledge()
        total = p_cnt + n_cnt + d_cnt
        logger.info(f"ingest_all complete: {total} total points (pharmacy={p_cnt}, nursing={n_cnt}, doctor={d_cnt})")
        return {"pharmacy": p_cnt, "nursing": n_cnt, "doctor": d_cnt, "total": total}

    def search_chunks(
        self,
        query: str,
        domain: Optional[str] = None,
        doc_type: Optional[str] = None,
        limit: int = 5,
        filters: Optional[Dict[str, Any]] = None,
        drugs: Optional[List[str]] = None,
        doc_types: Optional[List[str]] = None,
        filter_spec: Optional[ClinicalFilterSpec] = None,
        precomputed_query_vecs: Optional[Tuple[List[float], Any]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Tìm kiếm chunk tương đồng trong kho vector hợp nhất (trả về đúng thứ tự điểm giảm dần Top-K;
        bên gọi xây dựng prompt LLM sẽ áp dụng LITM ở bước cuối để không làm rơi mất Rank 2/Rank 4).
        """
        norm_domain = self._normalize_domain(domain)
        qdrant_ok = False
        if self._client is not None:
            try:
                from qdrant_client import models

                if filter_spec is not None:
                    qdrant_filter = clinical_filter_engine.to_qdrant_filter(filter_spec)
                else:
                    must_conditions: List[Any] = []
                    if norm_domain:
                        must_conditions.append(models.FieldCondition(key="domain", match=models.MatchValue(value=norm_domain)))
                    if doc_type:
                        if doc_type in ("sop_procedure", "nursing_sop"):
                            must_conditions.append(models.FieldCondition(key="doc_type", match=models.MatchAny(any=["sop_procedure", "nursing_sop"])))
                        else:
                            must_conditions.append(models.FieldCondition(key="doc_type", match=models.MatchValue(value=doc_type)))
                    elif doc_types:
                        expanded_types = set(doc_types)
                        if "nursing_sop" in expanded_types or "sop_procedure" in expanded_types:
                            expanded_types.add("nursing_sop")
                            expanded_types.add("sop_procedure")
                        must_conditions.append(models.FieldCondition(key="doc_type", match=models.MatchAny(any=list(expanded_types))))
                    if filters:
                        for k, v in filters.items():
                            if k not in ("domain", "doc_type", "doc_types", "drugs") and v is not None:
                                if isinstance(v, (list, tuple)):
                                    must_conditions.append(models.FieldCondition(key=k, match=models.MatchAny(any=list(v))))
                                else:
                                    must_conditions.append(models.FieldCondition(key=k, match=models.MatchValue(value=v)))

                    should_conditions: Optional[List[Any]] = None
                    if drugs and norm_domain in (None, "pharmacy"):
                        norm_d = [str(d).strip().lower() for d in drugs if d]
                        if norm_d:
                            should_conditions = [
                                models.FieldCondition(key="drug", match=models.MatchAny(any=norm_d)),
                                models.FieldCondition(key="drugs_mentioned", match=models.MatchAny(any=norm_d)),
                            ]

                    qdrant_filter = models.Filter(
                        must=must_conditions if must_conditions else None,
                        should=should_conditions if should_conditions else None,
                    ) if (must_conditions or should_conditions) else None

                if precomputed_query_vecs is not None:
                    query_dense, query_sparse = precomputed_query_vecs
                else:
                    query_dense = self._embed_query(query)
                    query_sparse = self._embed_query_sparse(query)

                prefetch_k = max(limit * 4, 24)
                prefetch_list = [
                    models.Prefetch(
                        query=query_dense,
                        using="dense",
                        filter=qdrant_filter,
                        limit=prefetch_k,
                        score_threshold=0.18,
                    )
                ]
                if query_sparse is not None and hasattr(query_sparse, "indices") and len(query_sparse.indices) > 0:
                    prefetch_list.append(
                        models.Prefetch(
                            query=models.SparseVector(
                                indices=query_sparse.indices.tolist(),
                                values=query_sparse.values.tolist(),
                            ),
                            using="sparse",
                            filter=qdrant_filter,
                            limit=prefetch_k,
                        )
                    )

                try:
                    if len(prefetch_list) > 1:
                        res = self._client.query_points(
                            collection_name=self.collection_name,
                            prefetch=prefetch_list,
                            query=models.FusionQuery(fusion=models.Fusion.RRF),
                            limit=limit,
                            with_payload=True,
                        )
                    else:
                        res = self._client.query_points(
                            collection_name=self.collection_name,
                            query=query_dense,
                            using="dense",
                            query_filter=qdrant_filter,
                            limit=limit,
                            with_payload=True,
                        )
                except Exception as query_exc:
                    logger.debug(f"Prefetch/RRF query failed, falling back to dense: {query_exc}")
                    res = self._client.query_points(
                        collection_name=self.collection_name,
                        query=query_dense,
                        using="dense",
                        query_filter=qdrant_filter,
                        limit=limit,
                        with_payload=True,
                    )

                qdrant_ok = True
                results = []
                for pt in res.points:
                    p = dict(pt.payload or {})
                    p["id"] = pt.id
                    raw_score = float(pt.score)
                    yr_int = self._extract_effective_year(p, default=2024)
                    t_weight = unified_retrieval_fabric.compute_temporal_weight(yr_int)
                    p["raw_score"] = raw_score
                    p["temporal_weight"] = t_weight
                    p["effective_score"] = round(raw_score * t_weight, 4)
                    p["score"] = p["effective_score"]
                    results.append(p)

                if results:
                    self.last_retrieval_mode = "REAL_HYBRID"
                    results.sort(key=lambda x: x["effective_score"], reverse=True)
                    return results[:limit]
            except Exception as e:
                logger.debug(f"Qdrant vector search handled: {e}")

        # 2. Deterministic lexical fallback qua gold chunks (chỉ gắn cờ DEGRADED khi Qdrant lỗi/không khả dụng)
        self.last_retrieval_mode = "REAL_HYBRID" if qdrant_ok else "DEGRADED"
        gold_chunks = self._get_gold_chunks(norm_domain)
        if not gold_chunks:
            return []

        type_set = set(doc_types or ([doc_type] if doc_type else []))
        if "sop_procedure" in type_set or "nursing_sop" in type_set:
            type_set.add("sop_procedure")
            type_set.add("nursing_sop")

        drug_set = {str(d).lower().strip() for d in (drugs or []) if d}
        tokens = set(re.findall(r"\w+", query.lower()))
        scored: List[Tuple[float, Dict[str, Any]]] = []

        for c in gold_chunks:
            if type_set and c.get("doc_type") not in type_set:
                continue
            if drug_set:
                mentioned = {str(m).lower().strip() for m in (c.get("drugs_mentioned") or [])}
                c_drug = str(c.get("drug") or "").lower().strip()
                drug_hit = (c_drug in drug_set) or bool(mentioned & drug_set)
                # Giữ thêm đoạn tổng quát (không gắn thuốc cụ thể) với điểm thấp hơn nếu khống chế thuốc quá hẹp
                if not drug_hit and (c_drug or mentioned):
                    continue

            text = (c.get("text") or c.get("content") or "").lower()
            title = (c.get("title") or c.get("doc_title") or "").lower()
            combined = f"{title} {text}"
            base_overlap = sum(1 for tok in tokens if tok in combined)
            if base_overlap > 0:
                drug_val = str(c.get("drug") or "").lower()
                drug_match = 1 if (drug_val and drug_val in tokens) or any(d.lower() in tokens for d in (c.get("drugs_mentioned") or [])) else 0
                title_match = sum(1 for tok in tokens if tok in title)
                effective_overlap = base_overlap + (3 * drug_match) + (2 * title_match)
                score = min(1.0, round(effective_overlap / (len(tokens) + 1e-5), 4))
                c_copy = dict(c)
                c_copy["score"] = score
                scored.append((score, c_copy))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [item[1] for item in scored[:limit]]

    def retrieve_with_filter_engine(
        self,
        query: str,
        role: str,
        task: Optional[str] = None,
        encounter: Any = None,
        runtime_overrides: Optional[Dict[str, Any]] = None,
    ) -> Tuple[List[Dict[str, Any]], FilterExecutionTrace]:
        """
        Giao diện cấp cao kết nối trực tiếp ClinicalRetrievalFilterEngine
        với cơ chế Progressive Filter Relaxation (Levels 0..3).
        """
        spec = clinical_filter_engine.build_filter_spec(
            role=role,
            task=task,
            encounter=encounter,
            query=query,
            runtime_overrides=runtime_overrides,
        )

        precomputed = (
            (self._embed_query(query), self._embed_query_sparse(query))
            if self._client is not None
            else None
        )

        def search_fn(current_spec: ClinicalFilterSpec) -> List[Dict[str, Any]]:
            return self.search_chunks(
                query=query,
                limit=current_spec.top_k,
                filter_spec=current_spec,
                precomputed_query_vecs=precomputed,
            )

        results, trace = clinical_filter_engine.execute_with_relaxation(search_fn, spec)
        return results, trace

    def _get_gold_chunks(self, domain: Optional[str] = None) -> List[Dict[str, Any]]:
        """Đọc và nạp các chunk mẫu từ thư mục data/*/gold/ để làm fallback tin cậy."""
        domain = self._normalize_domain(domain)
        cache_key = domain or "all"
        if cache_key in self._gold_cache:
            return self._gold_cache[cache_key]

        chunks: List[Dict[str, Any]] = []

        # Domain doctor
        if domain in (None, "doctor"):
            d_gold = REPO_ROOT / "data" / "doctor" / "gold" / "chunks.jsonl"
            if d_gold.exists():
                try:
                    for line in d_gold.read_text(encoding="utf-8").splitlines():
                        if line.strip():
                            d = json.loads(line)
                            d["domain"] = "doctor"
                            d["doc_type"] = d.get("doc_type", "clinical_guideline")
                            chunks.append(d)
                except Exception as e:
                    logger.debug("Failed loading doctor gold chunks: %s", e)

        # Domain pharmacy
        if domain in (None, "pharmacy"):
            p_gold = REPO_ROOT / "data" / "pharmacist" / "gold" / "chunks.jsonl"
            if p_gold.exists():
                try:
                    for line in p_gold.read_text(encoding="utf-8").splitlines():
                        if line.strip():
                            d = json.loads(line)
                            d["domain"] = "pharmacy"
                            d["doc_type"] = self._classify_pharmacy_doc_type(d)
                            d["title"] = d.get("doc_title") or d.get("title") or "Dược thư Quốc gia"
                            d["section_title"] = d.get("section_title") or ""
                            chunks.append(d)
                except Exception as e:
                    logger.debug("Failed loading pharmacy gold chunks: %s", e)

        # Domain nursing
        if domain in (None, "nursing"):
            n_gold = REPO_ROOT / "data" / "nurse" / "gold"
            if n_gold.exists():
                for jf in sorted(n_gold.glob("*.jsonl")):
                    fname = jf.name
                    try:
                        for line in jf.read_text(encoding="utf-8").splitlines():
                            if line.strip():
                                d = json.loads(line)
                                d["domain"] = "nursing"
                                if "m1" in fname:
                                    d["doc_type"] = "sop_procedure"
                                    d["source_id"] = "src-nurse-cp03"
                                    van_ban = d.get("nguon", {}).get("ma_van_ban", "Quy trình Điều dưỡng CP03")
                                    d["title"] = f"Quy trình {van_ban}"
                                    d["section_title"] = f"Mục {d.get('nguon', {}).get('muc', '1')}"
                                elif "qt" in fname:
                                    d["doc_type"] = "nursing_care_pathway"
                                    d["source_id"] = "src-nurse-cp03"
                                    d["title"] = d.get("title") or f"Lộ trình Chăm sóc {fname}"
                                elif "nic" in fname:
                                    d["doc_type"] = "nic_handbook"
                                    d["source_id"] = "src-nic-noc-7th"
                                    d["title"] = d.get("title") or "Sổ tay Can thiệp Điều dưỡng NIC"
                                else:
                                    d["doc_type"] = "nanda_care_plan"
                                    d["source_id"] = "src-nanda-i-2023"
                                    d["title"] = d.get("title") or "Kế hoạch Chăm sóc NANDA-I / NIC / NOC"
                                    d["section_title"] = d.get("meta", {}).get("ma_nanda") or ""
                                chunks.append(d)
                    except Exception as e:
                        logger.debug("Failed loading nursing gold chunks: %s", e)

        self._gold_cache[cache_key] = chunks
        return chunks


_SINGLETON_STORE: Optional[UnifiedQdrantStore] = None
_STORE_LOCK = threading.Lock()


def get_unified_vector_store() -> UnifiedQdrantStore:
    """Lấy singleton instance của UnifiedQdrantStore (thread-safe)."""
    global _SINGLETON_STORE
    if _SINGLETON_STORE is None:
        with _STORE_LOCK:
            if _SINGLETON_STORE is None:
                _SINGLETON_STORE = UnifiedQdrantStore()
    return _SINGLETON_STORE


def peek_retrieval_mode() -> str:
    """Kiểm tra nhanh chế độ truy xuất hiện tại mà không tranh khóa file Qdrant."""
    if _SINGLETON_STORE is not None:
        if _SINGLETON_STORE.retrieval_mode == "DEGRADED" or getattr(_SINGLETON_STORE, "last_retrieval_mode", "") == "DEGRADED":
            return "DEGRADED"
        return "REAL_HYBRID"
    storage_db = DEFAULT_QDRANT_PATH / "collection" / DEFAULT_COLLECTION / "storage.sqlite"
    if not DEFAULT_QDRANT_PATH.exists() or not storage_db.exists():
        return "DEGRADED"
    return "REAL_HYBRID"

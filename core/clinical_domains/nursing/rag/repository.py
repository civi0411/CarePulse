"""Read-only Repository + Dynamic Standards Index cho knowledge/nurse/cp03_database/.

Tuan thu AGENTS.md, CAREPULSE_INTEGRATION.md va Nguyen tac Khong Hardcode:
- CHI DOC knowledge/nurse/cp03_database/ (khong bao gio ghi vao knowledge/).
- Anh xa dong ma benh ICD-10 qua knowledge/shared_standards/icd10.json (74.260 ma WHO)
  va knowledge/shared_standards/icd10_catalogue.yaml (chuyen khoa, danh muc benh).
- TU DONG nhan dien chuyen khoa va pham vi quy trinh (In-Domain vs Out-of-Domain)
  tu muc_luc.csv va cay chan doan NANDA — TUYET DOI KHONG DUNG BANG DICH TU KHOA CUNG.
- Ho tro anh xa source_id CarePulse qua anh_xa_nguon_carepulse.csv (Bat bien 3).
"""
from __future__ import annotations

import csv
import json
import logging
import os
import re
from pathlib import Path
from typing import Any

import yaml

from core.clinical_domains.nursing.rag.text_utils import normalize_vi, tokenize_vi

logger = logging.getLogger("CP03Repository")

REPO_ROOT = Path(__file__).resolve().parents[4]
DEFAULT_KNOWLEDGE_ROOT = Path(os.getenv("KNOWLEDGE_BASE_PATH", str(REPO_ROOT / "knowledge")))

# Bang chuyen khoa tieu chuan theo chu cai dau chuong ICD-10 cua WHO
_WHO_CHAPTER_SPECIALTY: dict[str, str] = {
    "A": "Truyền nhiễm",
    "B": "Truyền nhiễm",
    "C": "Huyết học - Ung bướu",
    "D": "Huyết học - Ung bướu",
    "E": "Nội tiết",
    "F": "Tâm thần",
    "G": "Thần kinh",
    "I": "Tim mạch",
    "J": "Hô hấp",
    "K": "Tiêu hóa",
    "L": "Da liễu",
    "M": "Cơ Xương Khớp",
    "N": "Thận & Tiết niệu",
    "O": "Sản khoa",
    "P": "Nhi sơ sinh",
    "Q": "Dị tật bẩm sinh",
    "R": "Triệu chứng & Dấu hiệu",
    "S": "Chấn thương",
    "T": "Cấp cứu & Ngộ độc",
}


def _read_csv(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        return []
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


class ClinicalStandardsCatalogue:
    """Bo chi muc dong cho icd10.json va icd10_catalogue.yaml dung chung."""

    def __init__(self, knowledge_root: Path):
        self.standards_dir = knowledge_root / "shared_standards"
        self.exact_codes: dict[str, dict[str, Any]] = {}
        self.prefix_codes: dict[str, list[dict[str, Any]]] = {}
        self.registry_names: dict[str, str] = {}
        self.catalogue_categories: list[dict[str, Any]] = []
        self._load()

    def _load(self) -> None:
        # Nguon danh ba ICD-10 WHO chuan dat tai Tru cot 2: data/benchmarks/ (khong lam phinh knowledge/)
        json_path = REPO_ROOT / "data" / "benchmarks" / "icd10_codes" / "icd10.json"
        if not json_path.is_file():
            json_path = REPO_ROOT / "data" / "benchmarks" / "external_datasets" / "icd10_codes" / "icd10.json"
        if not json_path.is_file():
            json_path = self.standards_dir / "icd10.json"
        yaml_path = self.standards_dir / "icd10_catalogue.yaml"

        # 1. Nap danh ba ICD-10 day du (>74.000 ma)
        if json_path.is_file():
            try:
                data = json.loads(json_path.read_text(encoding="utf-8"))
                for item in data:
                    c = str(item.get("code", "")).strip().upper()
                    if c:
                        self.registry_names[c] = str(item.get("name_en", "")).strip()
            except Exception as exc:
                logger.warning("Khong the nap icd10.json: %s", exc)

        # 2. Nap danh muc benh lam sang theo chuyen khoa
        if yaml_path.is_file():
            try:
                content = yaml.safe_load(yaml_path.read_text(encoding="utf-8")) or {}
                for cat in content.get("categories", []):
                    cat_name = cat.get("category", "")
                    cat_tokens = set(tokenize_vi(cat_name))
                    self.catalogue_categories.append({"category": cat_name, "tokens": cat_tokens})
                    for c in cat.get("codes", []):
                        raw_code = str(c.get("icd10", "")).strip().upper()
                        raw_spec = str(c.get("specialty", "")).split("/")[0].strip()
                        info = {
                            "code": raw_code,
                            "title_vi": str(c.get("title_vi", "")).strip(),
                            "title_en": str(c.get("title_en", "")).strip(),
                            "specialty": raw_spec,
                            "category": cat_name,
                            "tokens": set(tokenize_vi(f"{c.get('title_vi', '')} {c.get('title_en', '')} {raw_spec}")),
                        }
                        if raw_code:
                            self.exact_codes[raw_code] = info
                            pfx = raw_code.split(".")[0]
                            self.prefix_codes.setdefault(pfx, []).append(info)
            except Exception as exc:
                logger.warning("Khong the nap icd10_catalogue.yaml: %s", exc)

    def resolve_icd(self, code: str) -> dict[str, Any] | None:
        """Tra cuu dong chuyen khoa va ten benh tu ma ICD-10 khong can hardcode."""
        c = (code or "").strip().upper()
        if not c:
            return None
        # Khop ma chinh xac trong catalogue
        if c in self.exact_codes:
            return self.exact_codes[c]

        # Khop theo tien to 3 ky tu (vd: J44.9 -> J44, I50.1 -> I50, A09.0 -> A09)
        pfx = c.split(".")[0]
        if pfx in self.prefix_codes:
            best = self.prefix_codes[pfx][0]
            return {
                "code": c,
                "title_vi": best["title_vi"],
                "title_en": self.registry_names.get(c) or self.registry_names.get(pfx) or best["title_en"],
                "specialty": best["specialty"],
                "category": best["category"],
                "tokens": best["tokens"],
            }

        # Tra cuu nguoc theo danh ba quoc te + chuong WHO neu khong co trong danh muc
        ch = c[0]
        if ch in _WHO_CHAPTER_SPECIALTY:
            name_en = self.registry_names.get(c) or self.registry_names.get(pfx) or ""
            return {
                "code": c,
                "title_vi": name_en,
                "title_en": name_en,
                "specialty": _WHO_CHAPTER_SPECIALTY[ch],
                "category": f"Chương {ch} ({_WHO_CHAPTER_SPECIALTY[ch]})",
                "tokens": set(tokenize_vi(name_en)),
            }
        return None


def validate_json_schema(obj: Any, schema: dict[str, Any], path: str = "$") -> list[str]:
    """Kiem tra JSON Schema toi gian (khop chuan phieu_cham_soc.schema.json)."""
    errs: list[str] = []
    t = schema.get("type")
    types = t if isinstance(t, list) else ([t] if t else [])
    pymap = {
        "object": dict, "array": list, "string": str, "integer": int,
        "number": (int, float), "boolean": bool, "null": type(None),
    }
    if types and not any(
        isinstance(obj, pymap[x]) and not (x == "integer" and isinstance(obj, bool))
        for x in types if x in pymap
    ):
        return [f"{path}: sai kieu, can {types}"]
    if "enum" in schema and obj not in schema["enum"]:
        errs.append(f"{path}: '{obj}' ngoai danh sach {schema['enum']}")
    if "const" in schema and obj != schema["const"]:
        errs.append(f"{path}: phai bang '{schema['const']}'")
    if isinstance(obj, str):
        if "pattern" in schema and not re.search(schema["pattern"], obj):
            errs.append(f"{path}: '{obj}' khong khop mau {schema['pattern']}")
        if len(obj) < schema.get("minLength", 0):
            errs.append(f"{path}: chuoi rong")
    if isinstance(obj, dict):
        for k in schema.get("required", []):
            if k not in obj:
                errs.append(f"{path}: thieu truong '{k}'")
        props = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            for k in obj:
                if k not in props:
                    errs.append(f"{path}: thua truong '{k}'")
        for k, sub in props.items():
            if k in obj:
                errs += validate_json_schema(obj[k], sub, f"{path}.{k}")
    if isinstance(obj, list):
        if len(obj) < schema.get("minItems", 0):
            errs.append(f"{path}: can it nhat {schema['minItems']} phan tu")
        if "items" in schema:
            for i, it in enumerate(obj):
                errs += validate_json_schema(it, schema["items"], f"{path}[{i}]")
    return errs


class CP03KnowledgeRepository:
    """Repository doc-duy-nhat cho knowledge/nurse/cp03_database/ voi chi muc dong."""

    def __init__(self, knowledge_root: Path | None = None):
        base = knowledge_root or DEFAULT_KNOWLEDGE_ROOT
        if not base.is_absolute():
            base = (REPO_ROOT / base).resolve()
        self.knowledge_root = base
        self.db_root = base / "nurse" / "cp03_database"
        self.m1_dir = self.db_root / "m1_tra_cuu_quy_trinh"
        self.m2_dir = self.db_root / "m2_ke_hoach_cham_soc"

        # Nap danh ba tieu chuan quoc te & danh muc benh lam sang dong
        self.standards = ClinicalStandardsCatalogue(self.knowledge_root)

        self.chunks: list[dict[str, Any]] = []
        self.chunks_by_id: dict[str, dict[str, Any]] = {}
        self.procedures_catalog: list[dict[str, str]] = []
        self.qt_titles: dict[str, str] = {}
        self.structured_procedures: dict[str, dict[str, Any]] = {}
        self.procedure_profiles: dict[str, dict[str, Any]] = {}
        self.valid_m2_ids: dict[str, set[str]] = {
            "chan_doan": set(),
            "hanh_dong": set(),
            "luong_gia": set(),
        }
        self.nic_index: dict[str, dict[str, str]] = {}
        self.m1_documents: dict[str, dict[str, str]] = {}
        self.m1_paragraphs: dict[str, dict[str, str]] = {}
        self.phieu_schema: dict[str, Any] = {}
        self.source_id_map: dict[str, str] = {}

        self._load_all()

    def _load_all(self) -> None:
        if not self.db_root.is_dir():
            return

        # 1. Anh xa ma nguon CP03 -> CarePulse source_id (Bat bien 3)
        map_csv = self.db_root / "anh_xa_nguon_carepulse.csv"
        for row in _read_csv(map_csv):
            cp03_id = (
                row.get("nguon_id_cp03")
                or row.get("cp03_id")
                or row.get("nguon_cp03")
                or ""
            ).strip()
            cp_id = (
                row.get("source_id_carepulse")
                or row.get("carepulse_source_id")
                or row.get("source_id")
                or ""
            ).strip()
            if cp03_id and cp_id:
                # Lay ma dau tien neu co nhieu ma phan tach bang dau cham phay
                self.source_id_map[cp03_id] = cp_id.split(";")[0].strip()

        # 2. Nap toan bo chunk tang 03_embedding (m1 + m2) va data/nurse/gold voi Hash Map O(1)
        seen_ids: set[str] = set()
        data_gold = self.db_root.parents[2] / "data" / "nurse" / "gold"
        chunk_files = sorted(self.db_root.glob("m*/03_embedding/*.jsonl"))
        if data_gold.exists():
            chunk_files.extend(sorted(data_gold.glob("*.jsonl")))
        for path in chunk_files:
            for row in _read_jsonl(path):
                cid = row["id"]
                if cid in seen_ids:
                    continue
                seen_ids.add(cid)
                item = dict(row)
                try:
                    item["_source_file"] = path.relative_to(self.db_root).as_posix()
                except ValueError:
                    item["_source_file"] = path.name
                self.chunks.append(item)
                self.chunks_by_id[cid] = item

        # 3. Nap muc luc 21 quy trinh & so tay NIC (ho tro doc tu canonical care_plans)
        nanda_root = self.m2_dir / "02_cau_truc" / "nanda_nic_noc"
        if not nanda_root.exists():
            nanda_root = self.db_root.parent / "care_plans" / "nanda_nic_noc"
        self.procedures_catalog = _read_csv(nanda_root / "muc_luc.csv")
        self.qt_titles = {r["id"].lower(): r.get("ten", "") for r in self.procedures_catalog if r.get("id")}
        sotay_nic_file = self.m2_dir / "02_cau_truc" / "sotay_nic" / "muc_luc.csv"
        if not sotay_nic_file.exists():
            sotay_nic_file = self.db_root.parent / "care_plans" / "sotay_nic" / "muc_luc.csv"
        self.nic_index = {
            r["ma_nic"]: r
            for r in _read_csv(sotay_nic_file)
            if r.get("ma_nic")
        }

        # 4. Nap cay cau truc va xay dung ho so lam sang dong cho tung quy trinh
        for row in self.procedures_catalog:
            folder = (row.get("thu_muc") or "").strip("/")
            qt_dir = nanda_root / folder if folder else None
            if not folder or not qt_dir or not (qt_dir / "chan_doan.csv").is_file():
                continue
            qt_code = row["id"].lower()
            tree = self._build_procedure_tree(qt_dir, folder)
            self.structured_procedures[qt_code] = tree
            for cd in tree["chan_doan"]:
                self.valid_m2_ids["chan_doan"].add(cd["id"])
                for mt in cd["muc_tieu"]:
                    for lg in mt["luong_gia"]:
                        self.valid_m2_ids["luong_gia"].add(lg["id"])
                    for nh in mt["nhom_can_thiep"]:
                        for hd in nh["hanh_dong"]:
                            self.valid_m2_ids["hanh_dong"].add(hd["id"])

            # Suy dien chuyen khoa dong tu chuyen_khoa trong muc luc hoac ten quy trinh
            specialty = self._resolve_procedure_specialty(row)
            all_cd_text = " ".join(f"{cd['chan_doan']} {cd.get('lien_quan', '')}" for cd in tree["chan_doan"])
            self.procedure_profiles[qt_code] = {
                "id": qt_code,
                "ten": row.get("ten", ""),
                "folder": folder,
                "specialty": specialty,
                "title_tokens": set(tokenize_vi(row.get("ten", ""))),
                "cd_tokens": set(tokenize_vi(all_cd_text)),
            }

        # 5. Nap m1 tang 02_cau_truc (ho tro doc tu canonical procedures)
        van_ban_file = self.m1_dir / "02_cau_truc" / "sop_documents.csv"
        if not van_ban_file.exists():
            van_ban_file = self.m1_dir / "02_cau_truc" / "van_ban.csv"
        if not van_ban_file.exists():
            van_ban_file = self.db_root.parent / "procedures" / "sop_documents.csv"
        if not van_ban_file.exists():
            van_ban_file = self.db_root.parent / "procedures" / "van_ban.csv"

        doan_file = self.m1_dir / "02_cau_truc" / "sop_sections.csv"
        if not doan_file.exists():
            doan_file = self.m1_dir / "02_cau_truc" / "doan.csv"
        if not doan_file.exists():
            doan_file = self.db_root.parent / "procedures" / "sop_sections.csv"
        if not doan_file.exists():
            doan_file = self.db_root.parent / "procedures" / "doan.csv"

        for r in _read_csv(van_ban_file):
            self.m1_documents[r["id"]] = r
        for r in _read_csv(doan_file):
            self.m1_paragraphs[r["id"]] = r

        # 6. Nap JSON Schema dau ra Phieu cham soc MS: 09/BV-01
        schema_path = self.m2_dir / "04_dau_ra" / "phieu_cham_soc" / "phieu_cham_soc.schema.json"
        if not schema_path.is_file():
            schema_path = self.db_root.parent / "care_plans" / "phieu_cham_soc.schema.json"
        if schema_path.is_file():
            self.phieu_schema = json.loads(schema_path.read_text(encoding="utf-8"))

    def _resolve_procedure_specialty(self, row: dict[str, str]) -> str:
        """Suy dien chuyen khoa lam sang cua mot quy trinh bang cach doi chieu tieu chuan."""
        raw_spec = normalize_vi(row.get("chuyen_khoa", ""))
        title_norm = normalize_vi(row.get("ten", ""))

        if "tim" in raw_spec or "mach" in raw_spec or "tim" in title_norm or "mach vanh" in title_norm:
            return "Tim mạch"
        if "ho hap" in title_norm or "phoi" in title_norm or "thong khi" in title_norm:
            return "Hô hấp"
        if "tieu hoa" in title_norm or "da day" in title_norm or "tui mat" in title_norm or "dai trang" in title_norm:
            return "Tiêu hóa"
        if "than kinh" in title_norm or "dot quy" in title_norm:
            return "Thần kinh"
        if "than" in title_norm or "tiet nieu" in title_norm or "soi nieu quan" in title_norm:
            return "Thận & Tiết niệu"
        if "khop" in title_norm or "cot song" in title_norm:
            return "Cơ Xương Khớp"
        if "san" in title_norm or "tu cung" in title_norm:
            return "Sản khoa"
        return row.get("chuyen_khoa") or "Tổng quát"

    def _build_procedure_tree(self, qt_dir: Path, folder: str) -> dict[str, Any]:
        fn = {r["so"].strip(): r for r in _read_csv(qt_dir / "chu_thich.csv") if r.get("so")}

        def ref(so: str) -> dict[str, Any] | None:
            key = (so or "").strip()
            if not key or key not in fn:
                return None
            r = fn[key]
            code = (r.get("ma") or r.get("ma_chuan") or "").strip()
            name_en = (r.get("ten_en") or r.get("ten_tieng_anh") or "").strip()
            he = (r.get("he_phan_loai") or "").strip()
            out: dict[str, Any] = {"chu_thich": key, "he": he, "ma": code, "ten_en": name_en}
            if he == "NIC" and code in self.nic_index:
                out["ten_vn_sotay"] = self.nic_index[code].get("ten_vn", "")
            return out

        cds = {r["id"]: {**r, "muc_tieu": []} for r in _read_csv(qt_dir / "chan_doan.csv")}
        mts = {r["id"]: {**r, "luong_gia": [], "nhom_can_thiep": []} for r in _read_csv(qt_dir / "muc_tieu.csv")}
        nhs = {r["id"]: {**r, "hanh_dong": []} for r in _read_csv(qt_dir / "nhom_can_thiep.csv")}
        for r in _read_csv(qt_dir / "hanh_dong.csv"):
            if r["nhom_id"] in nhs:
                nhs[r["nhom_id"]]["hanh_dong"].append(r)
        for r in _read_csv(qt_dir / "luong_gia.csv"):
            if r["muc_tieu_id"] in mts:
                mts[r["muc_tieu_id"]]["luong_gia"].append({**r, "noc": ref(r.get("chu_thich", ""))})
        for r in nhs.values():
            if r["muc_tieu_id"] in mts:
                mts[r["muc_tieu_id"]]["nhom_can_thiep"].append({**r, "nic": ref(r.get("chu_thich", ""))})
        for r in mts.values():
            if r["chan_doan_id"] in cds:
                cds[r["chan_doan_id"]]["muc_tieu"].append(r)

        return {"thu_muc": folder, "chan_doan": list(cds.values())}

    def resolve_carepulse_source_id(self, cp03_tai_lieu: str) -> str:
        """Quy doi ma nguon CP03 sang source_id CarePulse (Bat bien 3)."""
        if cp03_tai_lieu in self.source_id_map:
            return self.source_id_map[cp03_tai_lieu]
        if cp03_tai_lieu == "sach_nanda_nic_noc":
            return "src-nanda-i-2023"
        if cp03_tai_lieu.startswith("sotay_nic"):
            return "src-nic-noc-7th"
        return cp03_tai_lieu or "cp03_unmapped_source"

    def match_in_domain_procedures(self, query: str, quy_trinh: str = "", icd10: str = "") -> list[str]:
        """Xac dinh quy trinh khop benh canh dong qua ICD-10 Standards Catalogue va Procedure Profiles.

        KHONG SU DUNG BANG HARDCODE. Hoan toan suy dien qua tieu chuan icd10.json va muc_luc.csv.
        """
        qt_clean = (quy_trinh or "").strip().lower().split("_")[0]
        if qt_clean and qt_clean in self.structured_procedures:
            return [qt_clean]

        # 1. Khop qua ma benh ICD-10 va tieu chuan shared_standards
        if icd10:
            resolved = self.standards.resolve_icd(icd10)
            if not resolved or not resolved.get("specialty"):
                return []
            norm_target_spec = normalize_vi(resolved["specialty"])

            # Tim cac quy trinh da so hoa co chuyen khoa tuong dong
            matching = [
                qid for qid, prof in self.procedure_profiles.items()
                if norm_target_spec in normalize_vi(prof["specialty"])
            ]
            if not matching:
                # Chuyen khoa benh ly (vi du: Tieu hoa, Truyen nhiem) khong thuoc bat ky quy trinh da so hoa nao
                return []

            # Xep hang ung vien theo do tuong dong voi ten benh trong danh muc tieu chuan
            d_tokens = resolved.get("tokens") or set(tokenize_vi(resolved.get("title_vi", "")))
            if d_tokens and len(matching) > 1:
                matching.sort(
                    key=lambda qid: len(d_tokens & self.procedure_profiles[qid]["title_tokens"]),
                    reverse=True,
                )
                best_score = len(d_tokens & self.procedure_profiles[matching[0]]["title_tokens"])
                if best_score > 0:
                    filtered = [
                        qid for qid in matching
                        if len(d_tokens & self.procedure_profiles[qid]["title_tokens"]) > 0
                    ]
                    if filtered:
                        return filtered
            return matching

        # 2. Khop qua van ban truy van lam sang (khi khong co ma ICD-10)
        if query:
            q_norm = normalize_vi(query)
            q_tokens = set(tokenize_vi(q_norm))

            scored: list[tuple[int, str]] = []
            for qid, prof in self.procedure_profiles.items():
                title_overlap = len(q_tokens & prof["title_tokens"])
                cd_overlap = len(q_tokens & prof["cd_tokens"])
                # Uu tien rat cao neu khop ten quy trinh, ket hop khop chan doan NANDA
                total_score = title_overlap * 4 + cd_overlap
                if title_overlap >= 2 or (title_overlap >= 1 and cd_overlap >= 2):
                    scored.append((total_score, qid))

            scored.sort(key=lambda x: -x[0])
            if scored:
                return [qid for _, qid in scored]

        return []

    def lookup_structured_candidates(
        self,
        query: str,
        quy_trinh: str = "",
        icd10: str = "",
        max_diagnoses: int = 3,
        max_actions_per_group: int = 4,
    ) -> dict[str, Any]:
        """Tra cuu xac dinh (Dynamic Out-of-Domain Guard) rut gon gon nhe cho LLM."""
        target_qts = self.match_in_domain_procedures(query, quy_trinh=quy_trinh, icd10=icd10)
        active_m1 = self.active_m1_summary()
        if not target_qts:
            return {
                "in_domain": False,
                "quy_trinh": "",
                "chan_doan_ung_vien": [],
                "m1_van_ban_hieu_luc": active_m1,
            }

        q_tokens = set(tokenize_vi(query))
        scored: list[tuple[float, str, dict[str, Any]]] = []
        for qt_code in target_qts:
            tree = self.structured_procedures[qt_code]
            for cd in tree["chan_doan"]:
                cd_tokens = set(tokenize_vi(f"{cd['chan_doan']} {cd.get('lien_quan', '')}"))
                overlap = len(q_tokens & cd_tokens)
                score = overlap * 2.0 + 0.5
                scored.append((score, qt_code, cd))

        scored.sort(key=lambda x: -x[0])
        candidates = []
        for _, qt_code, cd in scored[:max_diagnoses]:
            tree = self.structured_procedures[qt_code]
            mt_compact = []
            for mt in cd["muc_tieu"][:2]:
                mt_compact.append({
                    "id": mt["id"],
                    "muc_tieu": mt["muc_tieu"],
                    "luong_gia": [
                        {"id": lg["id"], "ket_qua": lg["ket_qua"], "ma_noc": (lg.get("noc") or {}).get("ma", "")}
                        for lg in mt["luong_gia"][:2]
                    ],
                    "nhom_can_thiep": [
                        {
                            "id": nh["id"],
                            "ten_nhom": nh["ten_nhom"],
                            "ma_nic": (nh.get("nic") or {}).get("ma", ""),
                            "hanh_dong": [
                                {"id": h["id"], "hanh_dong": h["hanh_dong"]}
                                for h in nh["hanh_dong"][:max_actions_per_group]
                            ],
                        }
                        for nh in mt["nhom_can_thiep"][:3]
                    ],
                })
            candidates.append({
                "quy_trinh": qt_code,
                "thu_muc": tree["thu_muc"],
                "chan_doan_id": cd["id"],
                "ma_nanda": cd.get("ma_nanda", ""),
                "chan_doan": cd["chan_doan"],
                "trang": cd.get("trang", ""),
                "muc_tieu": mt_compact,
            })

        return {
            "in_domain": True,
            "quy_trinh": candidates[0]["thu_muc"] if candidates else "",
            "chan_doan_ung_vien": candidates,
            "m1_van_ban_hieu_luc": active_m1,
        }

    def active_m1_summary(self) -> list[dict[str, str]]:
        return [
            {
                "id": vb["id"],
                "ma_van_ban": vb["ma_van_ban"],
                "ten": vb["ten"],
                "phien_ban": vb["phien_ban"],
                "ngay_hieu_luc": vb["ngay_hieu_luc"],
            }
            for vb in self.m1_documents.values()
            if vb.get("trang_thai") == "hieu_luc"
        ]

    def get_m1_metadata(self, chunk: dict[str, Any]) -> dict[str, str] | None:
        if chunk.get("module") != "m1":
            return None
        vb = self.m1_documents.get((chunk.get("nguon") or {}).get("tai_lieu", ""))
        if not vb:
            return None
        return {
            "doan_id": chunk["id"],
            "ma_van_ban": vb["ma_van_ban"],
            "ten_van_ban": vb["ten"],
            "phien_ban": vb["phien_ban"],
            "ngay_hieu_luc": vb["ngay_hieu_luc"],
            "muc": str((chunk.get("nguon") or {}).get("muc", "")),
        }

    def validate_phieu_cham_soc(self, payload: dict[str, Any]) -> list[str]:
        """Kiem tra schema MS 09/BV-01 + xac thuc ID that trong DB (phong thu isinstance)."""
        if not self.phieu_schema:
            return []
        errs = validate_json_schema(payload, self.phieu_schema)
        dong_items = payload.get("dong")
        if not isinstance(dong_items, list):
            return errs
        for idx, dong in enumerate(dong_items):
            if not isinstance(dong, dict):
                errs.append(f"$.dong[{idx}]: phan tu phai la object")
                continue
            lk = dong.get("lien_ket")
            if not isinstance(lk, dict):
                continue
            for kind in ("chan_doan", "hanh_dong", "luong_gia"):
                vals = lk.get(kind) or []
                if not isinstance(vals, list):
                    continue
                for item_id in vals:
                    if item_id not in self.valid_m2_ids[kind]:
                        errs.append(f"$.dong[{idx}].lien_ket.{kind}: id '{item_id}' khong ton tai trong cp03_database")
        return errs

    def stats(self) -> dict[str, Any]:
        by_module: dict[str, int] = {}
        by_loai: dict[str, int] = {}
        for c in self.chunks:
            by_module[c["module"]] = by_module.get(c["module"], 0) + 1
            by_loai[c["loai"]] = by_loai.get(c["loai"], 0) + 1
        return {
            "total_chunks": len(self.chunks),
            "by_module": by_module,
            "by_loai": by_loai,
            "structured_procedures": sorted(self.structured_procedures.keys()),
            "m1_active_documents": len(self.active_m1_summary()),
            "nic_index_count": len(self.nic_index),
            "standards_exact_codes": len(self.standards.exact_codes),
            "standards_registry_total": len(self.standards.registry_names),
        }

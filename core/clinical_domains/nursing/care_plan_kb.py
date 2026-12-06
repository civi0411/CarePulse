"""
Care Plan Knowledge Base (CP03 NANDA-NIC-NOC Engine).
Đọc và truy xuất cây quy trình chăm sóc điều dưỡng chuẩn hóa từ knowledge/nurse/cp03_database/.
Tuân thủ Bất biến số 3: Mọi can thiệp điều dưỡng đều có trang sách và tài liệu gốc.
"""
import csv
import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("CarePlanKB")

DEFAULT_KB_PATH = Path(os.getenv("KNOWLEDGE_BASE_PATH", "knowledge"))


class CarePlanKnowledgeBase:
    """Truy xuất dữ liệu Kế hoạch chăm sóc Điều dưỡng NANDA-NIC-NOC."""

    def __init__(self, base_path: Optional[Path] = None):
        self.base_path = base_path or DEFAULT_KB_PATH
        cp03_nanda = (
            self.base_path
            / "nurse"
            / "cp03_database"
            / "m2_ke_hoach_cham_soc"
            / "02_cau_truc"
            / "nanda_nic_noc"
        )
        canonical_nanda = self.base_path / "nurse" / "care_plans" / "nanda_nic_noc"
        self.nanda_path = cp03_nanda if cp03_nanda.exists() else canonical_nanda
        self.chunks_path = (
            self.base_path
            / "nurse"
            / "cp03_database"
            / "m2_ke_hoach_cham_soc"
            / "03_embedding"
        )

    def _read_csv(self, file_path: Path) -> List[Dict[str, str]]:
        """Đọc file CSV với mã hóa UTF-8 BOM (utf-8-sig)."""
        if not file_path.exists():
            logger.warning(f"File không tồn tại: {file_path}")
            return []
        with open(file_path, mode="r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            return [dict(row) for row in reader]

    def list_procedures(self) -> List[Dict[str, Any]]:
        """Liệt kê danh mục 21 quy trình chăm sóc điều dưỡng."""
        muc_luc_file = self.nanda_path / "muc_luc.csv"
        rows = self._read_csv(muc_luc_file)
        result = []
        for r in rows:
            result.append({
                "id": r.get("id", "").strip(),
                "stt": r.get("stt", "").strip(),
                "ten": r.get("ten", "").strip(),
                "chuyen_khoa": r.get("chuyen_khoa", "").strip() or "Tổng quát",
                "so_hoa": r.get("so_hoa", "").strip(),
                "thu_muc": r.get("thu_muc", "").strip(),
                "trang_tu": r.get("trang_tu", ""),
                "trang_den": r.get("trang_den", ""),
                "tai_lieu": r.get("tai_lieu", "sach_nanda_nic_noc"),
            })
        return result

    def load_procedure(self, qt_id: str) -> Optional[Dict[str, Any]]:
        """
        Nạp toàn bộ cây phân cấp của một quy trình:
        Quy trình -> Chẩn đoán (NANDA) -> Mục tiêu -> Nhóm can thiệp (NIC) -> Hành động -> Lượng giá (NOC).
        """
        procs = self.list_procedures()
        proc_meta = next((p for p in procs if p["id"] == qt_id), None)
        if not proc_meta or not proc_meta.get("thu_muc"):
            logger.warning(f"Quy trình {qt_id} chưa được số hóa hoặc không tồn tại.")
            return None

        dir_path = self.nanda_path / proc_meta["thu_muc"]
        if not dir_path.exists():
            logger.warning(f"Thư mục quy trình không tồn tại: {dir_path}")
            return None

        # 1. Đọc các bảng thành phần
        chan_doan_rows = self._read_csv(dir_path / "chan_doan.csv")
        muc_tieu_rows = self._read_csv(dir_path / "muc_tieu.csv")
        nhom_can_thiep_rows = self._read_csv(dir_path / "nhom_can_thiep.csv")
        hanh_dong_rows = self._read_csv(dir_path / "hanh_dong.csv")
        luong_gia_rows = self._read_csv(dir_path / "luong_gia.csv")
        chu_thich_rows = self._read_csv(dir_path / "chu_thich.csv")

        # Tạo từ điển tra cứu chú thích (mã NIC/NOC)
        notes_by_so: Dict[str, Dict[str, str]] = {}
        for c in chu_thich_rows:
            notes_by_so[c.get("so", "")] = c

        # 2. Gom nhóm hành động theo nhom_id
        actions_by_nhom: Dict[str, List[Dict[str, Any]]] = {}
        for h in hanh_dong_rows:
            nh_id = h.get("nhom_id", "")
            actions_by_nhom.setdefault(nh_id, []).append({
                "id": h.get("id", ""),
                "stt": h.get("stt", ""),
                "hanh_dong": h.get("hanh_dong", ""),
                "ly_do": h.get("ly_do", "") or h.get("ly_do_o_gop", ""),
                "trang": h.get("trang", ""),
                "tai_lieu": proc_meta["tai_lieu"],
            })

        # 3. Gom nhóm nhóm can thiệp (NIC) theo muc_tieu_id
        interventions_by_mt: Dict[str, List[Dict[str, Any]]] = {}
        for nic in nhom_can_thiep_rows:
            mt_id = nic.get("muc_tieu_id", "")
            nh_id = nic.get("id", "")
            chu_thich_so = nic.get("chu_thich", "")
            note = notes_by_so.get(chu_thich_so, {})

            interventions_by_mt.setdefault(mt_id, []).append({
                "id": nh_id,
                "stt": nic.get("stt", ""),
                "ten_nhom": nic.get("ten_nhom", ""),
                "ma_nic": note.get("ma") or note.get("ma_chuan", ""),
                "ten_nic_en": note.get("ten_en") or note.get("ten_tieng_anh", ""),
                "chu_thich": chu_thich_so,
                "hanh_dong": actions_by_nhom.get(nh_id, []),
            })

        # 4. Gom nhóm lượng giá (NOC) theo muc_tieu_id
        evaluations_by_mt: Dict[str, List[Dict[str, Any]]] = {}
        for lg in luong_gia_rows:
            mt_id = lg.get("muc_tieu_id", "")
            chu_thich_so = lg.get("chu_thich", "")
            note = notes_by_so.get(chu_thich_so, {})

            evaluations_by_mt.setdefault(mt_id, []).append({
                "id": lg.get("id", ""),
                "stt": lg.get("stt", ""),
                "ket_qua": lg.get("ket_qua", ""),
                "ma_noc": note.get("ma") or note.get("ma_chuan", ""),
                "ten_noc_en": note.get("ten_en") or note.get("ten_tieng_anh", ""),
                "trang": lg.get("trang", ""),
            })

        # 5. Gom nhóm mục tiêu theo chan_doan_id
        goals_by_cd: Dict[str, List[Dict[str, Any]]] = {}
        for mt in muc_tieu_rows:
            cd_id = mt.get("chan_doan_id", "")
            mt_id = mt.get("id", "")
            goals_by_cd.setdefault(cd_id, []).append({
                "id": mt_id,
                "stt": mt.get("stt", ""),
                "muc_tieu": mt.get("muc_tieu", ""),
                "trang": mt.get("trang", ""),
                "nhom_can_thiep": interventions_by_mt.get(mt_id, []),
                "luong_gia": evaluations_by_mt.get(mt_id, []),
            })

        # 6. Xây dựng cây hoàn chỉnh theo chẩn đoán (NANDA)
        diagnoses = []
        for cd in chan_doan_rows:
            cd_id = cd.get("id", "")
            diagnoses.append({
                "id": cd_id,
                "stt": cd.get("stt", ""),
                "chan_doan": cd.get("chan_doan", ""),
                "ten_chan_doan": cd.get("ten_chan_doan", ""),
                "lien_quan": cd.get("lien_quan", ""),
                "ma_nanda": cd.get("ma_nanda", ""),
                "ten_nanda_en": cd.get("ten_nanda_en", ""),
                "trang": cd.get("trang", ""),
                "tai_lieu": cd.get("tai_lieu", proc_meta["tai_lieu"]),
                "muc_tieu": goals_by_cd.get(cd_id, []),
            })

        return {
            "quy_trinh": proc_meta,
            "chan_doan_count": len(diagnoses),
            "chan_doan": diagnoses,
        }

    def search_chunks(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        """
        Tìm kiếm từ khóa chính xác trong các file chunks_*.jsonl (tìm kiếm ngữ nghĩa Hybrid dùng `hybrid_search`).
        Lọc bỏ các chunk 'nhap_ocr_chua_kiem' để đảm bảo an toàn lâm sàng.
        """
        import json

        results = []
        q_lower = query.lower()
        data_gold = self.base_path.parent / "data" / "nurse" / "gold"
        chunk_files = [
            self.chunks_path / "chunks_qt01.jsonl",
            self.chunks_path / "chunks_qt03.jsonl",
            self.chunks_path / "chunks_qt04.jsonl",
            self.chunks_path / "chunks_sotay_nic.jsonl",
        ]

        for cf in chunk_files:
            target_file = cf if cf.exists() else (data_gold / cf.name)
            if not target_file.exists():
                continue
            with open(target_file, mode="r", encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue
                    try:
                        chunk = json.loads(line)
                        if chunk.get("trang_thai") == "nhap_ocr_chua_kiem":
                            continue
                        content = (chunk.get("text") or chunk.get("noi_dung") or "").lower()
                        if q_lower in content:
                            results.append(chunk)
                            if len(results) >= limit:
                                return results
                    except Exception as exc:
                        logger.warning("Skipping malformed CP03 line: %s", exc)
                        continue
        return results

    def hybrid_search(
        self,
        query: str,
        *,
        quy_trinh: str = "",
        limit: int = 5,
        include_m1_support: bool = True,
        include_ocr_draft: bool = False,
    ) -> Dict[str, Any]:
        """
        Truy xuất Hybrid 3 tầng CP03 (RapidFuzz Top-50 -> BM25 + FAISS bge-m3 -> RRF k=40 -> 1->3->5->4->2).
        Giữ nguyên `search_chunks()` để đảm bảo tương thích ngược tuyệt đối.
        """
        from core.clinical_domains.nursing.rag import get_nursing_care_service

        return get_nursing_care_service().search(
            query,
            quy_trinh=quy_trinh,
            top_k=limit,
            include_m1_support=include_m1_support,
            include_ocr_draft=include_ocr_draft,
        )


# Singleton instance
care_plan_kb = CarePlanKnowledgeBase()

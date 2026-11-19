"""Kiểm thử danh mục BHYT kèm link HDSD: chuẩn hoá tên tiếng Việt, tách thuốc phối hợp, chấm mức khớp.
RxNorm giả lập bằng bảng tra trong bộ nhớ: không gọi mạng."""
from core.clinical_domains.pharmacy.rag.ingest import bhyt_hdsd as m


class FakeRxNorm:
    def __init__(self, table: dict[str, tuple[str, str]]):
        self.table, self.asked = table, []

    def lookup(self, query: str) -> dict | None:
        self.asked.append(query)
        hit = self.table.get(query)
        return {"rxcui": hit[0], "name": hit[1], "tty": "IN"} if hit else None


def _row(name: str, **kw) -> dict:
    return {"stt": 1, "name": name, "group": "nhóm", "routes": [], "has_condition": False, "page": 12, **kw}


def test_to_query_doi_ten_muoi_va_acid():
    assert m.to_query("Kali clorid") == "potassium chloride"
    assert m.to_query("Bupivacain hydroclorid") == "bupivacain hydrochloride"
    assert m.to_query("Acid folic (vitamin B9)") == "folic acid"
    assert m.to_query("Sắt (III) hydroxyd polymaltose") == "ferric hydroxide polymaltose"
    assert m.to_query("Meropenem*") == "meropenem"


def test_to_query_doi_ten_inn_sang_ten_rxnorm():
    assert m.to_query("Paracetamol") == "acetaminophen"
    assert m.to_query("Nor-epinephrin (Nor- adrenalin)") == "norepinephrine"   # không lẫn với epinephrine
    assert m.alternates("Nor-epinephrin (Nor- adrenalin)") == ["norepinephrine"]
    assert m.to_query("Epinephrin (adrenalin)") == "epinephrin"
    assert m.to_query("Methyl prednisolon") == "methylprednisolone"
    assert m.to_query("Vitamin B1") == "thiamine"


def test_same_drug_chi_chap_nhan_khac_chinh_ta():
    assert m.same_drug("cefalothin", "cephalothin")
    assert m.same_drug("aciclovir", "acyclovir")
    assert m.same_drug("sulfadiazin silver", "silver sulfadiazine")
    assert m.same_drug("povidon iodin", "povidone-iodine")
    assert m.same_drug("atropine sulfate", "atropine")          # khác dạng muối vẫn là một hoạt chất
    assert not m.same_drug("clobetasol butyrate", "clobetasone butyrate")
    assert not m.same_drug("dexibuprofen", "ibuprofen")
    assert not m.same_drug("dextran 60", "dextran 70")
    assert not m.same_drug("magnesium sulfate", "magnesium oxide")


def test_similarity_bo_ten_muoi():
    assert m.similarity("glycyl funtumin hydrochloride", "codeine hydrochloride") < m.MIN_SIMILARITY
    assert m.similarity("potassium chloride", "potassium chloride") == 1.0


def test_alternates_lay_ten_trong_ngoac_bo_viet_tat_va_dang_muoi():
    assert m.alternates("Hydroxyurea (Hydroxycarbamid)") == ["hydroxycarbamid"]
    assert m.alternates("Abacavir (ABC)") == []
    assert m.alternates("Efavirenz (EFV hoặc EFZ)") == []
    assert m.alternates("Ampicilin (muối natri)") == []
    assert m.alternates("Glycyl funtumin (hydroclorid)") == []   # chỉ là dạng muối, tra riêng ra thuốc khác


def test_split_parts_giu_dau_cong_trong_ngoac():
    assert m.split_parts("Amoxicilin + acid clavulanic") == ["Amoxicilin", "acid clavulanic"]
    assert m.split_parts("Sultamicillin (Ampicilin + sulbactam)") == ["Sultamicillin (Ampicilin + sulbactam)"]


def test_map_part_thu_ten_trong_ngoac_khi_ten_chinh_khong_khop():
    rx = FakeRxNorm({"hydroxycarbamid": ("5552", "hydroxyurea")})
    part = m.map_part("Hydroxyurea (Hydroxycarbamid)", rx)
    assert rx.asked == ["hydroxyurea", "hydroxycarbamid"]
    assert part["inn"] == "hydroxyurea"


def test_map_part_ten_khac_nhieu_thi_can_duoc_si_xem_khac_han_thi_bo():
    rx = FakeRxNorm({"ferric hydroxide polymaltose": ("1", "ferric hydroxide")})
    assert m.map_part("Sắt (III) hydroxyd polymaltose", rx)["match"] == "review"
    assert m.map_part("Máu toàn phần", FakeRxNorm({}))["match"] == "none"
    junk = m.map_part("Than hoạt", FakeRxNorm({"activated charcoal": ("9", "polyurethane-35")}))
    assert (junk["match"], junk["inn"]) == ("none", None)


def test_build_row_phoi_hop_lay_muc_kem_nhat_va_link_nhan_da_tai():
    rx = FakeRxNorm({"amoxicilin": ("723", "amoxicillin"), "clavulanic acid": ("48203", "clavulanate")})
    labels = {"amoxicillin-clavulanate": "https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=x"}
    row = m.build_row(_row("Amoxicilin + acid clavulanic", drug_keys=["amoxicillin-clavulanate"]), rx, labels)
    assert row["inn"] == "amoxicillin and clavulanate"
    assert row["match"] == "review"   # "clavulanic acid" so với "clavulanate" dưới ngưỡng tự động
    fda = row["hdsd"]["fda"]
    assert fda["source_id"] == "S-FDA-AMOXICILLIN-CLAVULANATE"
    assert fda["label_url"] == labels["amoxicillin-clavulanate"]
    assert fda["search_url"].endswith("query=amoxicillin+and+clavulanate")
    assert row["hdsd"]["vn"] is None and row["bhyt"]["page"] == 12


def test_build_row_khong_khop_thi_khong_co_link_fda():
    row = m.build_row(_row("Máu toàn phần"), FakeRxNorm({}), {})
    assert row["inn"] is None and row["hdsd"]["fda"] is None

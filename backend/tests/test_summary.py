"""Tóm tắt của từng trường: gắn với nội dung nó tóm tắt, tự rơi khi nội dung đổi, đi vào bản chụp và Postgres."""
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app.Class import FIELD_KEYS, VERIFIABLE_KEYS, DomainError, Profile, Summary, Verification
from app.container import DevProfileRepository, edit_field_use_case, get_public_profile_use_case
from app.main import app
from app.postgres import profile_to_row, row_to_profile
from app.Use_cases import EditField, GetPublicProfile

NOW = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)
LONG = "10 năm xuất khẩu gỗ sang Nhật và Hàn Quốc. Quản lý xưởng 120 công nhân, doanh thu 5 triệu USD mỗi năm."
SHORT = "Xuất khẩu gỗ 10 năm, xưởng 120 người."


def profile() -> Profile:
    p = Profile(id="p1", owner_id="u1")
    p.edit_field("name", "An")
    return p


# ---- hai trường mới ----------------------------------------------------------


def test_hai_truong_moi_co_mat_va_xac_nhan_duoc():
    assert {"education", "credentials"} <= set(FIELD_KEYS)
    assert {"education", "credentials"} <= VERIFIABLE_KEYS


def test_moi_truong_deu_co_nhan_va_trong_so_cho_hoi_dap_va_nhap_tai_lieu():
    from app.qa import FIELD_WEIGHT, LABELS

    assert set(FIELD_KEYS) <= set(LABELS) and set(FIELD_KEYS) <= set(FIELD_WEIGHT)


def test_ho_so_cu_khong_co_truong_moi_doc_ra_la_rong():
    p = row_to_profile(
        {"id": "p", "owner_id": "u", "revision": 1, "fields": {"name": {"value": "An"}}, "publication": None,
         "share_id": None, "sharing_enabled": False}
    )
    assert p.field("education").is_empty and p.field("education").summary is None


# ---- Summary -----------------------------------------------------------------


def test_tom_tat_hop_le():
    s = Summary(SHORT, LONG)
    assert s.covers(LONG) and not s.covers(LONG + " thêm")


def test_tom_tat_co_so_bia_bi_tu_choi():
    with pytest.raises(DomainError, match="con số"):
        Summary("Xuất khẩu 25 năm.", LONG)


def test_con_so_viet_khac_dau_cham_phay_van_khop():
    Summary("Doanh thu 5 triệu USD.", "Doanh thu 5,0 triệu USD hàng năm và 12 nhân viên")


def test_con_so_hang_nghin_khop_khong_phan_biet_dau_phan_cach():
    Summary("120000 công nhân.", "Quản lý 120.000 công nhân")
    Summary("120.000 công nhân.", "Quản lý 120,000 công nhân")


@pytest.mark.parametrize("text", ["", "   ", "x" * 241])
def test_tom_tat_rong_hoac_qua_dai_bi_tu_choi(text):
    with pytest.raises(DomainError):
        Summary(text, LONG)


def test_khong_tom_tat_noi_dung_rong():
    with pytest.raises(DomainError):
        Summary("Có gì đó", "")


# ---- gắn với trường ----------------------------------------------------------


def test_dat_tom_tat_cung_luc_voi_noi_dung():
    p = profile()
    p.edit_field("experience", LONG, SHORT)
    assert p.field("experience").summary.text == SHORT


def test_sua_noi_dung_thi_tom_tat_tu_roi():
    p = profile()
    p.edit_field("experience", LONG, SHORT)
    p.edit_field("experience", LONG + " Có thêm dự án mới.")
    assert p.field("experience").summary is None


def test_luu_lai_cung_noi_dung_thi_giu_tom_tat():
    p = profile()
    p.edit_field("experience", LONG, SHORT)
    p.edit_field("experience", LONG)
    assert p.field("experience").summary is not None


def test_chuoi_rong_xoa_tom_tat():
    p = profile()
    p.edit_field("experience", LONG, SHORT)
    p.edit_field("experience", LONG, "")
    assert p.field("experience").summary is None


def test_truong_ngan_khong_co_tom_tat():
    with pytest.raises(DomainError, match="không có tóm tắt"):
        profile().edit_field("role", "Nhà sáng lập", "Sáng lập")


def test_tom_tat_khong_lam_thay_doi_muc_tin_cay():
    p = profile()
    p.edit_field("experience", LONG, SHORT)
    assert p.field("experience").tier.value == "self_declared"
    p.verify_field("experience", Verification("experience", LONG, "o", "CLB", NOW))
    assert p.field("experience").tier.value == "verified" and p.field("experience").summary


# ---- bản chụp và lưu trữ -----------------------------------------------------


def test_ban_chup_mang_tom_tat_va_giu_nguyen_sau_khi_sua_ban_nhap():
    p = profile()
    p.edit_field("experience", LONG, SHORT)
    p.publish("s", ["experience"], NOW)
    p.edit_field("experience", "Nội dung hoàn toàn khác.")
    pub = {f.key: f for f in p.publication.fields}
    assert pub["experience"].summary == SHORT and pub["experience"].value == LONG


def test_postgres_khu_hoi_tom_tat_ca_ban_nhap_va_ban_chup():
    p = profile()
    p.edit_field("experience", LONG, SHORT)
    p.publish("s", ["experience"], NOW)
    back = row_to_profile(profile_to_row(p))
    assert back.field("experience").summary.text == SHORT
    assert {f.key: f.summary for f in back.publication.fields}["experience"] == SHORT


def test_postgres_tom_tat_hong_khong_lam_hong_ho_so():
    row = profile_to_row(profile())
    row["fields"]["experience"] = {"value": LONG, "summary": {"text": "Có 99 giải", "for_value": LONG}}
    assert row_to_profile(row).field("experience").summary is None


# ---- API ---------------------------------------------------------------------


@pytest.fixture
def client():
    repo = DevProfileRepository()
    repo.save(profile())
    app.dependency_overrides[edit_field_use_case] = lambda: EditField(repo)
    app.dependency_overrides[get_public_profile_use_case] = lambda: GetPublicProfile(repo)
    yield repo, TestClient(app)
    app.dependency_overrides.clear()


H = {"X-User-Id": "u1"}


def test_patch_nhan_tom_tat_va_tra_ve(client):
    repo, c = client
    r = c.patch("/profiles/p1/fields/experience", json={"value": LONG, "summary": SHORT}, headers=H)
    assert r.status_code == 200 and r.json()["summary"] == SHORT
    assert repo.get("p1").field("experience").summary.text == SHORT


def test_patch_khong_gui_tom_tat_thi_noi_dung_doi_lam_roi_tom_tat(client):
    _, c = client
    c.patch("/profiles/p1/fields/experience", json={"value": LONG, "summary": SHORT}, headers=H)
    r = c.patch("/profiles/p1/fields/experience", json={"value": LONG + " mới"}, headers=H)
    assert r.json()["summary"] is None


def test_patch_tom_tat_bia_so_la_422(client):
    _, c = client
    r = c.patch("/profiles/p1/fields/experience", json={"value": LONG, "summary": "Có 99 năm."}, headers=H)
    assert r.status_code == 422


def test_trang_cong_khai_tra_tom_tat(client):
    repo, c = client
    p = repo.get("p1")
    p.edit_field("experience", LONG, SHORT)
    p.publish("s", ["experience"], NOW)
    repo.save(p)
    fields = {f["key"]: f for f in c.get("/public/s").json()["fields"]}
    assert fields["experience"]["summary"] == SHORT and fields["name"]["summary"] is None

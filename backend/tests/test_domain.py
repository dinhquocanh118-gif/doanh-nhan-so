from datetime import datetime, timezone

import pytest

from app.Class import (
    DomainError,
    Profile,
    ProfileField,
    TrustTier,
    Verification,
    canon,
)

NOW = datetime(2026, 11, 30, 9, 0, tzinfo=timezone.utc)


def make_verification(**override):
    data = dict(
        field_key="role",
        value="Nhà sáng lập",
        verifier_id="org1",
        verifier_name="Hiệp hội Phương Nam",
        at=NOW,
    )
    data.update(override)
    return Verification(**data)


def make_profile():
    p = Profile(id="p1", owner_id="u1")
    p.edit_field("name", "Trần Minh Anh")
    p.edit_field("role", "Nhà sáng lập")
    p.edit_field("contact", "0900000000")
    return p


# ---- canon (bước 2) ----------------------------------------------------


def test_canon_gop_khoang_trang_va_dong_trong():
    assert canon("  Nhà   sáng lập  ") == "Nhà sáng lập"
    assert canon("a\r\n\r\nb") == "a\nb"
    assert canon(None) == ""


def test_canon_dua_dau_tieng_viet_ve_cung_dang():
    composed = "ế"  # ế, một ký tự
    decomposed = "ế"  # e + dấu mũ + dấu sắc
    assert composed != decomposed
    assert canon(composed) == canon(decomposed)


def test_canon_phan_biet_hoa_thuong():
    assert canon("Giám đốc") != canon("giám đốc")


# ---- TrustTier (bước 1) ------------------------------------------------


def test_trust_tier_chan_gia_tri_la():
    assert TrustTier("documented") is TrustTier.DOCUMENTED
    with pytest.raises(ValueError):
        TrustTier("abc")


# ---- Verification (bước 3, 3b) ----------------------------------------


def test_verification_chuan_hoa_noi_dung_va_covers():
    v = make_verification(value="Nhà   sáng lập")
    assert v.value == "Nhà sáng lập"
    assert v.covers("  Nhà sáng lập ")
    assert not v.covers("Giám đốc")


def test_verification_bat_bien():
    v = make_verification()
    with pytest.raises(Exception):
        v.value = "khác"


@pytest.mark.parametrize(
    "override",
    [
        {"field_key": ""},
        {"value": "   "},
        {"verifier_id": ""},
        {"verifier_name": ""},
        {"at": datetime(2026, 1, 1)},  # không có múi giờ
    ],
)
def test_verification_chan_du_lieu_sai(override):
    with pytest.raises(DomainError):
        make_verification(**override)


# ---- ProfileField (bước 4, 4b) ----------------------------------------


def test_profile_field_tier_suy_ra_tu_du_lieu():
    assert ProfileField(key="role", value="x").tier == TrustTier.SELF_DECLARED
    assert ProfileField(key="role", value="x", source_ids=("cv1",)).tier == TrustTier.DOCUMENTED
    f = ProfileField(key="role", value="Nhà sáng lập", verification=make_verification())
    assert f.tier == TrustTier.VERIFIED


def test_profile_field_xac_nhan_cu_bi_loai_khi_noi_dung_khac():
    f = ProfileField(key="role", value="Giám đốc", verification=make_verification())
    assert f.verification is None
    assert f.tier == TrustTier.SELF_DECLARED


def test_profile_field_sua_noi_dung_mat_huy_hieu_va_ban_cu_khong_doi():
    goc = ProfileField(key="role", value="Nhà sáng lập").with_verification(make_verification())
    moi = goc.with_value("Giám đốc")
    assert goc.tier == TrustTier.VERIFIED
    assert moi.tier == TrustTier.SELF_DECLARED


def test_profile_field_sua_khoang_trang_khong_mat_huy_hieu():
    goc = ProfileField(key="role", value="Nhà sáng lập").with_verification(make_verification())
    assert goc.with_value("Nhà  sáng lập ").tier == TrustTier.VERIFIED


def test_profile_field_source_ids_luon_la_tuple():
    f = ProfileField(key="role", value="x", source_ids=["a", "b"])
    assert f.source_ids == ("a", "b")


def test_with_verification_bao_loi_khi_sai_truong_hoac_noi_dung():
    f = ProfileField(key="role", value="Giám đốc")
    with pytest.raises(DomainError):
        f.with_verification(make_verification())  # nội dung cũ
    with pytest.raises(DomainError):
        ProfileField(key="company", value="Nhà sáng lập").with_verification(make_verification())


def test_profile_field_is_empty():
    assert ProfileField(key="bio").is_empty
    assert ProfileField(key="bio", value="   ").is_empty
    assert not ProfileField(key="bio", value="x").is_empty


# ---- Profile: phần lõi (bước 5) ---------------------------------------


def test_profile_can_id_va_chu_so_huu():
    with pytest.raises(DomainError):
        Profile(id="", owner_id="u1")
    with pytest.raises(DomainError):
        Profile(id="p1", owner_id="")


def test_profile_luon_du_9_truong_va_chan_khoa_la():
    p = Profile(id="p1", owner_id="u1")
    assert p.field("bio").is_empty
    with pytest.raises(DomainError):
        p.field("abc")


def test_profile_moi_lan_sua_tang_revision():
    p = Profile(id="p1", owner_id="u1")
    p.edit_field("name", "A")
    p.set_sources("name", ("cv1",))
    assert p.revision == 2


def test_profile_chi_xac_nhan_duoc_truong_cho_phep():
    p = make_profile()
    p.edit_field("bio", "Giới thiệu")
    with pytest.raises(DomainError):
        p.verify_field("bio", make_verification(field_key="bio", value="Giới thiệu"))


def test_profile_xac_nhan_roi_sua_thi_mat_huy_hieu():
    p = make_profile()
    p.verify_field("role", make_verification())
    assert p.field("role").tier == TrustTier.VERIFIED
    p.edit_field("role", "Giám đốc")
    assert p.field("role").tier == TrustTier.SELF_DECLARED


# ---- Profile: công bố và thu hồi (bước 5b) ----------------------------


def test_cong_bo_can_ho_ten_ma_chia_se_va_mui_gio():
    p = Profile(id="p1", owner_id="u1")
    with pytest.raises(DomainError):
        p.publish("s1", [], NOW)  # chưa có họ tên
    p.edit_field("name", "A")
    with pytest.raises(DomainError):
        p.publish("", [], NOW)
    with pytest.raises(DomainError):
        p.publish("s1", [], datetime(2026, 1, 1))


def test_cong_bo_chi_gom_truong_duoc_chon_va_luon_co_ho_ten():
    p = make_profile()
    p.publish("s1", ["role"], NOW)
    assert [f.key for f in p.publication.fields] == ["name", "role"]
    assert p.is_sharing


def test_cong_bo_bo_qua_truong_rong_va_chan_khoa_la():
    p = make_profile()
    p.publish("s1", ["bio"], NOW)  # bio rỗng
    assert [f.key for f in p.publication.fields] == ["name"]
    with pytest.raises(DomainError):
        p.publish("s1", ["abc"], NOW)


def test_cong_bo_ghi_bac_tin_cay_va_nguoi_xac_nhan():
    p = make_profile()
    p.verify_field("role", make_verification())
    p.publish("s1", ["role"], NOW)
    role = next(f for f in p.publication.fields if f.key == "role")
    assert role.tier == TrustTier.VERIFIED
    assert role.verified_by == "Hiệp hội Phương Nam"
    assert role.verified_at == NOW


def test_ban_cong_bo_la_anh_chup_sua_nhap_khong_doi_ban_cong_bo():
    p = make_profile()
    p.publish("s1", ["role"], NOW)
    p.edit_field("role", "Giám đốc")
    role = next(f for f in p.publication.fields if f.key == "role")
    assert role.value == "Nhà sáng lập"


def test_cong_bo_bat_chia_se_con_ho_so_chua_cong_bo_thi_khong_chia_se():
    p = make_profile()
    assert not p.is_sharing
    p.publish("s1", [], NOW)
    assert p.is_sharing


def test_tat_chia_se_giu_ma_va_ban_chup():
    p = make_profile()
    p.publish("s1", ["role"], NOW)
    snapshot = p.publication
    p.stop_sharing()
    assert not p.is_sharing
    assert p.share_id == "s1"
    assert p.publication == snapshot


def test_tat_chia_se_goi_lai_hoac_chua_cong_bo_khong_loi_va_khong_tang_revision():
    p = make_profile()
    rev = p.revision
    p.stop_sharing()  # chưa từng chia sẻ
    assert p.revision == rev
    p.publish("s1", [], NOW)
    p.stop_sharing()
    rev = p.revision
    p.stop_sharing()  # lần hai
    assert p.revision == rev


def test_bat_lai_cung_ma_cung_noi_dung():
    p = make_profile()
    p.publish("s1", ["role"], NOW)
    snapshot = p.publication
    p.stop_sharing()
    p.resume_sharing()
    assert p.is_sharing and p.share_id == "s1"
    assert p.publication == snapshot


def test_bat_lai_khi_chua_co_ban_chup_bi_chan():
    with pytest.raises(DomainError):
        make_profile().resume_sharing()


def test_sua_nhap_luc_tat_chia_se_khong_doi_ban_chup_khi_bat_lai():
    p = make_profile()
    p.publish("s1", ["role"], NOW)
    p.stop_sharing()
    p.edit_field("role", "Giám đốc")
    p.resume_sharing()
    role = next(f for f in p.publication.fields if f.key == "role")
    assert role.value == "Nhà sáng lập"


def test_cong_bo_luc_dang_tat_thi_tu_bat_lai_va_cap_nhat_ban_chup():
    p = make_profile()
    p.publish("s1", [], NOW)
    p.stop_sharing()
    p.edit_field("role", "Giám đốc")
    p.publish("s1", ["role"], NOW)
    assert p.is_sharing
    role = next(f for f in p.publication.fields if f.key == "role")
    assert role.value == "Giám đốc"


# ---- mã chia sẻ cố định -----------------------------------------------


def test_ho_so_chua_chia_se_thi_chua_co_ma():
    assert make_profile().share_id is None


def test_cong_bo_lan_dau_ghi_nho_ma_chia_se():
    p = make_profile()
    p.publish("s1", [], NOW)
    assert p.share_id == "s1"


def test_cong_bo_lai_cung_ma_thi_duoc_va_noi_dung_cap_nhat():
    p = make_profile()
    p.publish("s1", [], NOW)
    p.publish("s1", ["role"], NOW)
    assert p.share_id == "s1"
    assert [f.key for f in p.publication.fields] == ["name", "role"]


def test_cong_bo_lai_voi_ma_khac_bi_chan_va_ma_cu_giu_nguyen():
    p = make_profile()
    p.publish("s1", [], NOW)
    with pytest.raises(DomainError):
        p.publish("s2", [], NOW)
    assert p.share_id == "s1"


def test_tat_chia_se_roi_cong_bo_ma_khac_van_bi_chan():
    p = make_profile()
    p.publish("s1", [], NOW)
    p.stop_sharing()
    with pytest.raises(DomainError):
        p.publish("s2", [], NOW)
    assert p.share_id == "s1"

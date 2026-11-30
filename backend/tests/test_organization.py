from datetime import datetime, timezone

import pytest

try:
    from app.Class import Organization
except ImportError:
    pytest.skip("chưa cài Organization (bước 8)", allow_module_level=True)

from app.Class import DomainError, Profile, TrustTier

NOW = datetime(2026, 11, 30, 9, 0, tzinfo=timezone.utc)


def make_org():
    return Organization(
        id="org1",
        name="Hiệp hội Phương Nam",
        admin_ids=["admin1"],
        member_ids=["p1"],
    )


def make_profile(profile_id="p1"):
    p = Profile(id=profile_id, owner_id="u1")
    p.edit_field("name", "Trần Minh Anh")
    p.edit_field("role", "Nhà sáng lập")
    return p


def test_to_chuc_can_id_va_ten():
    with pytest.raises(DomainError):
        Organization(id="", name="A")
    with pytest.raises(DomainError):
        Organization(id="o", name="  ")


def test_them_thanh_vien():
    org = Organization(id="o", name="A")
    assert not org.has_member("p9")
    org.add_member("p9")
    assert org.has_member("p9")


def test_quan_tri_xac_nhan_truong_cua_thanh_vien():
    org, p = make_org(), make_profile()
    org.verify("admin1", p, "role", "Nhà sáng lập", NOW)
    assert p.field("role").tier == TrustTier.VERIFIED
    assert p.field("role").verification.verifier_name == "Hiệp hội Phương Nam"
    assert p.field("role").verification.at == NOW


def test_nguoi_khong_phai_quan_tri_bi_chan():
    org, p = make_org(), make_profile()
    with pytest.raises(DomainError):
        org.verify("u1", p, "role", "Nhà sáng lập", NOW)
    assert p.field("role").tier == TrustTier.SELF_DECLARED


def test_ho_so_khong_thuoc_to_chuc_bi_chan():
    org, p = make_org(), make_profile("p-la")
    with pytest.raises(DomainError):
        org.verify("admin1", p, "role", "Nhà sáng lập", NOW)


def test_xac_nhan_noi_dung_cu_khi_chu_ho_so_vua_sua_bi_chan():
    org, p = make_org(), make_profile()
    p.edit_field("role", "Giám đốc")  # quản trị vẫn đang nhìn "Nhà sáng lập"
    with pytest.raises(DomainError):
        org.verify("admin1", p, "role", "Nhà sáng lập", NOW)
    assert p.field("role").tier == TrustTier.SELF_DECLARED


def test_truong_khong_duoc_xac_nhan_bi_chan():
    org, p = make_org(), make_profile()
    p.edit_field("bio", "Giới thiệu")
    with pytest.raises(DomainError):
        org.verify("admin1", p, "bio", "Giới thiệu", NOW)

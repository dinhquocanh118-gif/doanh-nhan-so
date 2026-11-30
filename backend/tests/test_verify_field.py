from datetime import datetime, timezone

import pytest

try:
    from app.Use_cases import VerifyField
except ImportError:
    pytest.skip("chưa cài VerifyField (bước 8b)", allow_module_level=True)

from app.Class import DomainError, Organization, Profile, TrustTier
from app.Use_cases import NotFoundError

NOW = datetime(2026, 11, 30, 9, 0, tzinfo=timezone.utc)


class FakeRepo:
    def __init__(self, *items):
        self.items = {i.id: i for i in items}

    def get(self, item_id):
        return self.items.get(item_id)

    def save(self, item):
        self.items[item.id] = item

    def update(self, item, expected_revision):
        self.items[item.id] = item


def setup():
    profile = Profile(id="p1", owner_id="u1")
    profile.edit_field("name", "Trần Minh Anh")
    profile.edit_field("role", "Nhà sáng lập")
    org = Organization(id="org1", name="Hiệp hội Phương Nam", admin_ids=["admin1"], member_ids=["p1"])
    profiles, orgs = FakeRepo(profile), FakeRepo(org)
    return profiles, VerifyField(profiles, orgs, clock=lambda: NOW)


def test_quan_tri_xac_nhan_thanh_cong_va_duoc_luu():
    profiles, use_case = setup()
    use_case.execute("org1", "admin1", "p1", "role", "Nhà sáng lập")
    assert profiles.get("p1").field("role").tier == TrustTier.VERIFIED


def test_khong_tim_thay_to_chuc_hoac_ho_so():
    _, use_case = setup()
    with pytest.raises(NotFoundError):
        use_case.execute("khong-co", "admin1", "p1", "role", "Nhà sáng lập")
    with pytest.raises(NotFoundError):
        use_case.execute("org1", "admin1", "khong-co", "role", "Nhà sáng lập")


def test_khong_phai_quan_tri_bi_chan_va_khong_doi_ho_so():
    profiles, use_case = setup()
    with pytest.raises(DomainError):
        use_case.execute("org1", "u1", "p1", "role", "Nhà sáng lập")
    assert profiles.get("p1").field("role").tier == TrustTier.SELF_DECLARED


def test_noi_dung_da_doi_thi_khong_xac_nhan_ban_cu():
    profiles, use_case = setup()
    profiles.get("p1").edit_field("role", "Giám đốc")
    with pytest.raises(DomainError):
        use_case.execute("org1", "admin1", "p1", "role", "Nhà sáng lập")
    assert profiles.get("p1").field("role").tier == TrustTier.SELF_DECLARED


def test_xac_nhan_sau_cong_bo_chi_hien_khi_cong_bo_lai():
    profiles, use_case = setup()
    profiles.get("p1").publish("s1", ["role"], NOW)
    use_case.execute("org1", "admin1", "p1", "role", "Nhà sáng lập")

    role = next(f for f in profiles.get("p1").publication.fields if f.key == "role")
    assert role.tier == TrustTier.SELF_DECLARED  # ảnh chụp cũ chưa đổi

    profiles.get("p1").publish("s1", ["role"], NOW)  # cùng mã: link không đổi
    role = next(f for f in profiles.get("p1").publication.fields if f.key == "role")
    assert role.tier == TrustTier.VERIFIED

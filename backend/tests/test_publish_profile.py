from datetime import datetime, timezone
from itertools import count

import pytest

pytest.importorskip("app.Use_cases")  # bỏ qua cho đến khi bước 7 được cài đặt

from app.Class import DomainError, Profile  # noqa: E402
from app.Use_cases import NotFoundError, PublishProfile  # noqa: E402

NOW = datetime(2026, 11, 30, 9, 0, tzinfo=timezone.utc)


class FakeRepo:
    def __init__(self):
        self.items = {}

    def get(self, profile_id):
        return self.items.get(profile_id)

    def save(self, profile):
        self.items[profile.id] = profile

    def update(self, profile, expected_revision):
        self.items[profile.id] = profile


def setup(with_name=True):
    repo = FakeRepo()
    p = Profile(id="p1", owner_id="u1")
    if with_name:
        p.edit_field("name", "Trần Minh Anh")
        p.edit_field("role", "Nhà sáng lập")
    repo.save(p)
    ids = (f"share-{n}" for n in count(1))
    use_case = PublishProfile(repo, new_share_id=lambda: next(ids), clock=lambda: NOW)
    return repo, use_case


def test_cong_bo_thanh_cong_tra_ve_ma_chia_se_va_luu_lai():
    repo, use_case = setup()
    share_id = use_case.execute("p1", "u1", ["role"])
    assert share_id == "share-1"
    saved = repo.get("p1")
    assert saved.publication.share_id == "share-1"
    assert saved.publication.published_at == NOW


def test_cong_bo_lai_giu_nguyen_ma_chia_se():
    _, use_case = setup()
    first = use_case.execute("p1", "u1", [])
    assert use_case.execute("p1", "u1", ["role"]) == first


def test_khong_tim_thay_ho_so():
    _, use_case = setup()
    with pytest.raises(NotFoundError):
        use_case.execute("khong-co", "u1", [])


def test_nguoi_khac_khong_cong_bo_duoc_va_khong_lo_ho_so_ton_tai():
    repo, use_case = setup()
    with pytest.raises(NotFoundError):
        use_case.execute("p1", "ke-la-mat", [])
    assert not repo.get("p1").is_sharing


def test_loi_nghiep_vu_di_xuyen_qua_use_case_va_khong_luu():
    repo, use_case = setup(with_name=False)
    with pytest.raises(DomainError):
        use_case.execute("p1", "u1", [])
    assert not repo.get("p1").is_sharing

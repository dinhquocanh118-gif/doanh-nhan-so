import pytest

pytest.importorskip("app.memory_repository")  # bỏ qua cho đến khi bước 6b được cài đặt

from app.Class import Profile  # noqa: E402
from app.memory_repository import InMemoryProfileRepository  # noqa: E402
from app.repository import RevisionConflict  # noqa: E402


def new_profile():
    p = Profile(id="p1", owner_id="u1")
    p.edit_field("name", "Trần Minh Anh")
    return p


def test_get_khong_co_tra_ve_none():
    assert InMemoryProfileRepository().get("zzz") is None


def test_luu_hoso_moi_roi_lay_lai():
    repo = InMemoryProfileRepository()
    p = new_profile()
    repo.save(p, expected_revision=0)
    got = repo.get("p1")
    assert got.field("name").value == "Trần Minh Anh"
    assert got.revision == p.revision


def test_get_tra_ban_sao_sua_ban_sao_khong_dong_den_kho_neu_chua_save():
    repo = InMemoryProfileRepository()
    repo.save(new_profile(), expected_revision=0)
    a = repo.get("p1")
    a.edit_field("name", "Tên khác")
    assert repo.get("p1").field("name").value == "Trần Minh Anh"


def test_hai_thiet_bi_cung_sua_nguoi_den_sau_bi_tu_choi():
    repo = InMemoryProfileRepository()
    repo.save(new_profile(), expected_revision=0)

    may_a = repo.get("p1")
    may_b = repo.get("p1")
    goc = may_a.revision

    may_a.edit_field("role", "Nhà sáng lập")
    repo.save(may_a, expected_revision=goc)

    may_b.edit_field("role", "Giám đốc")
    with pytest.raises(RevisionConflict):
        repo.save(may_b, expected_revision=goc)

    assert repo.get("p1").field("role").value == "Nhà sáng lập"


def test_luu_hoso_moi_voi_revision_sai_bi_tu_choi():
    with pytest.raises(RevisionConflict):
        InMemoryProfileRepository().save(new_profile(), expected_revision=5)

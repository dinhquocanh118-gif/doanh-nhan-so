import os
import uuid
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app import container
from app.Class import DomainError, Profile
from app.container import DevProfileRepository
from app.main import app
from app.postgres import Database, PostgresProfileRepository
from app.Repository import RevisionConflict
from app.Use_cases import (
    EditField,
    FieldConflict,
    GetOrCreateMyProfile,
    PublishProfile,
    SetSharing,
)

NOW = datetime(2026, 11, 30, 9, 0, tzinfo=timezone.utc)


def seeded_repo():
    repo = DevProfileRepository()
    p = Profile(id="p1", owner_id="u1")
    p.edit_field("name", "Trần Minh Anh")
    p.edit_field("role", "Nhà sáng lập")
    repo.save(p)
    return repo


class RacingRepo(DevProfileRepository):
    """Chạy `rival` ngay trước lần `update` đầu tiên, giống thiết bị khác ghi xen vào."""

    def __init__(self, rival, times=1):
        super().__init__()
        self._rival = rival
        self._times = times

    def update(self, profile, expected_revision):
        if self._times > 0:
            self._times -= 1
            self._rival(self)
        super().update(profile, expected_revision)


def racing(rival, times=1):
    base = seeded_repo()
    repo = RacingRepo(rival, times)
    repo._items = base._items
    return repo


# ---- kho ----------------------------------------------------------------


def test_update_dung_phien_ban_thi_ghi_sai_thi_xung_dot():
    repo = seeded_repo()
    p = repo.get("p1")
    before = p.revision
    p.edit_field("company", "Mộc Studio")
    repo.update(p, before)
    stale = repo.get("p1")
    stale.edit_field("bio", "x")
    with pytest.raises(RevisionConflict):
        repo.update(stale, before)  # vẫn dựa trên phiên bản cũ
    assert repo.get("p1").field("company").value == "Mộc Studio"


def test_update_ho_so_chua_co_la_xung_dot_va_add_trung_la_xung_dot():
    repo = seeded_repo()
    with pytest.raises(RevisionConflict):
        repo.update(Profile(id="khong-co", owner_id="u9"), 0)
    with pytest.raises(RevisionConflict):
        repo.add(Profile(id="p1", owner_id="u9"))  # trùng id
    with pytest.raises(RevisionConflict):
        repo.add(Profile(id="p2", owner_id="u1"))  # trùng chủ: mỗi người một hồ sơ


# ---- use case: hai thiết bị sửa hai mục khác nhau đều được giữ -------------


def test_hai_thiet_bi_sua_hai_muc_khac_nhau_ca_hai_deu_con():
    def rival(repo):  # thiết bị A ghi xen vào lúc B đang lưu
        a = repo.get("p1")
        before = a.revision
        a.edit_field("company", "Mộc Studio")
        DevProfileRepository.update(repo, a, before)

    repo = racing(rival)
    EditField(repo).execute("p1", "u1", "contact", "0900000000")
    final = repo.get("p1")
    assert final.field("company").value == "Mộc Studio"  # của A không bị mất
    assert final.field("contact").value == "0900000000"  # của B được áp dụng lại


def test_xung_dot_lien_tuc_qua_so_lan_thu_thi_bao_loi_va_khong_ghi():
    def rival(repo):
        a = repo.get("p1")
        before = a.revision
        a.edit_field("bio", f"lần {before}")
        DevProfileRepository.update(repo, a, before)

    repo = racing(rival, times=99)
    with pytest.raises(RevisionConflict):
        EditField(repo).execute("p1", "u1", "contact", "0900000000")
    assert repo.get("p1").field("contact").is_empty


# ---- use case: cùng một mục thì bị chặn nhờ base_value --------------------


def test_sua_cung_muc_dua_tren_noi_dung_cu_bi_chan_va_giu_ban_cua_nguoi_ghi_truoc():
    repo = seeded_repo()
    EditField(repo).execute("p1", "u1", "role", "Giám đốc", base_value="Nhà sáng lập")  # thiết bị A
    with pytest.raises(FieldConflict):  # thiết bị B vẫn nhìn "Nhà sáng lập"
        EditField(repo).execute("p1", "u1", "role", "Tổng giám đốc", base_value="Nhà sáng lập")
    assert repo.get("p1").field("role").value == "Giám đốc"


def test_base_value_chi_khac_khoang_trang_thi_khong_coi_la_xung_dot():
    repo = seeded_repo()
    EditField(repo).execute("p1", "u1", "role", "Giám đốc", base_value="  Nhà   sáng lập ")


def test_khong_gui_base_value_thi_khong_kiem_tra():
    repo = seeded_repo()
    EditField(repo).execute("p1", "u1", "role", "Giám đốc")


def test_khoa_la_van_la_loi_nghiep_vu():
    with pytest.raises(DomainError):
        EditField(seeded_repo()).execute("p1", "u1", "abc", "x", base_value="")


# ---- các use case khác cũng đi qua cơ chế thử lại ------------------------


def test_cong_bo_va_bat_tat_chia_se_chiu_duoc_ghi_xen_vao():
    def rival(repo):
        a = repo.get("p1")
        before = a.revision
        a.edit_field("company", "Mộc Studio")
        DevProfileRepository.update(repo, a, before)

    repo = racing(rival)
    share = PublishProfile(repo, new_share_id=lambda: "s1", clock=lambda: NOW).execute("p1", "u1", ["company"])
    assert share == "s1"
    pub = repo.get("p1").publication
    assert {f.key: f.value for f in pub.fields}["company"] == "Mộc Studio"  # ảnh chụp thấy cả thay đổi xen vào

    repo2 = racing(rival)
    PublishProfile(repo2, new_share_id=lambda: "s2", clock=lambda: NOW)
    assert SetSharing(repo2).execute("p1", "u1", False).is_sharing is False


def test_hai_yeu_cau_tao_ho_so_cung_luc_chi_con_mot_ho_so():
    class RaceCreate(DevProfileRepository):
        def get_by_owner(self, owner_id):
            return None if not self._raced else super().get_by_owner(owner_id)

        _raced = False

        def add(self, profile):
            if not self._raced:
                self._raced = True
                other = Profile(id="khac", owner_id=profile.owner_id)
                self._items[other.id] = other  # bên kia tạo xong trước
            super().add(profile)

    repo = RaceCreate()
    got = GetOrCreateMyProfile(repo).execute("u1")
    assert got.id == "khac" and len(repo._items) == 1


# ---- qua HTTP ----------------------------------------------------------


@pytest.fixture
def client():
    repo = seeded_repo()
    app.dependency_overrides[container.edit_field_use_case] = lambda: EditField(repo)
    yield repo, TestClient(app)
    app.dependency_overrides.clear()


def test_http_409_khi_sua_cung_muc_dua_tren_ban_cu_va_200_khi_dung(client):
    repo, c = client
    h = {"X-User-Id": "u1"}
    ok = c.patch("/profiles/p1/fields/role", json={"value": "Giám đốc", "base_value": "Nhà sáng lập"}, headers=h)
    assert ok.status_code == 200
    stale = c.patch("/profiles/p1/fields/role", json={"value": "CEO", "base_value": "Nhà sáng lập"}, headers=h)
    assert stale.status_code == 409 and stale.json() == {"detail": "Mục này vừa được sửa ở nơi khác."}
    assert repo.get("p1").field("role").value == "Giám đốc"


# ---- tích hợp Postgres thật -----------------------------------------------

needs_db = pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="chưa đặt DATABASE_URL (test tích hợp)")


@needs_db
def test_postgres_update_co_dieu_kien_phien_ban_va_add_trung_chu():
    database = Database(os.environ["TEST_DATABASE_URL"])
    database.open()
    tag = "test-" + uuid.uuid4().hex[:10]
    try:
        repo = PostgresProfileRepository(database)
        p = Profile(id=f"{tag}-p", owner_id=f"{tag}-u")
        repo.add(p)
        with pytest.raises(RevisionConflict):
            repo.add(Profile(id=f"{tag}-q", owner_id=f"{tag}-u"))  # cùng chủ

        a, b = repo.get(p.id), repo.get(p.id)
        before = a.revision
        a.edit_field("company", "Mộc Studio")
        repo.update(a, before)
        b.edit_field("bio", "xin chào")
        with pytest.raises(RevisionConflict):
            repo.update(b, before)  # b dựa trên bản cũ
        saved = repo.get(p.id)
        assert saved.field("company").value == "Mộc Studio" and saved.field("bio").is_empty
        with pytest.raises(RevisionConflict):
            repo.update(Profile(id=f"{tag}-khong-co", owner_id="x"), 0)
    finally:
        database.run("delete from public.profiles where id like %s", (tag + "%",))
        database.close()

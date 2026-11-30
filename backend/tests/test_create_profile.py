import pytest

pytest.importorskip("httpx")

try:
    from app.Use_cases import CreateProfile
    from app.container import create_profile_use_case
except ImportError:
    pytest.skip("chưa cài CreateProfile (bước 9e)", allow_module_level=True)

from fastapi.testclient import TestClient

from app.Class import DomainError
from app.container import DevProfileRepository
from app.main import app

if not any(getattr(r, "path", "") == "/profiles" for r in app.routes):
    pytest.skip("chưa cài endpoint tạo hồ sơ (bước 9e)", allow_module_level=True)

AUTH = {"X-User-Id": "u1"}


# ---- use case ---------------------------------------------------------


def test_tao_ho_so_luu_dung_chu_so_huu_va_tra_ve_id():
    repo = DevProfileRepository()
    use_case = CreateProfile(repo, new_id=lambda: "id-1")
    assert use_case.execute("u1", "Trần Minh Anh") == "id-1"
    saved = repo.get("id-1")
    assert saved.owner_id == "u1"
    assert saved.field("name").value == "Trần Minh Anh"


def test_tao_ho_so_khong_can_ten():
    repo = DevProfileRepository()
    CreateProfile(repo, new_id=lambda: "id-1").execute("u1")
    assert repo.get("id-1").field("name").is_empty


def test_moi_lan_tao_la_mot_id_khac():
    repo = DevProfileRepository()
    use_case = CreateProfile(repo)
    assert use_case.execute("u1") != use_case.execute("u2")  # mỗi chủ một hồ sơ


def test_khong_co_chu_so_huu_la_loi_nghiep_vu_va_khong_luu():
    repo = DevProfileRepository()
    with pytest.raises(DomainError):
        CreateProfile(repo, new_id=lambda: "id-1").execute("")
    assert repo.get("id-1") is None


# ---- endpoint ---------------------------------------------------------


@pytest.fixture
def env():
    repo = DevProfileRepository()
    app.dependency_overrides[create_profile_use_case] = lambda: CreateProfile(repo, new_id=lambda: "id-1")
    yield repo, TestClient(app)
    app.dependency_overrides.clear()


def test_endpoint_tao_ho_so_tra_201_va_id(env):
    repo, client = env
    r = client.post("/profiles", json={"name": "Trần Minh Anh"}, headers=AUTH)
    assert r.status_code == 201
    assert r.json() == {"id": "id-1"}
    assert repo.get("id-1").owner_id == "u1"


def test_endpoint_khong_gui_ten_van_duoc(env):
    _, client = env
    assert client.post("/profiles", json={}, headers=AUTH).status_code == 201


def test_endpoint_thieu_header_la_401(env):
    _, client = env
    assert client.post("/profiles", json={}).status_code == 401

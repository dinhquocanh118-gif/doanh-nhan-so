import pytest

pytest.importorskip("httpx")

from fastapi.testclient import TestClient

from app.Class import Profile
from app.container import DevProfileRepository, publish_profile_use_case
from app.main import app
from app.Use_cases import PublishProfile

if not any(getattr(r, "path", "") == "/profiles/{profile_id}/publish" for r in app.routes):
    pytest.skip("chưa cài endpoint công bố (bước 9d)", allow_module_level=True)

AUTH = {"X-User-Id": "u1"}


@pytest.fixture
def env():
    repo = DevProfileRepository()
    full = Profile(id="p1", owner_id="u1")
    full.edit_field("name", "Trần Minh Anh")
    full.edit_field("role", "Nhà sáng lập")
    repo.save(full)
    repo.save(Profile(id="p2", owner_id="u1"))  # chưa có họ tên

    app.dependency_overrides[publish_profile_use_case] = lambda: PublishProfile(repo)
    yield repo, TestClient(app)
    app.dependency_overrides.clear()


def test_cong_bo_thanh_cong(env):
    repo, client = env
    r = client.post("/profiles/p1/publish", json={"public_keys": ["role"]}, headers=AUTH)
    assert r.status_code == 200
    assert r.json()["share_id"] == repo.get("p1").publication.share_id


def test_thieu_header_la_401(env):
    _, client = env
    assert client.post("/profiles/p1/publish", json={"public_keys": []}).status_code == 401


def test_nguoi_khac_la_404(env):
    _, client = env
    r = client.post("/profiles/p1/publish", json={"public_keys": []}, headers={"X-User-Id": "ke-la"})
    assert r.status_code == 404


def test_vi_pham_luat_la_422_kem_thong_bao_chuoi(env):
    _, client = env
    r = client.post("/profiles/p2/publish", json={"public_keys": []}, headers=AUTH)
    assert r.status_code == 422
    assert r.json() == {"detail": "Cần có họ tên trước khi công bố."}


def test_body_sai_dinh_dang_la_422_detail_la_danh_sach(env):
    _, client = env
    r = client.post("/profiles/p1/publish", json={"public_keys": "role"}, headers=AUTH)
    assert r.status_code == 422
    assert isinstance(r.json()["detail"], list)

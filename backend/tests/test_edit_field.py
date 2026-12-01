from datetime import datetime, timezone

import pytest

pytest.importorskip("httpx")

try:
    from app.Use_cases import EditField
    from app.container import edit_field_use_case
except ImportError:
    pytest.skip("chưa cài EditField (bước 9f)", allow_module_level=True)

from fastapi.testclient import TestClient

from app.Class import DomainError, Profile, TrustTier, Verification
from app.container import DevProfileRepository
from app.main import app
from app.Use_cases import NotFoundError

if not any(getattr(r, "path", "") == "/profiles/{profile_id}/fields/{field_key}" for r in app.routes):
    pytest.skip("chưa cài endpoint sửa trường (bước 9f)", allow_module_level=True)

NOW = datetime(2026, 11, 30, 9, 0, tzinfo=timezone.utc)
AUTH = {"X-User-Id": "u1"}


def make_repo():
    repo = DevProfileRepository()
    p = Profile(id="p1", owner_id="u1")
    p.edit_field("name", "Trần Minh Anh")
    p.edit_field("role", "Nhà sáng lập")
    p.verify_field(
        "role",
        Verification(
            field_key="role",
            value="Nhà sáng lập",
            verifier_id="org1",
            verifier_name="Hiệp hội",
            at=NOW,
        ),
    )
    repo.save(p)
    return repo


# ---- use case ---------------------------------------------------------


def test_sua_truong_duoc_luu_va_tra_ve_truong_moi():
    repo = make_repo()
    f = EditField(repo).execute("p1", "u1", "company", "Mộc Studio")
    assert f.value == "Mộc Studio"
    assert repo.get("p1").field("company").value == "Mộc Studio"


def test_sua_noi_dung_truong_da_xac_nhan_thi_mat_huy_hieu():
    repo = make_repo()
    assert repo.get("p1").field("role").tier == TrustTier.VERIFIED
    f = EditField(repo).execute("p1", "u1", "role", "Giám đốc")
    assert f.tier == TrustTier.SELF_DECLARED
    assert repo.get("p1").field("role").tier == TrustTier.SELF_DECLARED


def test_nguoi_la_khong_sua_duoc_va_ho_so_khong_doi():
    repo = make_repo()
    with pytest.raises(NotFoundError):
        EditField(repo).execute("p1", "ke-la", "role", "Giám đốc")
    assert repo.get("p1").field("role").value == "Nhà sáng lập"


def test_truong_la_la_loi_nghiep_vu():
    with pytest.raises(DomainError):
        EditField(make_repo()).execute("p1", "u1", "abc", "x")


# ---- endpoint ---------------------------------------------------------


@pytest.fixture
def env():
    repo = make_repo()
    app.dependency_overrides[edit_field_use_case] = lambda: EditField(repo)
    yield repo, TestClient(app)
    app.dependency_overrides.clear()


def test_endpoint_sua_truong_tra_noi_dung_va_bac_tin_cay_moi(env):
    repo, client = env
    r = client.patch("/profiles/p1/fields/role", json={"value": "Giám đốc"}, headers=AUTH)
    assert r.status_code == 200
    assert r.json() == {"key": "role", "value": "Giám đốc", "tier": "self_declared", "summary": None}
    assert repo.get("p1").field("role").value == "Giám đốc"


def test_endpoint_thieu_header_401_nguoi_la_404_truong_la_422(env):
    _, client = env
    body = {"value": "x"}
    assert client.patch("/profiles/p1/fields/role", json=body).status_code == 401
    assert client.patch("/profiles/p1/fields/role", json=body, headers={"X-User-Id": "ke-la"}).status_code == 404
    assert client.patch("/profiles/p1/fields/abc", json=body, headers=AUTH).status_code == 422


def test_endpoint_thieu_value_la_422_detail_danh_sach(env):
    _, client = env
    r = client.patch("/profiles/p1/fields/role", json={}, headers=AUTH)
    assert r.status_code == 422
    assert isinstance(r.json()["detail"], list)

from datetime import datetime, timezone

import pytest

pytest.importorskip("httpx")

try:
    from app.Use_cases import GetOwnProfile
    from app.container import get_own_profile_use_case
except ImportError:
    pytest.skip("chưa cài GetOwnProfile (bước 9h)", allow_module_level=True)

from fastapi.testclient import TestClient

from app.Class import FIELD_KEYS, Profile, Verification
from app.container import DevProfileRepository
from app.main import app
from app.Use_cases import NotFoundError

if not any(getattr(r, "path", "") == "/profiles/{profile_id}" for r in app.routes):
    pytest.skip("chưa cài endpoint xem hồ sơ của chủ (bước 9h)", allow_module_level=True)

NOW = datetime(2026, 11, 30, 9, 0, tzinfo=timezone.utc)
AUTH = {"X-User-Id": "u1"}


def make_repo(published=False):
    repo = DevProfileRepository()
    p = Profile(id="p1", owner_id="u1")
    p.edit_field("name", "Trần Minh Anh")
    p.edit_field("role", "Nhà sáng lập")
    p.edit_field("contact", "0900000000")
    p.set_sources("role", ("cv1",))
    p.verify_field(
        "role",
        Verification(
            field_key="role",
            value="Nhà sáng lập",
            verifier_id="org1",
            verifier_name="Hiệp hội Phương Nam",
            at=NOW,
        ),
    )
    if published:
        p.publish("share-1", ["role"], NOW)
        p.edit_field("role", "Giám đốc")  # nháp đã đi khác ảnh chụp
    repo.save(p)
    return repo


# ---- use case ---------------------------------------------------------


def test_chu_ho_so_xem_duoc_ho_so_cua_minh():
    profile = GetOwnProfile(make_repo()).execute("p1", "u1")
    assert profile.id == "p1"


def test_nguoi_la_hoac_ho_so_khong_co_la_not_found():
    use_case = GetOwnProfile(make_repo())
    with pytest.raises(NotFoundError):
        use_case.execute("p1", "ke-la")
    with pytest.raises(NotFoundError):
        use_case.execute("khong-co", "u1")


# ---- endpoint ---------------------------------------------------------


@pytest.fixture
def env():
    holder = {}

    def use_case():
        return GetOwnProfile(holder["repo"])

    app.dependency_overrides[get_own_profile_use_case] = use_case
    client = TestClient(app)

    def setup(published=False):
        holder["repo"] = make_repo(published)
        return client

    yield setup
    app.dependency_overrides.clear()


def test_endpoint_tra_du_9_truong_ban_nhap_kem_bac_tin_cay(env):
    client = env()
    r = client.get("/profiles/p1", headers=AUTH)
    assert r.status_code == 200
    data = r.json()
    assert [f["key"] for f in data["fields"]] == list(FIELD_KEYS)
    role = next(f for f in data["fields"] if f["key"] == "role")
    assert role["tier"] == "verified"
    assert role["verified_by"] == "Hiệp hội Phương Nam"
    assert role["source_ids"] == ["cv1"]
    assert data["share_id"] is None
    assert data["revision"] > 0


def test_endpoint_chu_thay_ban_nhap_va_ma_chia_se_con_ban_cong_bo_van_cu(env):
    client = env(published=True)
    data = client.get("/profiles/p1", headers=AUTH).json()
    role = next(f for f in data["fields"] if f["key"] == "role")
    assert role["value"] == "Giám đốc"  # bản nháp
    assert data["share_id"] == "share-1"
    assert data["published_at"] is not None


def test_endpoint_thieu_header_401_nguoi_la_404(env):
    client = env()
    assert client.get("/profiles/p1").status_code == 401
    assert client.get("/profiles/p1", headers={"X-User-Id": "ke-la"}).status_code == 404

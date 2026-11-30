from datetime import datetime, timezone

import pytest

pytest.importorskip("httpx")

try:
    from app.Use_cases import GetPublicProfile
    from app.container import get_public_profile_use_case
except ImportError:
    pytest.skip("chưa cài GetPublicProfile (bước 9g)", allow_module_level=True)

from fastapi.testclient import TestClient

from app.Class import Profile, TrustTier, Verification
from app.container import DevProfileRepository
from app.main import app
from app.Use_cases import NotFoundError

if not any(getattr(r, "path", "") == "/public/{share_id}" for r in app.routes):
    pytest.skip("chưa cài endpoint xem công khai (bước 9g)", allow_module_level=True)

NOW = datetime(2026, 11, 30, 9, 0, tzinfo=timezone.utc)


def make_repo():
    repo = DevProfileRepository()
    p = Profile(id="p1", owner_id="u1")
    p.edit_field("name", "Trần Minh Anh")
    p.edit_field("role", "Nhà sáng lập")
    p.edit_field("contact", "0900000000")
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
    p.publish("share-1", ["role"], NOW)  # không chọn contact
    repo.save(p)
    return repo


# ---- kho: tìm theo mã chia sẻ -----------------------------------------


def test_kho_tim_theo_ma_chia_se():
    repo = make_repo()
    assert repo.get_by_share_id("share-1").id == "p1"
    assert repo.get_by_share_id("khong-co") is None


# ---- use case ---------------------------------------------------------


def test_xem_cong_khai_tra_ve_ban_cong_bo():
    pub = GetPublicProfile(make_repo()).execute("share-1")
    assert [f.key for f in pub.fields] == ["name", "role"]


def test_ma_la_hoac_chua_cong_bo_la_not_found():
    repo = make_repo()
    repo.save(Profile(id="p2", owner_id="u1"))
    with pytest.raises(NotFoundError):
        GetPublicProfile(repo).execute("khong-co")


def test_tat_chia_se_thi_link_tam_ngung_bat_lai_thi_song_lai():
    repo = make_repo()
    p = repo.get("p1")
    p.stop_sharing()
    repo.save(p)
    with pytest.raises(NotFoundError):
        GetPublicProfile(repo).execute("share-1")

    p = repo.get("p1")
    p.resume_sharing()
    repo.save(p)
    assert GetPublicProfile(repo).execute("share-1")


def test_cong_bo_lai_ma_van_song_va_hien_noi_dung_moi():
    repo = make_repo()
    p = repo.get("p1")
    p.edit_field("role", "Giám đốc")
    p.publish("share-1", ["role"], NOW)
    repo.save(p)
    pub = GetPublicProfile(repo).execute("share-1")
    assert next(f for f in pub.fields if f.key == "role").value == "Giám đốc"


# ---- endpoint ---------------------------------------------------------


@pytest.fixture
def env():
    repo = make_repo()
    app.dependency_overrides[get_public_profile_use_case] = lambda: GetPublicProfile(repo)
    yield repo, TestClient(app)
    app.dependency_overrides.clear()


def test_endpoint_khong_can_dang_nhap_va_chi_tra_truong_da_chon(env):
    _, client = env
    r = client.get("/public/share-1")
    assert r.status_code == 200
    data = r.json()
    assert {f["key"] for f in data["fields"]} == {"name", "role"}
    role = next(f for f in data["fields"] if f["key"] == "role")
    assert role["tier"] == TrustTier.VERIFIED.value
    assert role["verified_by"] == "Hiệp hội Phương Nam"


def test_endpoint_khong_lo_thong_tin_noi_bo(env):
    _, client = env
    text = client.get("/public/share-1").text
    for secret in ("u1", "p1", "0900000000", "owner", "revision", "source"):
        assert secret not in text


def test_endpoint_sua_nhap_khong_anh_huong_ban_cong_bo(env):
    repo, client = env
    p = repo.get("p1")
    p.edit_field("role", "Giám đốc")
    repo.save(p)
    role = next(f for f in client.get("/public/share-1").json()["fields"] if f["key"] == "role")
    assert role["value"] == "Nhà sáng lập"


def test_endpoint_ma_la_la_404(env):
    _, client = env
    assert client.get("/public/khong-co").status_code == 404

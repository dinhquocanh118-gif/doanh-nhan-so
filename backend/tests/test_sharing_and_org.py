import pytest

pytest.importorskip("httpx")

from fastapi.testclient import TestClient

from app import container
from app.Class import DomainError, Organization, Profile
from app.container import DevOrganizationRepository, DevProfileRepository
from app.main import app
from app.Use_cases import (
    GetOrCreateMyProfile,
    GetOrganizationMembers,
    JoinOrganization,
    NotFoundError,
    ReviewMember,
    SetSharing,
    VerifyField,
    GetPublicProfile,
    ListMyOrganizations,
    PublishProfile,
)

USER = {"X-User-Id": "u1"}
ADMIN = {"X-User-Id": "admin1"}


# ---- domain: tổ chức ---------------------------------------------------


def make_org():
    return Organization(id="o1", name="Hiệp hội", admin_ids=["admin1"], invite_code="CODE")


def test_xin_vao_dung_ma_thi_cho_duyet_chua_phai_thanh_vien():
    org = make_org()
    org.request_join("p1", "CODE")
    assert org.pending_ids == ["p1"] and not org.has_member("p1")


def test_xin_vao_sai_ma_bi_chan_va_to_chuc_khong_co_ma_thi_khong_ai_vao_duoc():
    with pytest.raises(DomainError):
        make_org().request_join("p1", "SAI")
    with pytest.raises(DomainError):
        Organization(id="o", name="A").request_join("p1", "")


def test_chi_quan_tri_duyet_va_chi_duyet_nguoi_da_xin():
    org = make_org()
    org.request_join("p1", "CODE")
    with pytest.raises(DomainError):
        org.approve_member("u1", "p1")
    with pytest.raises(DomainError):
        org.approve_member("admin1", "p-la")
    org.approve_member("admin1", "p1")
    assert org.has_member("p1") and org.pending_ids == []


def test_tu_choi_xoa_khoi_hang_cho():
    org = make_org()
    org.request_join("p1", "CODE")
    org.reject_member("admin1", "p1")
    assert org.pending_ids == [] and not org.has_member("p1")


# ---- use case ---------------------------------------------------------


def test_bat_tat_chia_se_use_case_luu_va_khong_ghi_thua():
    repo = DevProfileRepository()
    p = Profile(id="p1", owner_id="u1")
    p.edit_field("name", "A")
    p.publish("s1", [], __import__("datetime").datetime(2026, 1, 1, tzinfo=__import__("datetime").timezone.utc))
    repo.save(p)
    use_case = SetSharing(repo)
    assert not use_case.execute("p1", "u1", False).is_sharing
    assert not repo.get("p1").is_sharing
    rev = repo.get("p1").revision
    use_case.execute("p1", "u1", False)
    assert repo.get("p1").revision == rev
    assert use_case.execute("p1", "u1", True).is_sharing
    with pytest.raises(NotFoundError):
        use_case.execute("p1", "ke-la", True)


def test_moi_nguoi_mot_ho_so():
    repo = DevProfileRepository()
    use_case = GetOrCreateMyProfile(repo)
    a = use_case.execute("u1")
    assert use_case.execute("u1").id == a.id
    assert use_case.execute("u2").id != a.id


def test_nguoi_la_khong_xem_duoc_thanh_vien_cua_to_chuc():
    orgs = DevOrganizationRepository()
    orgs.save(make_org())
    with pytest.raises(NotFoundError):
        GetOrganizationMembers(DevProfileRepository(), orgs).execute("o1", "u1")
    with pytest.raises(NotFoundError):
        GetOrganizationMembers(DevProfileRepository(), orgs).execute("khong-co", "admin1")


# ---- luồng đầy đủ qua HTTP ---------------------------------------------


@pytest.fixture
def client():
    profiles = DevProfileRepository()
    orgs = DevOrganizationRepository()
    orgs.save(make_org())
    o = app.dependency_overrides
    o[container.my_profile_use_case] = lambda: GetOrCreateMyProfile(profiles)
    o[container.edit_field_use_case] = lambda: __import__("app.Use_cases", fromlist=["EditField"]).EditField(profiles)
    o[container.set_sharing_use_case] = lambda: SetSharing(profiles)
    o[container.publish_profile_use_case] = lambda: PublishProfile(profiles)
    o[container.get_public_profile_use_case] = lambda: GetPublicProfile(profiles)
    o[container.join_organization_use_case] = lambda: JoinOrganization(profiles, orgs)
    o[container.list_my_organizations_use_case] = lambda: ListMyOrganizations(orgs)
    o[container.organization_members_use_case] = lambda: GetOrganizationMembers(profiles, orgs)
    o[container.review_member_use_case] = lambda: ReviewMember(orgs)
    o[container.verify_field_use_case] = lambda: VerifyField(profiles, orgs)
    yield TestClient(app)
    o.clear()


def test_luong_day_du_tu_tao_ho_so_den_huy_hieu_tren_trang_cong_khai(client):
    me = client.get("/me/profile", headers=USER).json()
    pid = me["id"]
    assert client.get("/me/profile", headers=USER).json()["id"] == pid  # một người một hồ sơ

    client.patch(f"/profiles/{pid}/fields/name", json={"value": "Trần Minh Anh"}, headers=USER)
    client.patch(f"/profiles/{pid}/fields/role", json={"value": "Nhà sáng lập"}, headers=USER)

    # xin vào tổ chức: sai mã bị chặn, đúng mã thì chờ duyệt
    bad = client.post("/organizations/join", json={"profile_id": pid, "invite_code": "SAI"}, headers=USER)
    assert bad.status_code == 422
    ok = client.post("/organizations/join", json={"profile_id": pid, "invite_code": "CODE"}, headers=USER)
    assert ok.json() == {"organization": "Hiệp hội"}

    # người thường không vào được khu quản trị
    assert client.get("/organizations/o1/members", headers=USER).status_code == 404

    mine = client.get("/organizations/mine", headers=ADMIN).json()
    assert mine[0]["pending_count"] == 1 and mine[0]["invite_code"] == "CODE"
    members = client.get("/organizations/o1/members", headers=ADMIN).json()
    assert members["pending"] == [{"id": pid, "name": "Trần Minh Anh"}]

    # chưa duyệt thì chưa xác nhận được
    v = {"field_key": "role", "seen_value": "Nhà sáng lập"}
    assert client.post(f"/organizations/o1/members/{pid}/verifications", json=v, headers=ADMIN).status_code == 422

    assert client.post(f"/organizations/o1/members/{pid}/review", json={"approve": True}, headers=ADMIN).status_code == 204
    members = client.get("/organizations/o1/members", headers=ADMIN).json()
    assert [m["id"] for m in members["members"]] == [pid] and members["pending"] == []

    # xác nhận nội dung đã thấy; sai nội dung thì bị từ chối
    stale = {"field_key": "role", "seen_value": "Giám đốc"}
    assert client.post(f"/organizations/o1/members/{pid}/verifications", json=stale, headers=ADMIN).status_code == 422
    assert client.post(f"/organizations/o1/members/{pid}/verifications", json=v, headers=ADMIN).status_code == 204

    # công bố, đối tác thấy huy hiệu
    share = client.post(f"/profiles/{pid}/publish", json={"public_keys": ["role"]}, headers=USER).json()["share_id"]
    role = next(f for f in client.get(f"/public/{share}").json()["fields"] if f["key"] == "role")
    assert role["tier"] == "verified" and role["verified_by"] == "Hiệp hội"

    # tắt chia sẻ: link tạm ngừng; bật lại: cùng link
    off = client.put(f"/profiles/{pid}/sharing", json={"enabled": False}, headers=USER).json()
    assert off["sharing"] is False and off["share_id"] == share
    assert client.get(f"/public/{share}").status_code == 404
    on = client.put(f"/profiles/{pid}/sharing", json={"enabled": True}, headers=USER).json()
    assert on["sharing"] is True
    assert client.get(f"/public/{share}").status_code == 200


def test_cors_cho_phep_frontend_dev_goi_api():
    c = TestClient(app)
    r = c.options(
        "/me/profile",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "PATCH",
            "Access-Control-Request-Headers": "x-user-id,content-type",
        },
    )
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"
    bad = c.options(
        "/me/profile",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"},
    )
    assert "access-control-allow-origin" not in bad.headers

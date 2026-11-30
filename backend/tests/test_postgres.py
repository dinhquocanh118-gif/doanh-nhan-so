import json
import os
import uuid
from datetime import datetime, timezone

import pytest

from app.accounts import User
from app.Class import DomainError, Organization, Profile, TrustTier, Verification
from app.postgres import (
    Database,
    PostgresOrganizationRepository,
    PostgresProfileRepository,
    PostgresUserRepository,
    profile_to_row,
    row_to_organization,
    row_to_profile,
)

NOW = datetime(2026, 11, 30, 9, 0, tzinfo=timezone.utc)


def rich_profile(stopped=False, drift=True):
    p = Profile(id="p1", owner_id="u1")
    p.edit_field("name", "Trần Minh Anh")
    p.edit_field("role", "Nhà sáng lập")
    p.edit_field("experience", "2021 - nay | Mộc Studio\n2017 - 2021 | Xưởng nội thất")
    p.set_sources("role", ("cv1", "web1"))
    p.verify_field(
        "role",
        Verification(field_key="role", value="Nhà sáng lập", verifier_id="o1", verifier_name="Hiệp hội", at=NOW),
    )
    p.publish("share-1", ["role", "experience"], NOW)
    if drift:
        p.edit_field("role", "Giám đốc")  # nháp khác ảnh chụp
    if stopped:
        p.stop_sharing()
    return p


def through_json(row):
    """Mô phỏng đường đi qua cột jsonb: ghi ra chuỗi rồi đọc lại."""
    return {**row, "fields": json.loads(json.dumps(row["fields"])), "publication": json.loads(json.dumps(row["publication"]))}


@pytest.mark.parametrize("stopped", [False, True])
def test_ho_so_di_qua_cot_json_van_giu_nguyen(stopped):
    p = rich_profile(stopped)
    q = row_to_profile(through_json(profile_to_row(p)))
    assert q.id == p.id and q.owner_id == p.owner_id and q.revision == p.revision
    assert q.share_id == "share-1" and q.is_sharing == p.is_sharing
    for key, f in p.fields.items():
        g = q.fields[key]
        assert (g.value, g.source_ids, g.verification, g.tier) == (f.value, f.source_ids, f.verification, f.tier)
    assert q.publication == p.publication


def test_huy_hieu_va_ban_chup_khong_mat_sau_khi_luu():
    p = rich_profile(drift=False)
    q = row_to_profile(through_json(profile_to_row(p)))
    assert q.field("role").tier == TrustTier.VERIFIED
    pub_role = next(f for f in q.publication.fields if f.key == "role")
    assert pub_role.verified_by == "Hiệp hội" and pub_role.verified_at == NOW


def test_ho_so_moi_trong_khong_co_ban_chup():
    row = profile_to_row(Profile(id="p9", owner_id="u9"))
    assert row["publication"] is None and row["share_id"] is None and row["sharing_enabled"] is False
    q = row_to_profile(through_json(row))
    assert not q.is_sharing and q.share_id is None


def test_to_chuc_tu_dong_ve_dung_trang_thai():
    org = Organization(id="o1", name="Hiệp hội", admin_ids=["a"], member_ids=["p1"], invite_code="C", pending_ids=["p2"])
    row = {
        "id": org.id,
        "name": org.name,
        "invite_code": org.invite_code,
        "admin_ids": org.admin_ids,
        "member_ids": org.member_ids,
        "pending_ids": org.pending_ids,
    }
    q = row_to_organization(row)
    assert (q.admin_ids, q.member_ids, q.pending_ids, q.invite_code) == (["a"], ["p1"], ["p2"], "C")


# ---- kiểm thử tích hợp: chỉ chạy khi có DATABASE_URL (ghi dữ liệu có tiền tố rồi dọn) ----

needs_db = pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="chưa đặt DATABASE_URL (test tích hợp)")


@pytest.fixture
def db():
    database = Database(os.environ["TEST_DATABASE_URL"])
    database.open()
    tag = "test-" + uuid.uuid4().hex[:10]
    yield database, tag
    database.run("delete from public.profiles where id like %s", (tag + "%",))
    database.run("delete from public.organizations where id like %s", (tag + "%",))
    database.run("delete from public.app_users where id like %s", (tag + "%",))
    database.close()


@needs_db
def test_tich_hop_luu_doc_ho_so(db):
    database, tag = db
    repo = PostgresProfileRepository(database)
    p = Profile(id=f"{tag}-p", owner_id=f"{tag}-u")
    p.edit_field("name", "Trần Minh Anh")
    p.publish(f"{tag}-share", [], NOW)
    repo.save(p)
    assert repo.get(f"{tag}-p").field("name").value == "Trần Minh Anh"
    assert repo.get_by_share_id(f"{tag}-share").id == f"{tag}-p"
    assert repo.get_by_owner(f"{tag}-u").id == f"{tag}-p"
    p.stop_sharing()
    repo.save(p)  # ghi đè lần hai
    assert repo.get(f"{tag}-p").is_sharing is False
    assert repo.get("khong-co") is None


@needs_db
def test_tich_hop_to_chuc_va_tai_khoan(db):
    database, tag = db
    orgs = PostgresOrganizationRepository(database)
    orgs.save(Organization(id=f"{tag}-o", name="Hiệp hội", admin_ids=[f"{tag}-a"], invite_code=f"{tag}-code"))
    org = orgs.get_by_invite_code(f"{tag}-code")
    org.request_join(f"{tag}-p", f"{tag}-code")
    orgs.save(org)
    assert orgs.get(f"{tag}-o").pending_ids == [f"{tag}-p"]
    assert [o.id for o in orgs.list_for_admin(f"{tag}-a")] == [f"{tag}-o"]

    users = PostgresUserRepository(database)
    users.save(User(id=f"{tag}-x", username=f"{tag}-name", password_hash="h"))
    assert users.get_by_username(f"{tag}-name").id == f"{tag}-x"
    with pytest.raises(DomainError):
        users.save(User(id=f"{tag}-y", username=f"{tag}-name", password_hash="h"))

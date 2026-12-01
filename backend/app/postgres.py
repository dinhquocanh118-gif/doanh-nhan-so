"""Kho lưu trữ PostgreSQL (hạ tầng). Tầng trên chỉ biết các hợp đồng trong Repository.py."""
from datetime import datetime

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from .accounts import User
from .Repository import RevisionConflict
from .Class import (
    FIELD_KEYS,
    DomainError,
    Organization,
    Profile,
    ProfileField,
    Publication,
    Summary,
    PublishedField,
    TrustTier,
    Verification,
)

# ---------------------------------------------------------------- chuyển đổi đối tượng <-> dữ liệu


def _verification_to_json(v: Verification | None) -> dict | None:
    if v is None:
        return None
    return {
        "field_key": v.field_key,
        "value": v.value,
        "verifier_id": v.verifier_id,
        "verifier_name": v.verifier_name,
        "at": v.at.isoformat(),
    }


def _verification_from_json(d: dict | None) -> Verification | None:
    if not d:
        return None
    return Verification(
        field_key=d["field_key"],
        value=d["value"],
        verifier_id=d["verifier_id"],
        verifier_name=d["verifier_name"],
        at=datetime.fromisoformat(d["at"]),
    )


def _summary_from_json(d: dict | None) -> Summary | None:
    if not d:
        return None
    try:
        return Summary(text=d["text"], for_value=d["for_value"])
    except (DomainError, KeyError):
        return None  # tóm tắt hỏng không được làm hỏng cả hồ sơ


def profile_to_row(p: Profile) -> dict:
    fields = {
        key: {
            "value": f.value,
            "source_ids": list(f.source_ids),
            "verification": _verification_to_json(f.verification),
            "summary": {"text": f.summary.text, "for_value": f.summary.for_value} if f.summary else None,
        }
        for key, f in p.fields.items()
    }
    pub = p.publication
    publication = (
        {
            "share_id": pub.share_id,
            "published_at": pub.published_at.isoformat(),
            "fields": [
                {
                    "key": f.key,
                    "value": f.value,
                    "tier": f.tier.value,
                    "verified_by": f.verified_by,
                    "verified_at": f.verified_at.isoformat() if f.verified_at else None,
                    "summary": f.summary,
                }
                for f in pub.fields
            ],
        }
        if pub
        else None
    )
    return {
        "id": p.id,
        "owner_id": p.owner_id,
        "revision": p.revision,
        "fields": fields,
        "publication": publication,
        "share_id": p.share_id,
        "sharing_enabled": p.is_sharing,
    }


def row_to_profile(row: dict) -> Profile:
    fields = {
        key: ProfileField(
            key=key,
            value=data.get("value", ""),
            source_ids=tuple(data.get("source_ids", ())),
            verification=_verification_from_json(data.get("verification")),
            summary=_summary_from_json(data.get("summary")),
        )
        for key, data in (row["fields"] or {}).items()
        if key in FIELD_KEYS
    }
    pub = row["publication"]
    publication = (
        Publication(
            share_id=pub["share_id"],
            published_at=datetime.fromisoformat(pub["published_at"]),
            fields=tuple(
                PublishedField(
                    key=f["key"],
                    value=f["value"],
                    tier=TrustTier(f["tier"]),
                    verified_by=f["verified_by"],
                    verified_at=datetime.fromisoformat(f["verified_at"]) if f["verified_at"] else None,
                    summary=f.get("summary"),
                )
                for f in pub["fields"]
            ),
        )
        if pub
        else None
    )
    return Profile(
        id=row["id"],
        owner_id=row["owner_id"],
        fields=fields,
        revision=row["revision"],
        publication=publication,
        share_id=row["share_id"],
        sharing_enabled=row["sharing_enabled"],
    )


def row_to_organization(row: dict) -> Organization:
    return Organization(
        id=row["id"],
        name=row["name"],
        admin_ids=row["admin_ids"],
        member_ids=row["member_ids"],
        invite_code=row["invite_code"],
        pending_ids=row["pending_ids"],
    )


# ---------------------------------------------------------------- kết nối


class Database:
    def __init__(self, url: str) -> None:
        self._pool = ConnectionPool(
            url,
            min_size=1,
            max_size=5,
            open=False,
            # prepare_threshold=None: tương thích bộ gộp kết nối (pooler) của Supabase.
            kwargs={"row_factory": dict_row, "prepare_threshold": None, "connect_timeout": 10},
        )

    def open(self) -> None:
        self._pool.open(wait=True, timeout=20)

    def close(self) -> None:
        self._pool.close()

    def one(self, sql: str, params: dict | tuple = ()) -> dict | None:
        with self._pool.connection() as conn:
            return conn.execute(sql, params).fetchone()

    def all(self, sql: str, params: dict | tuple = ()) -> list[dict]:
        with self._pool.connection() as conn:
            return conn.execute(sql, params).fetchall()

    def run(self, sql: str, params: dict | tuple = ()) -> None:
        with self._pool.connection() as conn:
            conn.execute(sql, params)


# ---------------------------------------------------------------- các kho


class PostgresProfileRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    def get(self, profile_id: str) -> Profile | None:
        row = self._db.one("select * from public.profiles where id = %s", (profile_id,))
        return row_to_profile(row) if row else None

    def get_by_share_id(self, share_id: str) -> Profile | None:
        row = self._db.one("select * from public.profiles where share_id = %s", (share_id,))
        return row_to_profile(row) if row else None

    def get_by_owner(self, owner_id: str) -> Profile | None:
        row = self._db.one("select * from public.profiles where owner_id = %s", (owner_id,))
        return row_to_profile(row) if row else None

    @staticmethod
    def _params(profile: Profile) -> dict:
        r = profile_to_row(profile)
        return {**r, "fields": Jsonb(r["fields"]), "publication": Jsonb(r["publication"]) if r["publication"] else None}

    def add(self, profile: Profile) -> None:
        try:
            self._db.run(
                """
                insert into public.profiles (id, owner_id, revision, fields, publication, share_id, sharing_enabled)
                values (%(id)s, %(owner_id)s, %(revision)s, %(fields)s, %(publication)s, %(share_id)s, %(sharing_enabled)s)
                """,
                self._params(profile),
            )
        except psycopg.errors.UniqueViolation:
            raise RevisionConflict("Hồ sơ đã tồn tại.") from None

    def update(self, profile: Profile, expected_revision: int) -> None:
        """Chỉ ghi khi phiên bản đang lưu đúng bằng expected_revision (một câu lệnh, nguyên tử)."""
        row = self._db.one(
            """
            update public.profiles set
              revision = %(revision)s, fields = %(fields)s, publication = %(publication)s,
              share_id = %(share_id)s, sharing_enabled = %(sharing_enabled)s, updated_at = now()
            where id = %(id)s and revision = %(expected)s
            returning id
            """,
            {**self._params(profile), "expected": expected_revision},
        )
        if row is None:
            raise RevisionConflict("Hồ sơ đã được thay đổi ở nơi khác.")

    def save(self, profile: Profile) -> None:
        """Ghi không điều kiện (dữ liệu mẫu, test). Use case dùng add/update."""
        r = profile_to_row(profile)
        self._db.run(
            """
            insert into public.profiles (id, owner_id, revision, fields, publication, share_id, sharing_enabled)
            values (%(id)s, %(owner_id)s, %(revision)s, %(fields)s, %(publication)s, %(share_id)s, %(sharing_enabled)s)
            on conflict (id) do update set
              revision = excluded.revision,
              fields = excluded.fields,
              publication = excluded.publication,
              share_id = excluded.share_id,
              sharing_enabled = excluded.sharing_enabled,
              updated_at = now()
            """,
            {**r, "fields": Jsonb(r["fields"]), "publication": Jsonb(r["publication"]) if r["publication"] else None},
        )


class PostgresOrganizationRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    def get(self, org_id: str) -> Organization | None:
        row = self._db.one("select * from public.organizations where id = %s", (org_id,))
        return row_to_organization(row) if row else None

    def get_by_invite_code(self, code: str) -> Organization | None:
        row = self._db.one("select * from public.organizations where invite_code = %s", (code,))
        return row_to_organization(row) if row else None

    def list_for_admin(self, admin_id: str) -> list[Organization]:
        rows = self._db.all("select * from public.organizations where %s = any(admin_ids) order by name", (admin_id,))
        return [row_to_organization(r) for r in rows]

    def save(self, org: Organization) -> None:
        self._db.run(
            """
            insert into public.organizations (id, name, invite_code, admin_ids, member_ids, pending_ids)
            values (%s, %s, %s, %s, %s, %s)
            on conflict (id) do update set
              name = excluded.name,
              invite_code = excluded.invite_code,
              admin_ids = excluded.admin_ids,
              member_ids = excluded.member_ids,
              pending_ids = excluded.pending_ids
            """,
            (org.id, org.name, org.invite_code, org.admin_ids, org.member_ids, org.pending_ids),
        )


class PostgresUserRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    def get_by_username(self, username: str) -> User | None:
        row = self._db.one("select id, username, password_hash from public.app_users where username = %s", (username,))
        return User(**row) if row else None

    def save(self, user: User) -> None:
        """Chỉ thêm mới. Trùng tên (kể cả hai yêu cầu đăng ký cùng lúc) được database chặn."""
        try:
            self._db.run(
                "insert into public.app_users (id, username, password_hash) values (%s, %s, %s)",
                (user.id, user.username, user.password_hash),
            )
        except psycopg.errors.UniqueViolation:
            raise DomainError("Tên đăng nhập đã được dùng.") from None

from datetime import datetime, timezone
from typing import Callable
from uuid import uuid4

from Repository import OrganizationRepository, ProfileRepository
from backend.app.Class import Profile, ProfileField, Publication


class NotFoundError(Exception):
    pass


def _new_id() -> str:
    return str(uuid4())

def _new_share_id() -> str:
    return str(uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)

def _load_owned(repo: ProfileRepository, profile_id: str, requester_id: str) -> Profile:
    profile = repo.get(profile_id)
    if profile is None or profile.owner_id != requester_id:
        raise NotFoundError("Không tìm thấy hồ sơ.")
    return profile

class PublishProfile:
    def __init__(
        self,
        repo: ProfileRepository,
        new_share_id: Callable[[], str] = _new_share_id,
        clock: Callable[[], datetime] = _now,
    ) -> None:
        self._repo = repo
        self._new_share_id = new_share_id
        self._clock = clock

    def execute(self, profile_id: str, requester_id: str, public_keys: list[str]) -> str:
        """
        Thực hiện Action Publish
        Tham số:
        1. ID của Profile
        2. ID người Request
        3. Thông tin muốn publish
        """
        profile = _load_owned(self._repo, profile_id, requester_id)

        profile.publish(
            share_id=self._new_share_id(),
            public_keys=public_keys,
            now=self._clock(),
        )

        self._repo.save(profile)
        return profile.publication.share_id

class VerifyField:
    def __init__(
        self,
        profiles: ProfileRepository,
        organizations: OrganizationRepository,
        clock: Callable[[], datetime] = _now,
    ) -> None:
        self._profiles = profiles
        self._organizations = organizations
        self._clock = clock

    def execute(
        self,
        org_id: str,
        admin_id: str,
        profile_id: str,
        field_key: str,
        seen_value: str,
    ) -> None:
        org = self._organizations.get(org_id)
        profile = self._profiles.get(profile_id)
        if org is None or profile is None:
            raise NotFoundError("Không tìm thấy tổ chức hoặc hồ sơ.")

        org.verify(admin_id, profile, field_key, seen_value, self._clock())
        self._profiles.save(profile)


class CreateProfile:
    def __init__(
        self,
        repo: ProfileRepository,
        new_id: Callable[[], str] = _new_id,
    ) -> None:
        self._repo = repo
        self._new_id = new_id

    def execute(self, owner_id: str, name: str = "") -> str:
        profile = Profile(id=self._new_id(), owner_id=owner_id)
        if name:
            profile.edit_field("name", name)
        self._repo.save(profile)
        return profile.id


class EditField:
    def __init__(self, repo: ProfileRepository) -> None:
        self._repo = repo

    def execute(
        self,
        profile_id: str,
        requester_id: str,
        field_key: str,
        value: str,
    ) -> ProfileField:
        profile = _load_owned(self._repo, profile_id, requester_id)
        profile.edit_field(field_key, value)
        self._repo.save(profile)
        return profile.field(field_key)


class GetPublicProfile:
    def __init__(self, repo: ProfileRepository) -> None:
        self._repo = repo

    def execute(self, share_id: str) -> Publication:
        profile = self._repo.get_by_share_id(share_id)
        if profile is None or profile.publication is None:
            raise NotFoundError("Không tìm thấy hồ sơ.")
        return profile.publication
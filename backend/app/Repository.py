"""
FILE QUY ĐỊNH KHI GET,SAVE THÌ CẦN CÁI GÌ

"""
from typing import Protocol

from .accounts import User
from .Class import Organization, Profile

class RevisionConflict(Exception):
    """Hồ sơ đã bị thay đổi bởi người khác giữa lúc tải và lúc ghi (hoặc đã tồn tại khi thêm mới)."""


class ProfileRepository(Protocol):
    def get(self, profile_id: str) -> Profile | None:
        ...

    def add(self, profile: Profile) -> None:
        """Thêm hồ sơ mới. Đã có (cùng id hoặc cùng chủ) thì ném RevisionConflict."""
        ...

    def update(self, profile: Profile, expected_revision: int) -> None:
        """Ghi chỉ khi bản đang lưu vẫn đúng phiên bản expected_revision, ngược lại ném RevisionConflict."""
        ...

    def get_by_share_id(self, share_id: str) -> Profile | None:
        ...

    def get_by_owner(self, owner_id: str) -> Profile | None:
        ...

class OrganizationRepository(Protocol):
    def get(self, org_id: str) -> Organization | None:
        ...

    def save(self, org: Organization) -> None:
        ...

    def get_by_invite_code(self, code: str) -> Organization | None:
        ...

    def list_for_admin(self, admin_id: str) -> list[Organization]:
        ...


class UserRepository(Protocol):
    def get_by_username(self, username: str) -> User | None:
        ...

    def save(self, user: User) -> None:
        ...

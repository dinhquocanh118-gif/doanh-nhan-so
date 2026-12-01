import time
from datetime import datetime, timezone
from typing import Callable
from uuid import uuid4

from .accounts import (
    User,
    check_password_policy,
    hash_password,
    normalize_username,
    verify_password,
)
from .auth import AuthError
from .Class import DomainError, Profile, ProfileField, Publication, canon
from .Repository import OrganizationRepository, ProfileRepository, RevisionConflict, UserRepository


class NotFoundError(Exception):
    pass


class FieldConflict(Exception):
    """Nội dung mục này đã bị sửa ở nơi khác so với bản người dùng đang nhìn."""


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


_RETRIES = 3


def _mutate(repo: ProfileRepository, load: Callable[[], Profile], apply: Callable[[Profile], object]):
    """Tải, sửa, rồi ghi có điều kiện phiên bản. Nếu có người ghi xen vào thì tải lại và áp dụng lại.

    Nhờ vậy hai thiết bị sửa hai mục khác nhau đều được giữ; chỉ bản ghi cùng lúc bị thử lại.
    """
    for _ in range(_RETRIES):
        profile = load()
        before = profile.revision
        result = apply(profile)
        if profile.revision == before:
            return result  # không có gì thay đổi, không cần ghi
        try:
            repo.update(profile, before)
            return result
        except RevisionConflict:
            continue
    raise RevisionConflict("Hồ sơ đang được sửa ở nơi khác, hãy thử lại.")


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

        def apply(profile: Profile) -> str:
            share_id = profile.share_id or self._new_share_id()
            profile.publish(share_id=share_id, public_keys=public_keys, now=self._clock())
            return profile.publication.share_id

        return _mutate(self._repo, lambda: _load_owned(self._repo, profile_id, requester_id), apply)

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
        if org is None:
            raise NotFoundError("Không tìm thấy tổ chức hoặc hồ sơ.")

        def load() -> Profile:
            profile = self._profiles.get(profile_id)
            if profile is None:
                raise NotFoundError("Không tìm thấy tổ chức hoặc hồ sơ.")
            return profile

        _mutate(
            self._profiles,
            load,
            lambda profile: org.verify(admin_id, profile, field_key, seen_value, self._clock()),
        )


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
        self._repo.add(profile)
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
        base_value: str | None = None,
        summary: str | None = None,
    ) -> ProfileField:
        """base_value: nội dung người dùng đã thấy trước khi sửa. Lệch với bản đang lưu thì báo xung đột."""

        def apply(profile: Profile) -> ProfileField:
            current = profile.field(field_key)  # khóa lạ ném DomainError ở đây
            if base_value is not None and canon(current.value) != canon(base_value):
                raise FieldConflict("Mục này vừa được sửa ở nơi khác.")
            profile.edit_field(field_key, value, summary)
            return profile.field(field_key)

        return _mutate(self._repo, lambda: _load_owned(self._repo, profile_id, requester_id), apply)


class GetPublicProfile:
    def __init__(self, repo: ProfileRepository) -> None:
        self._repo = repo

    def execute(self, share_id: str) -> Publication:
        profile = self._repo.get_by_share_id(share_id)
        if profile is None or not profile.is_sharing:
            raise NotFoundError("Không tìm thấy hồ sơ.")
        return profile.publication


class GetOwnProfile:
    def __init__(self, repo: ProfileRepository) -> None:
        self._repo = repo

    def execute(self, profile_id: str, requester_id: str) -> Profile:
        return _load_owned(self._repo, profile_id, requester_id)

class SetSharing:
    """Bật/tắt công tắc chia sẻ. Link và nội dung đã chụp được giữ nguyên."""

    def __init__(self, repo: ProfileRepository) -> None:
        self._repo = repo

    def execute(self, profile_id: str, requester_id: str, enabled: bool) -> Profile:

        def apply(profile: Profile) -> Profile:
            if enabled:
                profile.resume_sharing()
            else:
                profile.stop_sharing()
            return profile

        return _mutate(self._repo, lambda: _load_owned(self._repo, profile_id, requester_id), apply)


class GetOrCreateMyProfile:
    """Mỗi người một hồ sơ: có thì trả về, chưa có thì tạo."""

    def __init__(self, repo: ProfileRepository, new_id: Callable[[], str] = _new_id) -> None:
        self._repo = repo
        self._new_id = new_id

    def execute(self, owner_id: str) -> Profile:
        profile = self._repo.get_by_owner(owner_id)
        if profile is None:
            profile = Profile(id=self._new_id(), owner_id=owner_id)
            try:
                self._repo.add(profile)
            except RevisionConflict:
                # Hai yêu cầu cùng lúc: bên kia đã tạo xong, lấy hồ sơ của họ.
                existing = self._repo.get_by_owner(owner_id)
                if existing is None:
                    raise
                return existing
        return profile


def _load_org_as_admin(orgs: OrganizationRepository, org_id: str, admin_id: str):
    org = orgs.get(org_id)
    if org is None or not org.is_admin(admin_id):
        raise NotFoundError("Không tìm thấy tổ chức.")
    return org


class JoinOrganization:
    def __init__(self, profiles: ProfileRepository, organizations: OrganizationRepository) -> None:
        self._profiles = profiles
        self._organizations = organizations

    def execute(self, requester_id: str, profile_id: str, invite_code: str) -> str:
        profile = _load_owned(self._profiles, profile_id, requester_id)
        org = self._organizations.get_by_invite_code(invite_code.strip())
        if org is None:
            raise DomainError("Mã mời không đúng.")
        org.request_join(profile.id, invite_code)
        self._organizations.save(org)
        return org.name


class ListMyOrganizations:
    def __init__(self, organizations: OrganizationRepository) -> None:
        self._organizations = organizations

    def execute(self, admin_id: str) -> list:
        return self._organizations.list_for_admin(admin_id)


class GetOrganizationMembers:
    def __init__(self, profiles: ProfileRepository, organizations: OrganizationRepository) -> None:
        self._profiles = profiles
        self._organizations = organizations

    def execute(self, org_id: str, admin_id: str):
        org = _load_org_as_admin(self._organizations, org_id, admin_id)
        members = [p for p in map(self._profiles.get, org.member_ids) if p]
        pending = [p for p in map(self._profiles.get, org.pending_ids) if p]
        return org, members, pending


class ReviewMember:
    def __init__(self, organizations: OrganizationRepository) -> None:
        self._organizations = organizations

    def execute(self, org_id: str, admin_id: str, profile_id: str, approve: bool) -> None:
        org = _load_org_as_admin(self._organizations, org_id, admin_id)
        if approve:
            org.approve_member(admin_id, profile_id)
        else:
            org.reject_member(admin_id, profile_id)
        self._organizations.save(org)


class TooManyAttempts(Exception):
    pass


class LoginThrottle:
    """Khóa tạm một tên đăng nhập sau nhiều lần sai liên tiếp (chống dò mật khẩu)."""

    def __init__(self, max_failures: int = 5, window: float = 300, clock: Callable[[], float] = time.monotonic) -> None:
        self._max = max_failures
        self._window = window
        self._clock = clock
        self._failures: dict[str, list[float]] = {}

    def _recent(self, key: str) -> list[float]:
        cutoff = self._clock() - self._window
        recent = [t for t in self._failures.get(key, []) if t > cutoff]
        self._failures[key] = recent
        return recent

    def blocked(self, key: str) -> bool:
        return len(self._recent(key)) >= self._max

    def fail(self, key: str) -> None:
        self._recent(key).append(self._clock())

    def reset(self, key: str) -> None:
        self._failures.pop(key, None)


class RegisterUser:
    def __init__(
        self,
        users: UserRepository,
        new_id: Callable[[], str] = _new_id,
        fixed_ids: dict[str, str] | None = None,
    ) -> None:
        self._users = users
        self._new_id = new_id
        self._fixed_ids = fixed_ids or {}

    def execute(self, username: str, password: str) -> User:
        name = normalize_username(username)
        check_password_policy(password)
        if self._users.get_by_username(name) is not None:
            raise DomainError("Tên đăng nhập đã được dùng.")
        user = User(
            id=self._fixed_ids.get(name) or self._new_id(),
            username=name,
            password_hash=hash_password(password),
        )
        self._users.save(user)
        return user


_DUMMY_HASH = hash_password("mat-khau-gia-de-giu-thoi-gian-xu-ly-bang-nhau")


class LoginUser:
    def __init__(self, users: UserRepository, throttle: LoginThrottle | None = None) -> None:
        self._users = users
        self._throttle = throttle or LoginThrottle()

    def execute(self, username: str, password: str) -> User:
        try:
            name = normalize_username(username)
        except DomainError:
            name = None
        key = name or "?"
        if self._throttle.blocked(key):
            raise TooManyAttempts("Thử sai quá nhiều lần. Hãy đợi vài phút rồi thử lại.")
        user = self._users.get_by_username(name) if name else None
        # Luôn băm một lần dù không có người dùng, để không lộ tên nào tồn tại qua thời gian phản hồi.
        ok = verify_password(password or "", user.password_hash if user else _DUMMY_HASH)
        if user is None or not ok:
            self._throttle.fail(key)
            raise AuthError("Sai tên đăng nhập hoặc mật khẩu.")
        self._throttle.reset(key)
        return user

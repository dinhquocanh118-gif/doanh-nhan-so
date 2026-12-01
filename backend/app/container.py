from copy import deepcopy

from fastapi import Header, HTTPException

from . import settings
from .accounts import User
from .auth import AuthError, TokenService
from .Repository import RevisionConflict
from .postgres import (
    Database,
    PostgresOrganizationRepository,
    PostgresProfileRepository,
    PostgresUserRepository,
)

from .Class import Organization, Profile
from .extraction import ExtractProfileFromDocument, ImportLimits
from .llm import OpenAICompatibleLlm
from .qa import AskAboutProfile, AskLimits
from .Use_cases import (
    CreateProfile,
    EditField,
    GetOrCreateMyProfile,
    GetOrganizationMembers,
    GetOwnProfile,
    GetPublicProfile,
    JoinOrganization,
    ListMyOrganizations,
    LoginThrottle,
    LoginUser,
    PublishProfile,
    RegisterUser,
    ReviewMember,
    SetSharing,
    VerifyField,
)


class DevProfileRepository:
    """Kho tạm trong bộ nhớ, CHỈ để phát triển. Sẽ thay bằng PostgreSQL."""

    def __init__(self) -> None:
        self._items: dict[str, Profile] = {}

    def get(self, profile_id: str) -> Profile | None:
        item = self._items.get(profile_id)
        return None if item is None else deepcopy(item)

    def save(self, profile: Profile) -> None:
        """Ghi không điều kiện (dữ liệu mẫu, test). Use case dùng add/update."""
        self._items[profile.id] = deepcopy(profile)

    def add(self, profile: Profile) -> None:
        if profile.id in self._items or any(p.owner_id == profile.owner_id for p in self._items.values()):
            raise RevisionConflict("Hồ sơ đã tồn tại.")
        self._items[profile.id] = deepcopy(profile)

    def update(self, profile: Profile, expected_revision: int) -> None:
        stored = self._items.get(profile.id)
        if stored is None or stored.revision != expected_revision:
            raise RevisionConflict("Hồ sơ đã được thay đổi ở nơi khác.")
        self._items[profile.id] = deepcopy(profile)

    def get_by_share_id(self, share_id: str) -> Profile | None:
        for item in self._items.values():
            if item.publication and item.publication.share_id == share_id:
                return deepcopy(item)
        return None

    def get_by_owner(self, owner_id: str) -> Profile | None:
        for item in self._items.values():
            if item.owner_id == owner_id:
                return deepcopy(item)
        return None


class DevOrganizationRepository:
    """Kho tổ chức tạm trong bộ nhớ, CHỈ để phát triển."""

    def __init__(self) -> None:
        self._items: dict[str, Organization] = {}

    def get(self, org_id: str) -> Organization | None:
        item = self._items.get(org_id)
        return None if item is None else deepcopy(item)

    def save(self, org: Organization) -> None:
        self._items[org.id] = deepcopy(org)

    def get_by_invite_code(self, code: str) -> Organization | None:
        for item in self._items.values():
            if item.invite_code and item.invite_code == code:
                return deepcopy(item)
        return None

    def list_for_admin(self, admin_id: str) -> list[Organization]:
        return [deepcopy(o) for o in self._items.values() if o.is_admin(admin_id)]


class DevUserRepository:
    """Kho tài khoản tạm trong bộ nhớ, CHỈ để phát triển. Sẽ thay bằng Postgres."""

    def __init__(self) -> None:
        self._items: dict[str, User] = {}

    def get_by_username(self, username: str) -> User | None:
        return self._items.get(username)

    def save(self, user: User) -> None:
        self._items[user.username] = user


ADMIN_USER_ID = "admin-user"  # mã cố định của quản trị tổ chức mẫu (xem settings.admin_username)

_database_url = settings.database_url()
if _database_url:
    database = Database(_database_url)
    database.open()
    users = PostgresUserRepository(database)
    profiles = PostgresProfileRepository(database)
    organizations = PostgresOrganizationRepository(database)
else:
    database = None
    users = DevUserRepository()
    profiles = DevProfileRepository()
    organizations = DevOrganizationRepository()

_tokens: TokenService | None = None


def token_service() -> TokenService:
    global _tokens
    if _tokens is None:
        _tokens = TokenService(settings.secret_key())
    return _tokens


def current_user_id(
    authorization: str | None = Header(default=None),
    x_user_id: str | None = Header(default=None),
) -> str:
    """Xác định người gọi bằng Bearer token. Header giả X-User-Id chỉ dùng được khi bật DANHFOLIO_DEV_AUTH=1."""
    if authorization and authorization.lower().startswith("bearer "):
        try:
            return token_service().verify(authorization[7:].strip())
        except AuthError:
            raise HTTPException(status_code=401, detail="Phiên đăng nhập không hợp lệ.") from None
    if settings.dev_auth_enabled() and x_user_id:
        return x_user_id
    raise HTTPException(status_code=401, detail="Chưa đăng nhập.")


def publish_profile_use_case() -> PublishProfile:
    return PublishProfile(profiles)


def _seed_dev_data() -> None:
    p = Profile(id="demo", owner_id="dev-user")
    p.edit_field("name", "Trần Minh Anh")
    p.edit_field("role", "Nhà sáng lập")
    p.edit_field("contact", "0900000000")
    profiles.save(p)


if organizations.get("org-demo") is None:
    organizations.save(
        Organization(
            id="org-demo",
            name="Hiệp hội Phương Nam (dev)",
            admin_ids=[ADMIN_USER_ID],
            invite_code="PHUONGNAM",
        )
    )

if database is None:
    _seed_dev_data()


def create_profile_use_case() -> CreateProfile:
    return CreateProfile(profiles)


def edit_field_use_case() -> EditField:
    return EditField(profiles)


def get_public_profile_use_case() -> GetPublicProfile:
    return GetPublicProfile(profiles)


def get_own_profile_use_case() -> GetOwnProfile:
    return GetOwnProfile(profiles)


def set_sharing_use_case() -> SetSharing:
    return SetSharing(profiles)


def my_profile_use_case() -> GetOrCreateMyProfile:
    return GetOrCreateMyProfile(profiles)


def join_organization_use_case() -> JoinOrganization:
    return JoinOrganization(profiles, organizations)


def list_my_organizations_use_case() -> ListMyOrganizations:
    return ListMyOrganizations(organizations)


def organization_members_use_case() -> GetOrganizationMembers:
    return GetOrganizationMembers(profiles, organizations)


def review_member_use_case() -> ReviewMember:
    return ReviewMember(organizations)


def verify_field_use_case() -> VerifyField:
    return VerifyField(profiles, organizations)


_ask_limits = AskLimits()  # dùng chung giữa các yêu cầu, nếu không mỗi lần hỏi sẽ có bộ đếm mới
_api_key = settings.llm_api_key()
_llm = OpenAICompatibleLlm(_api_key, settings.llm_base_url(), settings.llm_model()) if _api_key else None
_answerer = _llm  # một client, hai việc: hỏi đáp và đọc tài liệu
_import_limits = ImportLimits()


def import_use_case() -> ExtractProfileFromDocument:
    return ExtractProfileFromDocument(profiles, _llm, _import_limits)


def ask_use_case() -> AskAboutProfile:
    return AskAboutProfile(GetPublicProfile(profiles), _answerer, _ask_limits)


_login_throttle = LoginThrottle()


def register_use_case() -> RegisterUser:
    name = settings.admin_username()
    return RegisterUser(users, fixed_ids={name: ADMIN_USER_ID} if name else None)


def login_use_case() -> LoginUser:
    return LoginUser(users, _login_throttle)

from copy import deepcopy

from fastapi import Header, HTTPException

from .Class import Profile
from .Use_cases import CreateProfile, EditField, GetPublicProfile, PublishProfile


class DevProfileRepository:
    """Kho tạm trong bộ nhớ, CHỈ để phát triển. Sẽ thay bằng PostgreSQL."""

    def __init__(self) -> None:
        self._items: dict[str, Profile] = {}

    def get(self, profile_id: str) -> Profile | None:
        item = self._items.get(profile_id)
        return None if item is None else deepcopy(item)

    def save(self, profile: Profile) -> None:
        self._items[profile.id] = deepcopy(profile)


profiles = DevProfileRepository()


def current_user_id(x_user_id: str | None = Header(default=None)) -> str:
    """Tạm: lấy người gọi từ header. Sẽ thay bằng đăng nhập thật."""
    if not x_user_id:
        raise HTTPException(status_code=401, detail="Chưa đăng nhập.")
    return x_user_id


def publish_profile_use_case() -> PublishProfile:
    return PublishProfile(profiles)


def _seed_dev_data() -> None:
    p = Profile(id="demo", owner_id="dev-user")
    p.edit_field("name", "Trần Minh Anh")
    p.edit_field("role", "Nhà sáng lập")
    p.edit_field("contact", "0900000000")
    profiles.save(p)


_seed_dev_data()


def create_profile_use_case() -> CreateProfile:
    return CreateProfile(profiles)


def edit_field_use_case() -> EditField:
    return EditField(profiles)


def get_by_share_id(self, share_id: str) -> Profile | None:
    for item in self._items.values():
        if item.publication and item.publication.share_id == share_id:
            return deepcopy(item)
    return None


def get_public_profile_use_case() -> GetPublicProfile:
    return GetPublicProfile(profiles)
from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum
import unicodedata

class TrustTier(StrEnum):
    """
    Class phân loại Tier
    """
    SELF_DECLARED = "self_declared"
    DOCUMENTED = "documented"
    VERIFIED = "verified"


def canon(value: str | None) -> str:
    """
    Chuẩn hóa chữ VIỆT để so sánh
    """
    text = unicodedata.normalize("NFC", str(value or ""))
    lines = (" ".join(line.split()) for line in text.splitlines())
    return "\n".join(line for line in lines if line)


class DomainError(Exception):
    pass

@dataclass(frozen=True)
class Verification:
    """
    Log xác nhận các Field đã được Verified
    Trả lời cho câu hỏi thông tin đúng nhưng ai xác nhận vào thời gian nào
    """
    field_key: str
    value: str
    verifier_id: str
    verifier_name: str
    at: datetime

    def __post_init__(self) -> None:
        value = canon(self.value)
        if not self.field_key:
            raise DomainError("Thiếu trường cần xác nhận.")
        if not value:
            raise DomainError("Không thể xác nhận nội dung rỗng.")
        if not self.verifier_id or not self.verifier_name:
            raise DomainError("Thiếu thông tin tổ chức xác nhận.")
        if self.at.tzinfo is None:
            raise DomainError("Thời điểm xác nhận phải có múi giờ.")
        object.__setattr__(self, "value", value)

    def covers(self, value: str | None) -> bool:
        return self.value == canon(value)



@dataclass(frozen=True)
class ProfileField:
    """
    Mỗi trường thông tin đều phải trả lời đầy đủ:
    1. Mức độ tin cậy là gì
    2. Thông tin xác nhận như nào
    """
    key: str
    value: str = ""
    source_ids: tuple[str, ...] = ()
    verification: Verification | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "value", canon(self.value))
        object.__setattr__(self, "source_ids", tuple(self.source_ids))
        if self.verification and not self.verification.covers(self.value):
            object.__setattr__(self, "verification", None)

    @property
    def tier(self) -> TrustTier:
        if self.verification:
            return TrustTier.VERIFIED
        if self.source_ids:
            return TrustTier.DOCUMENTED
        return TrustTier.SELF_DECLARED

    @property
    def is_empty(self) -> bool:
        return self.value == ""

    def with_value(self, value: str) -> "ProfileField":
        return replace(self, value=value)

    def with_sources(self, source_ids: tuple[str, ...]) -> "ProfileField":
        return replace(self, source_ids=source_ids)

    def with_verification(self, verification: Verification) -> "ProfileField":
        if verification.field_key != self.key:
            raise DomainError("Lời xác nhận thuộc về trường khác.")
        if not verification.covers(self.value):
            raise DomainError("Nội dung đã thay đổi, không thể xác nhận bản cũ.")
        return replace(self, verification=verification)



FIELD_KEYS = (
    "name", "role", "company", "bio", "skills",
    "experience", "projects", "goals", "contact",
)

VERIFIABLE_KEYS = frozenset({"role", "company", "experience", "projects", "skills"})

@dataclass(frozen=True)
class PublishedField:
    key: str
    value: str
    tier: TrustTier
    verified_by: str | None
    verified_at: datetime | None


@dataclass(frozen=True)
class Publication:
    share_id: str
    published_at: datetime
    fields: tuple[PublishedField, ...]


class Profile:
    def __init__(
        self,
        id: str,
        owner_id: str,
        fields: dict[str, ProfileField] | None = None, # Lưu Key: Value cho từng trường thông tin 
        revision: int = 0, # Phiên bản
        publication: Publication | None = None, 
    ) -> None:
        
        if not id or not owner_id:
            raise DomainError("Hồ sơ cần có id và chủ sở hữu.")
        
        self.id = id
        self.owner_id = owner_id
        self.revision = revision
        self._publication = publication
        given = fields or {}
        self._fields = {k: given.get(k, ProfileField(key=k)) for k in FIELD_KEYS}

    def field(self, key: str) -> ProfileField:
        """
        Trích xuất một Field thông tin
        """
        try:
            return self._fields[key]
        except KeyError:
            raise DomainError(f"Trường không tồn tại: {key}") from None

    def edit_field(self, key: str, value: str) -> None:
        """
        Edit một Field thông tin
        """
        self._fields[key] = self.field(key).with_value(value)
        self.revision += 1

    def set_sources(self, key: str, source_ids: tuple[str, ...]) -> None:
        """
        Thêm nguồn tài liệu cho Profile
        """
        self._fields[key] = self.field(key).with_sources(source_ids)
        self.revision += 1

    def verify_field(self, key: str, verification: Verification) -> None:
        """
        
        """
        if key not in VERIFIABLE_KEYS:
            raise DomainError(f'Trường "{key}" không thuộc loại được xác nhận.')
        
        self._fields[key] = self.field(key).with_verification(verification)
        self.revision += 1

    @property
    def is_published(self) -> bool:
        return self._publication is not None

    @property
    def publication(self) -> Publication | None:
        return self._publication

    def publish(self, share_id: str, public_keys: list[str], now: datetime) -> None:
        if not share_id:
            raise DomainError("Thiếu mã chia sẻ.")
        
        if now.tzinfo is None:
            raise DomainError("Thời điểm công bố phải có múi giờ.")
        
        if self.field("name").is_empty:
            raise DomainError("Cần có họ tên trước khi công bố.")

        keys = dict.fromkeys(["name", *public_keys])
        picked = [self.field(k) for k in keys]

        self._publication = Publication(
            share_id=share_id,
            published_at=now,
            fields=tuple(
                PublishedField(
                    key=f.key,
                    value=f.value,
                    tier=f.tier,
                    verified_by=f.verification.verifier_name if f.verification else None,
                    verified_at=f.verification.at if f.verification else None,
                )
                for f in picked
                if not f.is_empty
            ),
        )
        self.revision += 1

    def revoke(self) -> None:
        if self._publication is None:
            return
        self._publication = None
        self.revision += 1

    
class Organization:
    """
    Đối tượng phân quyền.
    Tạo ra các tín nhiệm cho các CV
    """
    def __init__(
        self,
        id: str,
        name: str,
        admin_ids: list[str] | None = None,
        member_ids: list[str] | None = None,
    ) -> None:
        if not id or not name.strip():
            raise DomainError("Tổ chức cần có id và tên.")
        self.id = id
        self.name = name.strip()
        self._admin_ids = set(admin_ids or [])
        self._member_ids = set(member_ids or [])

    def has_member(self, profile_id: str) -> bool:
        """
        Kiểm tra có thuộc CTY không
        """
        return profile_id in self._member_ids

    def add_member(self, profile_id: str) -> None:
        """
        """
        self._member_ids.add(profile_id)

    def verify(
        self,
        admin_id: str,
        profile: Profile,
        field_key: str,
        seen_value: str,
        now: datetime,
    ) -> None:
        if admin_id not in self._admin_ids:
            raise DomainError("Bạn không phải quản trị của tổ chức này.")
        
        if not self.has_member(profile.id):
            raise DomainError("Hồ sơ này không thuộc tổ chức.")
        
        profile.verify_field(
            field_key,
            Verification(
                field_key=field_key,
                value=seen_value,
                verifier_id=self.id,
                verifier_name=self.name,
                at=now,
            ),
        )
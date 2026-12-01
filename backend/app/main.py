from datetime import datetime

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from . import settings
from .auth import AuthError, TokenService
from .Repository import RevisionConflict
from .Class import FIELD_KEYS, VERIFIABLE_KEYS, DomainError, Profile
from .documents import MAX_BYTES
from .extraction import ExtractProfileFromDocument
from .qa import AskAboutProfile, LlmUnavailable
from .container import (
    ask_use_case,
    create_profile_use_case,
    current_user_id,
    edit_field_use_case,
    import_use_case,
    get_own_profile_use_case,
    get_public_profile_use_case,
    join_organization_use_case,
    list_my_organizations_use_case,
    login_use_case,
    my_profile_use_case,
    organization_members_use_case,
    publish_profile_use_case,
    register_use_case,
    review_member_use_case,
    set_sharing_use_case,
    token_service,
    verify_field_use_case,
)
from .Use_cases import (
    CreateProfile,
    EditField,
    FieldConflict,
    GetOrCreateMyProfile,
    GetOrganizationMembers,
    GetOwnProfile,
    GetPublicProfile,
    JoinOrganization,
    ListMyOrganizations,
    LoginUser,
    NotFoundError,
    PublishProfile,
    RegisterUser,
    ReviewMember,
    SetSharing,
    TooManyAttempts,
    VerifyField,
)


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(DomainError)
    async def domain_error_handler(request: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.exception_handler(AuthError)
    async def auth_error_handler(request: Request, exc: AuthError) -> JSONResponse:
        return JSONResponse(status_code=401, content={"detail": str(exc)})

    @app.exception_handler(TooManyAttempts)
    async def too_many_handler(request: Request, exc: TooManyAttempts) -> JSONResponse:
        return JSONResponse(status_code=429, content={"detail": str(exc)})

    @app.exception_handler(FieldConflict)
    async def field_conflict_handler(request: Request, exc: FieldConflict) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(RevisionConflict)
    async def revision_conflict_handler(request: Request, exc: RevisionConflict) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(LlmUnavailable)
    async def llm_unavailable_handler(request: Request, exc: LlmUnavailable) -> JSONResponse:
        return JSONResponse(status_code=503, content={"detail": "Tính năng AI đang tạm nghỉ, vui lòng thử lại sau."})

    @app.exception_handler(NotFoundError)
    async def not_found_handler(request: Request, exc: NotFoundError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})


app = FastAPI(title="Danhfolio")
register_error_handlers(app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins(),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


class PublishRequest(BaseModel):
    public_keys: list[str] = []


class PublishResponse(BaseModel):
    share_id: str


@app.post("/profiles/{profile_id}/publish")
def publish_profile(
    profile_id: str,
    body: PublishRequest,
    user_id: str = Depends(current_user_id),
    use_case: PublishProfile = Depends(publish_profile_use_case),
) -> PublishResponse:
    
    share_id = use_case.execute(profile_id, user_id, body.public_keys)
    return PublishResponse(share_id=share_id)


class CreateProfileRequest(BaseModel):
    name: str = ""


class CreateProfileResponse(BaseModel):
    id: str


@app.post("/profiles", status_code=201)
def create_profile(
    body: CreateProfileRequest,
    user_id: str = Depends(current_user_id),
    use_case: CreateProfile = Depends(create_profile_use_case),
) -> CreateProfileResponse:
    
    return CreateProfileResponse(id=use_case.execute(user_id, body.name))


class EditFieldRequest(BaseModel):
    value: str
    base_value: str | None = None  # nội dung đã thấy trước khi sửa; lệch với bản đang lưu thì trả 409
    summary: str | None = None  # None: giữ nguyên (tự rơi nếu nội dung đổi); "": xóa; có chữ: đặt tóm tắt


class FieldResponse(BaseModel):
    key: str
    value: str
    tier: str
    summary: str | None


@app.patch("/profiles/{profile_id}/fields/{field_key}")
def edit_field(
    profile_id: str,
    field_key: str,
    body: EditFieldRequest,
    user_id: str = Depends(current_user_id),
    use_case: EditField = Depends(edit_field_use_case),
) -> FieldResponse:
    f = use_case.execute(profile_id, user_id, field_key, body.value, body.base_value, body.summary)
    return FieldResponse(key=f.key, value=f.value, tier=f.tier.value, summary=f.summary.text if f.summary else None)


class PublicFieldResponse(BaseModel):
    key: str
    value: str
    tier: str
    verified_by: str | None
    verified_at: datetime | None
    summary: str | None


class PublicProfileResponse(BaseModel):
    published_at: datetime
    fields: list[PublicFieldResponse]


@app.get("/public/{share_id}")
def get_public_profile(
    share_id: str,
    use_case: GetPublicProfile = Depends(get_public_profile_use_case),
) -> PublicProfileResponse:
    
    pub = use_case.execute(share_id)
    
    return PublicProfileResponse(
        published_at=pub.published_at,
        fields=[
            PublicFieldResponse(
                key=f.key,
                value=f.value,
                tier=f.tier.value,
                verified_by=f.verified_by,
                verified_at=f.verified_at,
                summary=f.summary,
            )
            for f in pub.fields
        ],
    )


class AskRequest(BaseModel):
    question: str


class AskPoint(BaseModel):
    text: str
    source_id: str
    tier: str
    verified_by: str | None


class AskSource(BaseModel):
    id: str
    key: str
    label: str
    value: str
    tier: str
    verified_by: str | None
    verified_at: datetime | None


class AskResponse(BaseModel):
    mode: str  # llm | fallback | none
    message: str | None
    points: list[AskPoint]
    sources: list[AskSource]


@app.post("/public/{share_id}/ask")
def ask_about_profile(
    share_id: str,
    body: AskRequest,
    request: Request,
    use_case: AskAboutProfile = Depends(ask_use_case),
) -> AskResponse:
    # Chỉ tin địa chỉ kết nối trực tiếp: X-Forwarded-For do người gọi tự điền được. Sau reverse proxy cần cấu hình riêng.
    client_key = request.client.host if request.client else "unknown"
    a = use_case.execute(share_id, body.question, client_key)
    return AskResponse(
        mode=a.mode,
        message=a.message,
        points=[AskPoint(text=p.text, source_id=p.source_id, tier=p.tier, verified_by=p.verified_by) for p in a.points],
        sources=[
            AskSource(
                id=s.id, key=s.key, label=s.label, value=s.value, tier=s.tier,
                verified_by=s.verified_by, verified_at=s.verified_at,
            )
            for s in a.sources
        ],
    )


class ProposalResponse(BaseModel):
    key: str
    label: str
    value: str
    summary: str | None
    current: str
    current_tier: str


class ImportResponse(BaseModel):
    truncated: bool
    proposals: list[ProposalResponse]


@app.post("/me/profile/import")
def import_from_document(
    request: Request,
    file: UploadFile = File(...),
    consent: bool = Form(False),
    user_id: str = Depends(current_user_id),
    use_case: ExtractProfileFromDocument = Depends(import_use_case),
) -> ImportResponse:
    """Đọc tài liệu và ĐỀ XUẤT nội dung cho các trường. Không ghi gì vào hồ sơ."""
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > MAX_BYTES + 200_000:
        raise HTTPException(status_code=413, detail="Tệp quá lớn.")
    data = file.file.read(MAX_BYTES + 1)
    result = use_case.execute(user_id, data, consent)
    return ImportResponse(
        truncated=result.truncated,
        proposals=[
            ProposalResponse(
                key=p.key, label=p.label, value=p.value, summary=p.summary, current=p.current, current_tier=p.current_tier
            )
            for p in result.proposals
        ],
    )


class OwnFieldResponse(BaseModel):
    key: str
    value: str
    tier: str
    verified_by: str | None
    source_ids: list[str]
    summary: str | None


class OwnProfileResponse(BaseModel):
    id: str
    revision: int
    fields: list[OwnFieldResponse]
    share_id: str | None
    published_at: datetime | None
    sharing: bool
    published_keys: list[str]


def _own_field(f) -> OwnFieldResponse:
    return OwnFieldResponse(
        key=f.key,
        value=f.value,
        tier=f.tier.value,
        verified_by=f.verification.verifier_name if f.verification else None,
        source_ids=list(f.source_ids),
        summary=f.summary.text if f.summary else None,
    )


def _own_response(profile: Profile, keys=FIELD_KEYS) -> OwnProfileResponse:
    pub = profile.publication
    return OwnProfileResponse(
        id=profile.id,
        revision=profile.revision,
        fields=[_own_field(profile.field(k)) for k in keys],
        share_id=pub.share_id if pub else None,
        published_at=pub.published_at if pub else None,
        sharing=profile.is_sharing,
        published_keys=[f.key for f in pub.fields] if pub else [],
    )


@app.get("/me/profile")
def get_my_profile(
    user_id: str = Depends(current_user_id),
    use_case: GetOrCreateMyProfile = Depends(my_profile_use_case),
) -> OwnProfileResponse:
    return _own_response(use_case.execute(user_id))


@app.get("/profiles/{profile_id}")
def get_own_profile(
    profile_id: str,
    user_id: str = Depends(current_user_id),
    use_case: GetOwnProfile = Depends(get_own_profile_use_case),
) -> OwnProfileResponse:
    return _own_response(use_case.execute(profile_id, user_id))


class SharingRequest(BaseModel):
    enabled: bool


@app.put("/profiles/{profile_id}/sharing")
def set_sharing(
    profile_id: str,
    body: SharingRequest,
    user_id: str = Depends(current_user_id),
    use_case: SetSharing = Depends(set_sharing_use_case),
) -> OwnProfileResponse:
    return _own_response(use_case.execute(profile_id, user_id, body.enabled))


# ---- tổ chức ----------------------------------------------------------


class JoinRequest(BaseModel):
    profile_id: str
    invite_code: str


class JoinResponse(BaseModel):
    organization: str


@app.post("/organizations/join")
def join_organization(
    body: JoinRequest,
    user_id: str = Depends(current_user_id),
    use_case: JoinOrganization = Depends(join_organization_use_case),
) -> JoinResponse:
    return JoinResponse(organization=use_case.execute(user_id, body.profile_id, body.invite_code))


class OrganizationSummary(BaseModel):
    id: str
    name: str
    invite_code: str | None
    member_count: int
    pending_count: int


@app.get("/organizations/mine")
def my_organizations(
    user_id: str = Depends(current_user_id),
    use_case: ListMyOrganizations = Depends(list_my_organizations_use_case),
) -> list[OrganizationSummary]:
    return [
        OrganizationSummary(
            id=o.id,
            name=o.name,
            invite_code=o.invite_code,
            member_count=len(o.member_ids),
            pending_count=len(o.pending_ids),
        )
        for o in use_case.execute(user_id)
    ]


class PendingMember(BaseModel):
    id: str
    name: str


class MemberResponse(BaseModel):
    id: str
    name: str
    fields: list[OwnFieldResponse]


class MembersResponse(BaseModel):
    id: str
    name: str
    members: list[MemberResponse]
    pending: list[PendingMember]


@app.get("/organizations/{org_id}/members")
def organization_members(
    org_id: str,
    user_id: str = Depends(current_user_id),
    use_case: GetOrganizationMembers = Depends(organization_members_use_case),
) -> MembersResponse:
    org, members, pending = use_case.execute(org_id, user_id)
    verifiable = [k for k in FIELD_KEYS if k in VERIFIABLE_KEYS]
    return MembersResponse(
        id=org.id,
        name=org.name,
        members=[
            MemberResponse(
                id=p.id,
                name=p.field("name").value,
                fields=[_own_field(p.field(k)) for k in verifiable],
            )
            for p in members
        ],
        pending=[PendingMember(id=p.id, name=p.field("name").value) for p in pending],
    )


class ReviewRequest(BaseModel):
    approve: bool


@app.post("/organizations/{org_id}/members/{profile_id}/review", status_code=204)
def review_member(
    org_id: str,
    profile_id: str,
    body: ReviewRequest,
    user_id: str = Depends(current_user_id),
    use_case: ReviewMember = Depends(review_member_use_case),
) -> None:
    use_case.execute(org_id, user_id, profile_id, body.approve)


class VerifyRequest(BaseModel):
    field_key: str
    seen_value: str


@app.post("/organizations/{org_id}/members/{profile_id}/verifications", status_code=204)
def verify_member_field(
    org_id: str,
    profile_id: str,
    body: VerifyRequest,
    user_id: str = Depends(current_user_id),
    use_case: VerifyField = Depends(verify_field_use_case),
) -> None:
    use_case.execute(org_id, user_id, profile_id, body.field_key, body.seen_value)


# ---- tài khoản --------------------------------------------------------


class Credentials(BaseModel):
    username: str
    password: str


class SessionResponse(BaseModel):
    token: str
    username: str


@app.post("/auth/register", status_code=201)
def register(
    body: Credentials,
    use_case: RegisterUser = Depends(register_use_case),
    tokens: TokenService = Depends(token_service),
) -> SessionResponse:
    user = use_case.execute(body.username, body.password)
    return SessionResponse(token=tokens.issue(user.id), username=user.username)


@app.post("/auth/login")
def login(
    body: Credentials,
    use_case: LoginUser = Depends(login_use_case),
    tokens: TokenService = Depends(token_service),
) -> SessionResponse:
    user = use_case.execute(body.username, body.password)
    return SessionResponse(token=tokens.issue(user.id), username=user.username)

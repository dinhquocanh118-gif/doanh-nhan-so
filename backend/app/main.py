from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from .Class import DomainError
from .container import create_profile_use_case, current_user_id, edit_field_use_case, get_public_profile_use_case, publish_profile_use_case
from .Use_cases import CreateProfile, EditField, GetPublicProfile, NotFoundError, PublishProfile


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(DomainError)
    async def domain_error_handler(request: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.exception_handler(NotFoundError)
    async def not_found_handler(request: Request, exc: NotFoundError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})


app = FastAPI(title="Danhfolio")
register_error_handlers(app)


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


class FieldResponse(BaseModel):
    key: str
    value: str
    tier: str


@app.patch("/profiles/{profile_id}/fields/{field_key}")
def edit_field(
    profile_id: str,
    field_key: str,
    body: EditFieldRequest,
    user_id: str = Depends(current_user_id),
    use_case: EditField = Depends(edit_field_use_case),
) -> FieldResponse:
    f = use_case.execute(profile_id, user_id, field_key, body.value)
    return FieldResponse(key=f.key, value=f.value, tier=f.tier.value)


class PublicFieldResponse(BaseModel):
    key: str
    value: str
    tier: str
    verified_by: str | None
    verified_at: datetime | None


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
            )
            for f in pub.fields
        ],
    )
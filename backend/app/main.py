from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from .Class import DomainError
from .container import create_profile_use_case, current_user_id, publish_profile_use_case
from .Use_cases import CreateProfile, NotFoundError, PublishProfile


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
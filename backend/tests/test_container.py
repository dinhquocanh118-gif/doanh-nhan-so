import pytest

pytest.importorskip("httpx")

try:
    from app.container import DevProfileRepository, current_user_id
except ImportError:
    pytest.skip("chưa cài container (bước 9c)", allow_module_level=True)

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.Class import Profile


def test_kho_dev_get_khong_co_tra_ve_none():
    assert DevProfileRepository().get("zzz") is None


def test_kho_dev_tra_ban_sao_sua_ban_sao_khong_dong_den_kho_neu_chua_save():
    repo = DevProfileRepository()
    p = Profile(id="p1", owner_id="u1")
    p.edit_field("name", "Trần Minh Anh")
    repo.save(p)

    p.edit_field("name", "Đã sửa sau khi lưu")  # sửa bản gốc, chưa save
    assert repo.get("p1").field("name").value == "Trần Minh Anh"

    a = repo.get("p1")
    a.edit_field("name", "Sửa bản lấy ra")
    assert repo.get("p1").field("name").value == "Trần Minh Anh"


def test_current_user_id_can_header():
    app = FastAPI()

    @app.get("/me")
    def me(user_id: str = Depends(current_user_id)):
        return {"user_id": user_id}

    client = TestClient(app)
    assert client.get("/me").status_code == 401
    r = client.get("/me", headers={"X-User-Id": "u1"})
    assert r.status_code == 200
    assert r.json() == {"user_id": "u1"}

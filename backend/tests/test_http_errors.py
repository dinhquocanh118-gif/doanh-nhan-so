import pytest

pytest.importorskip("httpx")  # cần cho TestClient: python -m pip install httpx

try:
    from app.main import register_error_handlers
except ImportError:
    pytest.skip("chưa cài register_error_handlers (bước 9b)", allow_module_level=True)

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.Class import DomainError
from app.Use_cases import NotFoundError


def make_client():
    app = FastAPI()
    register_error_handlers(app)

    @app.get("/domain")
    def domain():
        raise DomainError("Cần có họ tên trước khi công bố.")

    @app.get("/missing")
    def missing():
        raise NotFoundError("Không tìm thấy hồ sơ.")

    @app.get("/bug")
    def bug():
        raise RuntimeError("mat-khau-database-lo-ra")

    return TestClient(app, raise_server_exceptions=False)


def test_domain_error_thanh_422_kem_thong_bao():
    r = make_client().get("/domain")
    assert r.status_code == 422
    assert r.json() == {"detail": "Cần có họ tên trước khi công bố."}


def test_not_found_thanh_404():
    r = make_client().get("/missing")
    assert r.status_code == 404
    assert r.json() == {"detail": "Không tìm thấy hồ sơ."}


def test_loi_he_thong_la_500_va_khong_lo_chi_tiet():
    r = make_client().get("/bug")
    assert r.status_code == 500
    assert "mat-khau-database-lo-ra" not in r.text

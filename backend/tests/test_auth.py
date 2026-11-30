import time

import jwt
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app import container, settings
from app.accounts import (
    User,
    check_password_policy,
    hash_password,
    normalize_username,
    verify_password,
)
from app.auth import AuthError, TokenService
from app.Class import DomainError
from app.container import DevUserRepository
from app.main import app
from app.Use_cases import LoginThrottle, LoginUser, RegisterUser, TooManyAttempts

SECRET = "x" * 40


# ---- mật khẩu ---------------------------------------------------------


def test_bam_mat_khau_khong_chua_ban_ro_va_moi_lan_khac_nhau():
    a, b = hash_password("mat-khau-dai-du"), hash_password("mat-khau-dai-du")
    assert "mat-khau-dai-du" not in a
    assert a != b  # muối ngẫu nhiên
    assert verify_password("mat-khau-dai-du", a)
    assert not verify_password("sai-mat-khau", a)


def test_verify_khong_no_voi_du_lieu_rac():
    assert verify_password("x", "rac") is False
    assert verify_password("x", "bcrypt$1$2$3$aa$bb") is False


def test_chuan_hoa_ten_dang_nhap():
    assert normalize_username("  Minh.Anh_01 ") == "minh.anh_01"
    for bad in ["ab", "co dau cach", "tiếng-việt", "", None, "a" * 33]:
        with pytest.raises(DomainError):
            normalize_username(bad)


def test_chinh_sach_mat_khau():
    check_password_policy("12345678")
    for bad in ["1234567", "", None, "a" * 129]:
        with pytest.raises(DomainError):
            check_password_policy(bad)


# ---- token ------------------------------------------------------------


def test_token_phat_ra_kiem_tra_duoc():
    t = TokenService(SECRET)
    assert t.verify(t.issue("u1")) == "u1"


def test_token_sai_het_han_hoac_ky_bang_khoa_khac_bi_tu_choi():
    t = TokenService(SECRET)
    expired = jwt.encode({"sub": "u1", "exp": int(time.time()) - 5}, SECRET, algorithm="HS256")
    other = TokenService("y" * 40).issue("u1")
    no_sub = jwt.encode({"exp": int(time.time()) + 60}, SECRET, algorithm="HS256")
    unsigned = jwt.encode({"sub": "u1", "exp": int(time.time()) + 60}, key=None, algorithm="none")
    for bad in [expired, other, no_sub, unsigned, "rac"]:
        with pytest.raises(AuthError):
            t.verify(bad)


def test_khoa_bi_mat_qua_ngan_bi_tu_choi():
    with pytest.raises(ValueError):
        TokenService("ngan")


# ---- đăng ký / đăng nhập ----------------------------------------------


def test_dang_ky_luu_ban_bam_va_chan_trung_ten_khong_phan_biet_hoa_thuong():
    repo = DevUserRepository()
    use_case = RegisterUser(repo, new_id=lambda: "id-1")
    user = use_case.execute("Minh.Anh", "mat-khau-dai-du")
    assert user.id == "id-1" and user.username == "minh.anh"
    assert repo.get_by_username("minh.anh").password_hash != "mat-khau-dai-du"
    with pytest.raises(DomainError):
        use_case.execute("MINH.ANH", "mat-khau-khac-dai")


def test_ten_duoc_giu_cho_nhan_ma_co_dinh():
    repo = DevUserRepository()
    user = RegisterUser(repo, fixed_ids={"admin": "admin-user"}).execute("admin", "mat-khau-dai-du")
    assert user.id == "admin-user"


def make_login():
    repo = DevUserRepository()
    RegisterUser(repo).execute("minh", "mat-khau-dai-du")
    return LoginUser(repo, LoginThrottle(max_failures=3, window=60, clock=lambda: 0.0))


def test_dang_nhap_dung_va_sai_cung_mot_thong_bao():
    login = make_login()
    assert login.execute("MINH", "mat-khau-dai-du").username == "minh"
    messages = set()
    for name, pw in [("minh", "sai-mat-khau"), ("khong-co", "mat-khau-dai-du"), ("!!", "x")]:
        with pytest.raises(AuthError) as e:
            login.execute(name, pw)
        messages.add(str(e.value))
    assert messages == {"Sai tên đăng nhập hoặc mật khẩu."}  # không lộ tên nào tồn tại


def test_sai_nhieu_lan_bi_khoa_tam_ngay_ca_khi_nhap_dung():
    login = make_login()
    for _ in range(3):
        with pytest.raises(AuthError):
            login.execute("minh", "sai-mat-khau")
    with pytest.raises(TooManyAttempts):
        login.execute("minh", "mat-khau-dai-du")


def test_khoa_tam_het_han_va_dang_nhap_dung_xoa_bo_dem():
    now = [0.0]
    repo = DevUserRepository()
    RegisterUser(repo).execute("minh", "mat-khau-dai-du")
    login = LoginUser(repo, LoginThrottle(max_failures=2, window=60, clock=lambda: now[0]))
    for _ in range(2):
        with pytest.raises(AuthError):
            login.execute("minh", "sai-mat-khau")
    now[0] = 61
    assert login.execute("minh", "mat-khau-dai-du")
    with pytest.raises(AuthError):  # bộ đếm đã được xóa nên chưa bị khóa
        login.execute("minh", "sai-mat-khau")


# ---- qua HTTP ---------------------------------------------------------


@pytest.fixture
def client(monkeypatch):
    repo = DevUserRepository()
    monkeypatch.setattr(container, "users", repo)
    monkeypatch.setattr(container, "_tokens", TokenService(SECRET))
    monkeypatch.setattr(container, "_login_throttle", LoginThrottle())
    monkeypatch.delenv("DANHFOLIO_DEV_AUTH", raising=False)  # kiểm tra chế độ thật
    return TestClient(app)


def test_dang_ky_roi_dung_token_goi_api(client):
    r = client.post("/auth/register", json={"username": "Minh", "password": "mat-khau-dai-du"})
    assert r.status_code == 201 and r.json()["username"] == "minh"
    token = r.json()["token"]
    me = client.get("/me/profile", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    again = client.get("/me/profile", headers={"Authorization": f"Bearer {token}"})
    assert again.json()["id"] == me.json()["id"]


def test_dang_nhap_qua_http_va_cac_loi(client):
    client.post("/auth/register", json={"username": "minh", "password": "mat-khau-dai-du"})
    ok = client.post("/auth/login", json={"username": "minh", "password": "mat-khau-dai-du"})
    assert ok.status_code == 200 and ok.json()["token"]
    bad = client.post("/auth/login", json={"username": "minh", "password": "sai-sai-sai"})
    assert bad.status_code == 401
    short = client.post("/auth/register", json={"username": "abc", "password": "123"})
    assert short.status_code == 422
    dup = client.post("/auth/register", json={"username": "minh", "password": "mat-khau-dai-du"})
    assert dup.status_code == 422


def test_sau_5_lan_sai_tra_429(client):
    client.post("/auth/register", json={"username": "minh", "password": "mat-khau-dai-du"})
    codes = [client.post("/auth/login", json={"username": "minh", "password": "sai-sai-sai"}).status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]


def test_khong_co_token_hoac_token_gia_la_401_va_header_gia_khong_con_tac_dung(client):
    assert client.get("/me/profile").status_code == 401
    assert client.get("/me/profile", headers={"Authorization": "Bearer rac"}).status_code == 401
    assert client.get("/me/profile", headers={"X-User-Id": "u1"}).status_code == 401


def test_mac_dinh_la_tat_dang_nhap_gia(monkeypatch):
    monkeypatch.delenv("DANHFOLIO_DEV_AUTH", raising=False)
    assert settings.dev_auth_enabled() is False


def test_phan_hoi_khong_lo_ban_bam(client):
    r = client.post("/auth/register", json={"username": "minh", "password": "mat-khau-dai-du"})
    assert "scrypt" not in r.text and "password" not in r.text

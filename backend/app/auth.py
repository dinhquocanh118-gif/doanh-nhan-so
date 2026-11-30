import time

import jwt


class AuthError(Exception):
    """Chưa đăng nhập, token sai/hết hạn, hoặc sai tên/mật khẩu."""


class TokenService:
    """Phát và kiểm tra phiên đăng nhập (JWT ký HS256 bằng khóa bí mật của máy chủ)."""

    def __init__(self, secret: str, ttl_seconds: int = 7 * 24 * 3600) -> None:
        if len(secret) < 32:
            raise ValueError("SECRET_KEY phải dài ít nhất 32 ký tự.")
        self._secret = secret
        self._ttl = ttl_seconds

    def issue(self, user_id: str) -> str:
        now = int(time.time())
        return jwt.encode({"sub": user_id, "iat": now, "exp": now + self._ttl}, self._secret, algorithm="HS256")

    def verify(self, token: str) -> str:
        try:
            claims = jwt.decode(token, self._secret, algorithms=["HS256"], options={"require": ["exp", "sub"]})
        except Exception as exc:  # noqa: BLE001 - mọi lỗi đều là "không xác thực được"
            raise AuthError("Phiên đăng nhập không hợp lệ.") from exc
        return claims["sub"]

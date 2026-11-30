"""Tài khoản đăng nhập bằng tên + mật khẩu. Mật khẩu KHÔNG BAO GIỜ được lưu nguyên văn, chỉ lưu bản băm."""
import hashlib
import hmac
import os
import re
from dataclasses import dataclass

from .Class import DomainError

_USERNAME = re.compile(r"^[a-z0-9._-]{3,32}$")
_N, _R, _P = 2**14, 8, 1  # chi phí scrypt (~16MB bộ nhớ mỗi lần băm)


def normalize_username(raw: str | None) -> str:
    name = (raw or "").strip().lower()
    if not _USERNAME.match(name):
        raise DomainError("Tên đăng nhập gồm 3 đến 32 ký tự: chữ không dấu, số, dấu . _ -")
    return name


def check_password_policy(password: str | None) -> None:
    if not password or len(password) < 8:
        raise DomainError("Mật khẩu cần ít nhất 8 ký tự.")
    if len(password) > 128:
        raise DomainError("Mật khẩu tối đa 128 ký tự.")


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, dklen=32)
    return f"scrypt${_N}${_R}${_P}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt, digest = stored.split("$")
        if scheme != "scrypt":
            return False
        candidate = hashlib.scrypt(
            password.encode(), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p), dklen=32
        )
        return hmac.compare_digest(candidate, bytes.fromhex(digest))
    except (ValueError, TypeError):
        return False


@dataclass(frozen=True)
class User:
    id: str
    username: str
    password_hash: str

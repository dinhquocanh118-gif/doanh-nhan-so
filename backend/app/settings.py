"""Cấu hình lấy từ biến môi trường (và tệp backend/.env nếu có, không commit)."""
import os
import secrets
from pathlib import Path

_ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


def _load_env_file() -> None:
    if not _ENV_FILE.exists():
        return
    for raw in _ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_env_file()


_EPHEMERAL_SECRET = secrets.token_urlsafe(48)


def secret_key() -> str:
    """Khóa ký phiên đăng nhập. Thiếu thì dùng khóa ngẫu nhiên tạm: khởi động lại là mọi người phải đăng nhập lại."""
    return os.environ.get("SECRET_KEY", "").strip() or _EPHEMERAL_SECRET


def admin_username() -> str | None:
    """Tên đăng nhập sẽ trở thành quản trị của tổ chức mẫu (chỉ để phát triển)."""
    return os.environ.get("ADMIN_USERNAME", "").strip().lower() or None


def database_url() -> str | None:
    """Chuỗi kết nối PostgreSQL. Thiếu thì dùng kho trong bộ nhớ (mất dữ liệu khi tắt)."""
    return os.environ.get("DATABASE_URL", "").strip() or None


def dev_auth_enabled() -> bool:
    """Đăng nhập giả bằng header X-User-Id. MẶC ĐỊNH TẮT, chỉ bật khi phát triển."""
    return os.environ.get("DANHFOLIO_DEV_AUTH", "").strip() == "1"


def llm_api_key() -> str | None:
    """Khóa LLM (OpenAI-compatible). Thiếu thì hỏi đáp chạy ở chế độ fallback, không gọi AI."""
    return os.environ.get("LLM_API_KEY", "").strip() or None


def llm_base_url() -> str:
    return os.environ.get("LLM_BASE_URL", "").strip() or "https://api.groq.com/openai/v1"


def llm_model() -> str:
    return os.environ.get("LLM_MODEL", "").strip() or "openai/gpt-oss-120b"


def cors_origins() -> list[str]:
    raw = os.environ.get("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    return [o.strip() for o in raw.split(",") if o.strip()]

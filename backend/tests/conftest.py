import os

# Các test dùng đăng nhập giả bằng header; mặc định thật sự là TẮT (xem test_auth.py).
os.environ.setdefault("DANHFOLIO_DEV_AUTH", "1")

# Test thường KHÔNG được chạm database thật: giữ chuỗi kết nối riêng cho test tích hợp
# (test_postgres.py), còn ứng dụng trong test dùng kho trong bộ nhớ.
from app import settings  # noqa: E402  (nạp backend/.env)

os.environ["TEST_DATABASE_URL"] = os.environ.get("DATABASE_URL", "")
os.environ["DATABASE_URL"] = ""
assert settings.database_url() is None

# Test thường KHÔNG được gọi LLM thật (tốn tiền, không tái lập). Khóa thật chỉ dùng khi chạy tay.
os.environ["LIVE_LLM_API_KEY"] = os.environ.get("LLM_API_KEY", "")
os.environ["LLM_API_KEY"] = ""
assert settings.llm_api_key() is None

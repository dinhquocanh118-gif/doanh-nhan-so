"""Hỏi đáp trên MỘT hồ sơ đã công khai (phạm vi A).

Quy tắc cốt lõi:
- Chỉ đọc bản chụp công khai, không bao giờ đọc bản nháp.
- Mỗi ý trong câu trả lời phải trích NGUYÊN VĂN một đoạn có thật trong mục nguồn; không có thì loại.
- Mức tin cậy và người xác nhận do HỆ THỐNG gắn từ dữ liệu, không tin lời mô hình.
- Không có khóa LLM, hết hạn mức hay mô hình lỗi: trả các mục liên quan nguyên văn (chế độ fallback).
"""
import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from .Class import DomainError, PublishedField, canon
from .ratelimit import SlidingWindowLimiter
from .Use_cases import GetPublicProfile, TooManyAttempts

MIN_QUESTION = 3
MAX_QUESTION = 300
MAX_POINT_TEXT = 600
MAX_QUOTE = 400
MAX_SOURCES = 4

LABELS = {  # khớp với nhãn trên giao diện
    "name": "Họ và tên", "role": "Chức danh", "company": "Doanh nghiệp", "bio": "Giới thiệu",
    "skills": "Năng lực", "experience": "Kinh nghiệm", "education": "Học vấn",
    "credentials": "Chứng chỉ và giải thưởng", "projects": "Dự án",
    "goals": "Nhu cầu hợp tác", "contact": "Liên hệ",
}

# Cách người xem hay gọi từng mục; chỉ dùng để chọn mục liên quan.
ALIASES = {
    "role": "chức vụ vị trí", "company": "công ty", "skills": "kỹ năng chuyên môn",
    "goals": "mục tiêu cần tìm kiếm", "contact": "số điện thoại email",
    "education": "bằng cấp trường đại học tốt nghiệp", "credentials": "chứng chỉ giải thưởng chứng nhận",
}

# Mục nào đáng tin hơn khi chọn nguồn (chỉ dùng để xếp hạng).
FIELD_WEIGHT = {
    "skills": 1.0, "projects": 0.9, "experience": 0.8, "goals": 0.8, "credentials": 0.7, "education": 0.6,
    "role": 0.6, "company": 0.5, "bio": 0.5, "contact": 0.3, "name": 0.2,
}

MODE_LLM = "llm"
MODE_FALLBACK = "fallback"
MODE_NONE = "none"


# ---- chuẩn hóa & chọn mục -----------------------------------------------


def fold(text: str) -> str:
    """Chữ thường, bỏ dấu tiếng Việt: dùng để so khớp lỏng khi CHỌN mục (không dùng để kiểm chứng trích dẫn)."""
    t = unicodedata.normalize("NFD", canon(text).lower().replace("đ", "d"))
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


_STOP = frozenset(
    "la co khong va cua nay anh chi ong ba nguoi nao gi the duoc nhung cho voi o ve bao nhieu hay da dang se ay do thi "
    "nhu tren trong ban toi minh khong biet noi cac mot nhung nao sao de vi".split()
)
_TOKEN = re.compile(r"\d+(?:[.,]\d+)*%?|[a-z0-9]+")


def terms(text: str) -> set[str]:
    """Cụm 1 và 2 âm tiết (bigram có trọng số cao hơn). Tiếng Việt có từ ghép nên không tách từ."""
    words = [w for w in _TOKEN.findall(fold(text)) if w not in _STOP]
    out = {w for w in words if len(w) > 1 or w.isdigit()}
    out |= {f"{a} {b}" for a, b in zip(words, words[1:])}
    return out


@dataclass(frozen=True)
class Source:
    id: str
    key: str
    label: str
    value: str
    tier: str
    verified_by: str | None
    verified_at: datetime | None


def select_sources(question: str, fields: list[PublishedField], k: int = MAX_SOURCES) -> list[Source]:
    """Chọn tối đa k mục liên quan nhất. Không mục nào khớp thì trả rỗng (để nói thật là không tìm thấy)."""
    q_terms = terms(question)
    scored: list[tuple[float, PublishedField]] = []
    for f in fields:
        if f.key == "name" or not f.value.strip():
            continue
        f_terms = terms(f.value) | terms(LABELS.get(f.key, "")) | terms(ALIASES.get(f.key, ""))
        hit = q_terms & f_terms
        if not hit:
            continue
        weight = sum(2.0 if " " in t else 1.0 for t in hit)
        scored.append((weight * FIELD_WEIGHT.get(f.key, 0.5), f))
    scored.sort(key=lambda x: -x[0])
    return [
        Source(f"M{i}", f.key, LABELS.get(f.key, f.key), f.value, f.tier.value, f.verified_by, f.verified_at)
        for i, (_, f) in enumerate(scored[:k], start=1)
    ]


# ---- cổng LLM -----------------------------------------------------------


class LlmUnavailable(Exception):
    """Không gọi được mô hình (thiếu khóa, hết hạn mức, lỗi mạng, trả về sai định dạng)."""


@dataclass(frozen=True)
class RawPoint:
    text: str
    source: str
    quote: str


class Answerer(Protocol):
    def generate(self, question: str, owner_name: str, sources: list[Source]) -> list[RawPoint]: ...


# ---- kết quả ------------------------------------------------------------


@dataclass(frozen=True)
class Point:
    text: str
    source_id: str
    tier: str  # do hệ thống gắn từ nguồn, không phải lời mô hình
    verified_by: str | None


@dataclass(frozen=True)
class Answer:
    mode: str  # llm | fallback | none
    message: str | None
    points: tuple[Point, ...]
    sources: tuple[Source, ...]


def _norm_quote(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def validate_points(raw: list[RawPoint], sources: list[Source]) -> list[Point]:
    """Giữ lại ý có nguồn thật và trích dẫn có thật trong nguồn đó; loại phần còn lại."""
    by_id = {s.id: s for s in sources}
    kept: list[Point] = []
    for p in raw:
        src = by_id.get(p.source.strip())
        text = canon(p.text)
        quote = _norm_quote(p.quote)
        if src is None or not text or len(text) > MAX_POINT_TEXT:
            continue
        if not quote or len(quote) > MAX_QUOTE or quote not in _norm_quote(src.value):
            continue
        kept.append(Point(text=text, source_id=src.id, tier=src.tier, verified_by=src.verified_by))
    return kept


# ---- use case -----------------------------------------------------------


class AskLimits:
    """Ba lớp chặn: theo IP (429), theo hồ sơ và toàn hệ thống (hết thì hạ xuống chế độ fallback, không báo lỗi)."""

    def __init__(
        self,
        per_ip: SlidingWindowLimiter | None = None,
        per_profile: SlidingWindowLimiter | None = None,
        global_: SlidingWindowLimiter | None = None,
    ) -> None:
        self.per_ip = per_ip or SlidingWindowLimiter(limit=10, window=600)
        self.per_profile = per_profile or SlidingWindowLimiter(limit=60, window=86_400)
        self.global_ = global_ or SlidingWindowLimiter(limit=500, window=86_400)


class AskAboutProfile:
    def __init__(
        self,
        public_profiles: GetPublicProfile,
        answerer: Answerer | None,
        limits: AskLimits | None = None,
    ) -> None:
        self._public = public_profiles
        self._answerer = answerer
        self._limits = limits or AskLimits()

    def execute(self, share_id: str, question: str, client_key: str) -> Answer:
        q = canon(question)
        if not (MIN_QUESTION <= len(q) <= MAX_QUESTION):
            raise DomainError(f"Câu hỏi phải dài từ {MIN_QUESTION} đến {MAX_QUESTION} ký tự.")
        if not self._limits.per_ip.allow(client_key):
            raise TooManyAttempts("Bạn hỏi quá nhanh, vui lòng thử lại sau ít phút.")

        pub = self._public.execute(share_id)  # NotFoundError nếu hồ sơ không còn công khai
        owner = next((f.value for f in pub.fields if f.key == "name"), "")
        sources = select_sources(q, list(pub.fields))
        if not sources:
            return Answer(MODE_NONE, "Hồ sơ này không nêu thông tin liên quan đến câu hỏi của bạn.", (), ())

        budget_ok = self._limits.per_profile.peek(share_id) and self._limits.global_.peek("all")
        if self._answerer is None or not budget_ok:
            return self._fallback(sources, "Trợ lý AI đang tạm nghỉ, đây là các mục liên quan trong hồ sơ.")

        self._limits.per_profile.spend(share_id)
        self._limits.global_.spend("all")
        try:
            raw = self._answerer.generate(q, owner, sources)
        except LlmUnavailable:
            return self._fallback(sources, "Trợ lý AI đang tạm nghỉ, đây là các mục liên quan trong hồ sơ.")

        points = validate_points(raw, sources)
        if not points:
            return Answer(MODE_NONE, "Hồ sơ này không nêu rõ thông tin đó. Bạn có thể xem các mục liên quan.", (), tuple(sources))
        used = {p.source_id for p in points}
        return Answer(MODE_LLM, None, tuple(points), tuple(s for s in sources if s.id in used))

    @staticmethod
    def _fallback(sources: list[Source], message: str) -> Answer:
        return Answer(MODE_FALLBACK, message, (), tuple(sources))

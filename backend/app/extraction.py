"""Nhập hồ sơ từ tài liệu: LLM CHỌN đoạn nguyên văn và viết tóm tắt; máy chủ lấy lại đoạn THẬT từ tài liệu.

Quy tắc cốt lõi:
- Nội dung đề xuất cho một trường chỉ gồm các đoạn có thật trong tài liệu (lấy lại từ tài liệu, không dùng chuỗi mô hình gõ).
  Nên mô hình không thể bịa nội dung, chỉ có thể chọn sai chỗ, và người dùng sẽ xem trước khi nhận.
- Tóm tắt phải qua luật của `Summary` (con số phải có trong nội dung). Tóm tắt hỏng thì bỏ, vẫn giữ nội dung nguyên văn.
- Máy chủ KHÔNG ghi gì vào hồ sơ: chỉ trả đề xuất. Mọi thứ nhận được đều là Tự khai.
"""
import re
from dataclasses import dataclass, replace
from typing import Protocol

from .Class import FIELD_KEYS, SUMMARIZABLE_KEYS, SUMMARY_MIN_VALUE, DomainError, Summary, canon
from .documents import extract_text
from .qa import LABELS, LlmUnavailable, fold
from .ratelimit import SlidingWindowLimiter
from .Repository import ProfileRepository
from .Use_cases import GetOrCreateMyProfile, TooManyAttempts

# `bio` để người dùng tự viết: giới thiệu cần giọng của chính họ.
EXTRACTABLE_KEYS = tuple(k for k in FIELD_KEYS if k != "bio")
MAX_QUOTES_PER_FIELD = 12
MAX_QUOTE = 600
MAX_VALUE = 3000


@dataclass(frozen=True)
class RawProposal:
    field: str
    quotes: tuple[str, ...]
    summary: str | None


class FieldExtractor(Protocol):
    def extract(self, document_text: str) -> list[RawProposal]: ...


@dataclass(frozen=True)
class Proposal:
    key: str
    label: str
    value: str  # các đoạn thật trong tài liệu, nối bằng xuống dòng
    summary: str | None
    current: str
    current_tier: str


@dataclass(frozen=True)
class ImportResult:
    proposals: tuple[Proposal, ...]
    truncated: bool


# ---- định vị đoạn trích trong tài liệu -----------------------------------------


def _collapse(text: str) -> tuple[str, list[int]]:
    """Hạ chữ thường, gộp mọi khoảng trắng thành một dấu cách; nhớ vị trí gốc của từng ký tự."""
    out: list[str] = []
    idx: list[int] = []
    prev_space = True
    for i, ch in enumerate(text):
        if ch.isspace():
            if not prev_space:
                out.append(" ")
                idx.append(i)
            prev_space = True
            continue
        prev_space = False
        for c in ch.lower():
            out.append(c)
            idx.append(i)
    return "".join(out), idx


def locate(document: str, quote: str, _cache: dict | None = None) -> str | None:
    """Tìm đoạn mô hình trích trong tài liệu (không phân biệt hoa thường, dòng, khoảng trắng).
    Trả về đoạn NGUYÊN BẢN trong tài liệu, hoặc None nếu không có thật."""
    needle, _ = _collapse(canon(quote))
    needle = needle.strip()
    if len(needle) < 3:
        return None
    hay, idx = _collapse(document)
    pos = hay.find(needle)
    if pos < 0:
        return None
    return document[idx[pos] : idx[pos + len(needle) - 1] + 1]


_JOINERS = (" – ", " — ", " | ", " • ")
MIN_PIECE = 25  # mảnh quá ngắn (vd. "Kiến trúc sư hệ thống") dễ trùng chỗ khác trong tài liệu nên không nhận


def locate_spans(document: str, quote: str) -> list[str]:
    """Đoạn trích có thật thì trả về đúng đoạn đó. Không có thật nhưng là các đoạn rời bị mô hình ghép bằng dấu
    nối (thường gặp khi tài liệu là bảng), thì tách ra và nhận từng mảnh CÓ THẬT, đủ dài."""
    whole = locate(document, quote)
    if whole:
        return [whole]
    for sep in _JOINERS:
        if sep in quote:
            pieces = [locate(document, part) for part in quote.split(sep) if len(part.strip()) >= MIN_PIECE]
            return [p for p in pieces if p]
    return []


MIN_OVERLAP = 0.5
_WORD = re.compile(r"[a-z]{3,}")


def _words(text: str) -> set[str]:
    return set(_WORD.findall(fold(text)))


def about(summary: str, value: str) -> bool:
    """Tóm tắt phải nói về chính nội dung này: ít nhất một nửa từ khóa của nó có trong nội dung.
    Chặn trường hợp mô hình đem tóm tắt của trường khác hoặc của cả tài liệu gắn vào đây."""
    s = _words(summary)
    return not s or len(s & _words(value)) / len(s) >= MIN_OVERLAP


def build_proposals(document: str, raw: list[RawProposal], profile_fields: dict) -> list[Proposal]:
    seen: set[str] = set()
    result: dict[str, Proposal] = {}
    for item in raw:
        key = item.field
        if key not in EXTRACTABLE_KEYS or key in seen:
            continue
        spans: list[str] = []
        for quote in item.quotes[:MAX_QUOTES_PER_FIELD]:
            if len(quote) > MAX_QUOTE * 2:
                continue
            for real in locate_spans(document, quote):
                if len(real) <= MAX_QUOTE and real not in spans and not any(real in s for s in spans):
                    spans = [s for s in spans if s not in real] + [real]
        value = canon("\n".join(spans))[:MAX_VALUE]
        if not value:
            continue
        seen.add(key)
        summary = None
        if key in SUMMARIZABLE_KEYS and len(value) > SUMMARY_MIN_VALUE and item.summary:
            try:
                summary = Summary(item.summary, value).text
            except DomainError:
                summary = None  # tóm tắt hỏng: bỏ, vẫn giữ nội dung nguyên văn
            if summary and not about(summary, value):
                summary = None
        cur = profile_fields[key]
        result[key] = Proposal(key, LABELS[key], value, summary, cur.value, cur.tier.value)
    # Cùng một lời tóm tắt gắn cho nhiều trường nghĩa là mô hình đang tóm tắt sai phạm vi: bỏ tất cả.
    counts: dict[str, int] = {}
    for p in result.values():
        if p.summary:
            counts[p.summary.casefold()] = counts.get(p.summary.casefold(), 0) + 1
    for key, p in list(result.items()):
        if p.summary and counts[p.summary.casefold()] > 1:
            result[key] = replace(p, summary=None)
    return [result[k] for k in EXTRACTABLE_KEYS if k in result]


# ---- use case ---------------------------------------------------------------------


class ImportLimits:
    def __init__(self, per_user: SlidingWindowLimiter | None = None, global_: SlidingWindowLimiter | None = None) -> None:
        self.per_user = per_user or SlidingWindowLimiter(limit=5, window=86_400)
        self.global_ = global_ or SlidingWindowLimiter(limit=200, window=86_400)


class ExtractProfileFromDocument:
    def __init__(
        self,
        profiles: ProfileRepository,
        extractor: FieldExtractor | None,
        limits: ImportLimits | None = None,
    ) -> None:
        self._my_profile = GetOrCreateMyProfile(profiles)  # người dùng mới có thể chưa mở trang Hồ sơ lần nào
        self._extractor = extractor
        self._limits = limits or ImportLimits()

    def execute(self, owner_id: str, data: bytes, consented: bool) -> ImportResult:
        if not consented:
            raise DomainError("Bạn cần đồng ý để tài liệu được gửi cho nhà cung cấp AI xử lý.")
        if self._extractor is None:
            raise LlmUnavailable("Tính năng đọc tài liệu chưa được bật.")

        doc = extract_text(data)  # kiểm tra tệp trước khi tốn hạn mức hay tạo hồ sơ
        profile = self._my_profile.execute(owner_id)
        if not self._limits.per_user.allow(owner_id):
            raise TooManyAttempts("Bạn đã dùng hết số lần nhập từ tài liệu hôm nay.")
        if not self._limits.global_.allow("all"):
            raise TooManyAttempts("Hệ thống đã hết lượt đọc tài liệu hôm nay, vui lòng thử lại ngày mai.")

        raw = self._extractor.extract(doc.text)
        proposals = build_proposals(doc.text, raw, profile.fields)
        return ImportResult(tuple(proposals), doc.truncated)

"""Kiểm tra tệp tải lên và tách chữ (PDF có chữ, DOCX). Không lưu gì, không thực thi gì: chỉ đọc trong bộ nhớ.

Không hỗ trợ: PDF scan (ảnh, cần OCR), DOC cũ, PDF có mật khẩu.
"""
import io
import zipfile
from dataclasses import dataclass

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from .Class import DomainError, canon

MAX_BYTES = 5 * 1024 * 1024
MAX_PAGES = 20
MIN_TEXT = 200  # ít hơn thì coi là bản scan hoặc tệp trống
MAX_TEXT = 12_000  # vừa với hạn mức token của nhà cung cấp LLM
MAX_UNZIPPED = 30 * 1024 * 1024  # chống "bom nén" trong DOCX


class DocumentError(DomainError):
    """Tệp không dùng được (sai loại, quá lớn, scan...). Thông điệp hiển thị thẳng cho người dùng."""


@dataclass(frozen=True)
class ExtractedText:
    text: str
    truncated: bool
    kind: str  # pdf | docx


def detect_kind(data: bytes) -> str:
    """Nhận loại tệp theo NỘI DUNG, không tin đuôi tên."""
    if data.startswith(b"%PDF-"):
        return "pdf"
    if data.startswith(b"PK\x03\x04"):
        return "docx"
    raise DocumentError("Chỉ hỗ trợ tệp PDF hoặc DOCX.")


def _pdf_text(data: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise DocumentError("Tệp PDF có mật khẩu, hãy gỡ mật khẩu rồi tải lại.")
        if len(reader.pages) > MAX_PAGES:
            raise DocumentError(f"Tệp quá dài (tối đa {MAX_PAGES} trang).")
        return "\n".join((page.extract_text() or "") for page in reader.pages)
    except DocumentError:
        raise
    except (PyPdfError, ValueError, KeyError, RecursionError, OSError):
        raise DocumentError("Không đọc được tệp PDF (có thể bị hỏng).") from None


def _docx_text(data: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if "word/document.xml" not in z.namelist():
                raise DocumentError("Chỉ hỗ trợ tệp PDF hoặc DOCX.")
            if sum(i.file_size for i in z.infolist()) > MAX_UNZIPPED:
                raise DocumentError("Tệp DOCX quá lớn sau khi giải nén.")
        from docx import Document  # nạp muộn: chỉ khi có tệp DOCX

        doc = Document(io.BytesIO(data))
        parts = [p.text for p in doc.paragraphs]
        for table in doc.tables:
            for row in table.rows:
                parts.extend(cell.text for cell in row.cells)
        return "\n".join(parts)
    except DocumentError:
        raise
    except (zipfile.BadZipFile, KeyError, ValueError, OSError, RecursionError):
        raise DocumentError("Không đọc được tệp DOCX (có thể bị hỏng).") from None
    except Exception:  # python-docx ném nhiều kiểu lỗi cho tệp hỏng
        raise DocumentError("Không đọc được tệp DOCX (có thể bị hỏng).") from None


def extract_text(data: bytes) -> ExtractedText:
    if not data:
        raise DocumentError("Tệp trống.")
    if len(data) > MAX_BYTES:
        raise DocumentError(f"Tệp quá lớn (tối đa {MAX_BYTES // (1024 * 1024)} MB).")
    kind = detect_kind(data)
    raw = _pdf_text(data) if kind == "pdf" else _docx_text(data)
    text = canon(raw.replace("\x00", ""))
    if len(text) < MIN_TEXT:
        raise DocumentError("Tệp có quá ít chữ, có thể là bản scan. Hiện chưa hỗ trợ ảnh scan, hãy dùng tệp có chữ.")
    if len(text) <= MAX_TEXT:
        return ExtractedText(text, False, kind)
    cut = text[:MAX_TEXT]
    cut = cut[: cut.rfind("\n")] if "\n" in cut[MAX_TEXT // 2 :] else cut  # cắt ở ranh giới dòng nếu có
    return ExtractedText(cut, True, kind)

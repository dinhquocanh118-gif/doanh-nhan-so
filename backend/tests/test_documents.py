"""Kiểm tra tệp tải lên và tách chữ."""
import io
import zipfile

import pytest
from docx import Document

from app.documents import MAX_BYTES, MAX_PAGES, MAX_TEXT, DocumentError, detect_kind, extract_text

CV = [
    "Trần Minh Anh - Nhà sáng lập Gỗ Việt Xanh",
    "Kinh nghiệm: 10 năm xuất khẩu gỗ sang Nhật và Hàn Quốc. Quản lý xưởng 120 công nhân.",
    "Học vấn: Cử nhân Quản trị kinh doanh, Đại học Kinh tế TP.HCM, 2008.",
    "Chứng chỉ: ISO 9001, FSC Chain of Custody. Giải thưởng: Doanh nhân trẻ xuất sắc 2022.",
]


def make_docx(lines=CV, table=None) -> bytes:
    doc = Document()
    for line in lines:
        doc.add_paragraph(line)
    if table:
        t = doc.add_table(rows=len(table), cols=len(table[0]))
        for r, row in enumerate(table):
            for c, cell in enumerate(row):
                t.cell(r, c).text = cell
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def make_pdf(pages: list[str]) -> bytes:
    """PDF tối giản, chữ ASCII (phông chuẩn không có dấu tiếng Việt), đủ cho test."""
    objs: list[bytes] = []
    kids = " ".join(f"{3 + 2 * i} 0 R" for i in range(len(pages)))
    objs.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objs.append(f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode())
    font_id = 3 + 2 * len(pages)
    for i, text in enumerate(pages):
        content = f"BT /F1 10 Tf 20 700 Td ({text}) Tj ET".encode()
        objs.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {4 + 2 * i} 0 R "
            f"/Resources << /Font << /F1 {font_id} 0 R >> >> >>".encode()
        )
        objs.append(b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream")
    objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    out = b"%PDF-1.4\n"
    offsets = []
    for n, body in enumerate(objs, start=1):
        offsets.append(len(out))
        out += f"{n} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    return out


LONG_EN = "Ten years of exporting timber to Japan and Korea, managing a workshop of 120 workers. " * 4


# ---- DOCX --------------------------------------------------------------------


def test_docx_tach_chu_tieng_viet_giu_dau():
    r = extract_text(make_docx())
    assert r.kind == "docx" and not r.truncated
    assert "10 năm xuất khẩu gỗ sang Nhật" in r.text and "Chứng chỉ: ISO 9001" in r.text


def test_docx_lay_ca_chu_trong_bang():
    lines = CV + ["Bảng tóm tắt:"]
    r = extract_text(make_docx(lines, table=[["Ngôn ngữ", "Tiếng Anh IELTS 7.5"]]))
    assert "IELTS 7.5" in r.text


# ---- PDF ---------------------------------------------------------------------


def test_pdf_co_chu_tach_duoc():
    r = extract_text(make_pdf([LONG_EN]))
    assert r.kind == "pdf" and "exporting timber" in r.text


def test_pdf_qua_nhieu_trang_bi_tu_choi():
    with pytest.raises(DocumentError, match="quá dài"):
        extract_text(make_pdf([LONG_EN] * (MAX_PAGES + 1)))


def test_pdf_hong_la_document_error_khong_phai_loi_he_thong():
    with pytest.raises(DocumentError):
        extract_text(b"%PDF-1.4\nrac roi khong phai pdf that su" * 50)


# ---- kiểm tra chung ----------------------------------------------------------


def test_nhan_loai_theo_noi_dung_khong_theo_duoi_ten():
    assert detect_kind(make_pdf(["x"])) == "pdf"
    assert detect_kind(make_docx()) == "docx"
    with pytest.raises(DocumentError, match="PDF hoặc DOCX"):
        detect_kind(b"MZ\x90\x00 chuong trinh exe")
    with pytest.raises(DocumentError):
        detect_kind("<html>giả làm tài liệu</html>".encode())


def test_zip_khong_phai_docx_bi_tu_choi():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("hello.txt", "x" * 500)
    with pytest.raises(DocumentError, match="PDF hoặc DOCX"):
        extract_text(buf.getvalue())


def test_tep_trong_va_qua_lon():
    with pytest.raises(DocumentError, match="trống"):
        extract_text(b"")
    with pytest.raises(DocumentError, match="quá lớn"):
        extract_text(b"%PDF-" + b"0" * MAX_BYTES)


def test_it_chu_coi_la_ban_scan():
    with pytest.raises(DocumentError, match="scan"):
        extract_text(make_docx(["Chỉ có một dòng ngắn."]))


def test_bom_nen_docx_bi_chan(monkeypatch):
    import app.documents as d

    monkeypatch.setattr(d, "MAX_UNZIPPED", 10)
    with pytest.raises(DocumentError, match="giải nén"):
        extract_text(make_docx())


def test_van_ban_qua_dai_bi_cat_va_bao_ro():
    r = extract_text(make_docx([("Dòng kinh nghiệm số %d về xuất khẩu gỗ." % i) for i in range(800)]))
    assert r.truncated and len(r.text) <= MAX_TEXT
    assert not r.text.endswith("về xuất khẩu gỗ.\nDòng")  # cắt ở ranh giới dòng, không đứt giữa chừng

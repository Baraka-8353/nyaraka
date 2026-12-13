"""Kutoa maandishi kutoka PDF na Word (.docx). Kwa PDF zilizoskaniwa (picha) hutumia OCR."""
import io
import logging
import re
from dataclasses import dataclass

from django.conf import settings

logger = logging.getLogger("documents")


@dataclass
class Extracted:
    text: str = ""
    pages: int = 0
    used_ocr: bool = False


def _clean(text):
    text = text.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_pdf(data: bytes) -> Extracted:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted:
        try:
            reader.decrypt("")
        except Exception:
            return Extracted()
    parts = []
    for page in reader.pages:
        try:
            parts.append(page.extract_text() or "")
        except Exception as exc:  # ukurasa ulioharibika usizuie nyaraka nzima
            logger.warning("Imeshindwa kusoma ukurasa wa PDF: %s", exc)
            parts.append("")
    result = Extracted(text=_clean("\n\n".join(parts)), pages=len(reader.pages))

    # PDF iliyoskaniwa haina maandishi: jaribu OCR
    avg_chars = len(result.text) / max(result.pages, 1)
    if settings.OCR_ENABLED and avg_chars < 40:
        ocr_text = _ocr_pdf(data)
        if ocr_text:
            result.text, result.used_ocr = _clean(ocr_text), True
    return result


def _ocr_pdf(data: bytes) -> str:
    try:
        import pytesseract
        from pdf2image import convert_from_bytes
    except ImportError:
        return ""
    try:
        images = convert_from_bytes(data, dpi=200, first_page=1, last_page=settings.OCR_MAX_PAGES)
        return "\n\n".join(pytesseract.image_to_string(img, lang=settings.OCR_LANG) for img in images)
    except Exception as exc:  # tesseract/poppler haijasakinishwa, nk.
        logger.warning("OCR imeshindwa: %s", exc)
        return ""


def extract_docx(data: bytes) -> Extracted:
    from docx import Document as DocxDocument

    doc = DocxDocument(io.BytesIO(data))
    parts = [p.text for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    text = _clean("\n".join(parts))
    # Word haina kurasa zilizo wazi; kadiria kwa maneno (~500 kwa ukurasa)
    pages = max(1, round(len(text.split()) / 500)) if text else 1
    return Extracted(text=text, pages=pages)


def extract_text(data: bytes, file_type: str) -> Extracted:
    try:
        if file_type == "pdf":
            return extract_pdf(data)
        if file_type == "docx":
            return extract_docx(data)
    except Exception as exc:
        logger.warning("Imeshindwa kutoa maandishi (%s): %s", file_type, exc)
    return Extracted()

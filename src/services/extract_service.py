"""Extract plain text from uploaded documents (PDF, DOCX, TXT)."""

from pathlib import Path

import docx
import fitz  # PyMuPDF
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.paragraph import Paragraph

from src.core.exceptions import ExtractionError
from src.core.logger import get_logger

logger = get_logger(__name__)

SUPPORTED_EXTENSIONS = frozenset({".pdf", ".docx", ".txt"})


def extract_text(file_path: str | Path) -> str:
    path = Path(file_path)
    if not path.is_file():
        raise ExtractionError(f"File không tồn tại: {path.name}")

    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ExtractionError(f"Định dạng {ext} chưa được hỗ trợ")

    logger.info("Extracting text from %s", path.name)
    if ext == ".txt":
        text = _extract_txt(path)
    elif ext == ".docx":
        text = _extract_docx(path)
    else:
        text = _extract_pdf(path)

    if not text.strip():
        raise ExtractionError("Không trích xuất được nội dung văn bản (file rỗng hoặc là ảnh scan)")
    return text


def _extract_txt(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _extract_docx(path: Path) -> str:
    doc = docx.Document(str(path))
    lines: list[str] = []
    for child in doc.element.body.iterchildren():
        if isinstance(child, CT_P):
            text = Paragraph(child, doc).text.strip()
            if text:
                lines.append(text)
        elif isinstance(child, CT_Tbl):
            for row in Table(child, doc).rows:
                lines.append("\t".join(cell.text.strip() for cell in row.cells))
    return "\n".join(lines)


def _extract_pdf(path: Path) -> str:
    with fitz.open(str(path)) as pdf:
        return "\n".join(text for page in pdf if (text := page.get_text()).strip())

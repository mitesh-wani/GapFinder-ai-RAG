"""
PDF text extraction fallback when Sarvam OCR is unavailable or fails.
Tries PyMuPDF first; if unavailable, uses pypdf (pure Python).
"""

from app.services.ocr.base import PageText
import io

class PdfTextFallback:
    """Extract text from PDFs using PyMuPDF or pypdf."""

    async def extract(self, pdf_bytes: bytes, file_name: str) -> list[PageText]:
        try:
            import fitz  # PyMuPDF
            doc = fitz.open(stream=pdf_bytes, filetype="pdf")
            pages = []
            for page_num in range(len(doc)):
                page = doc[page_num]
                text = page.get_text("text")
                pages.append(PageText(page_number=page_num + 1, text=text))
            doc.close()
            return pages
        except ImportError:
            import pypdf
            reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
            pages = []
            for idx, page in enumerate(reader.pages):
                text = page.extract_text() or ""
                pages.append(PageText(page_number=idx + 1, text=text))
            return pages

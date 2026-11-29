"""
Tesseract OCR — extracts text from scanned/image-only PDFs.

Uses PyMuPDF to render each PDF page as a high-DPI image,
then pytesseract to run Tesseract OCR on each image.

Requires:
  - Tesseract-OCR installed on the system (tesseract.exe on Windows)
  - pip: pytesseract, Pillow, PyMuPDF
"""

import io
import logging
import os
from pathlib import Path

try:
    from PIL import Image
    import pytesseract
except ImportError:
    Image = None
    pytesseract = None

from app.services.ocr.base import PageText

logger = logging.getLogger("gapfinder")

# Auto-detect Tesseract path on Windows if pytesseract is available
if pytesseract:
    _WINDOWS_PATHS = [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    ]
    for _p in _WINDOWS_PATHS:
        if os.path.isfile(_p):
            pytesseract.pytesseract.tesseract_cmd = _p
            break


class TesseractOcr:
    """Extract text from scanned PDFs using Tesseract OCR."""

    def __init__(self, lang: str = "eng", dpi: int = 300):
        self.lang = lang
        self.dpi = dpi

    async def extract(self, pdf_bytes: bytes, file_name: str) -> list[PageText]:
        """
        Render each PDF page to an image, then OCR with Tesseract.
        Runs synchronously (Tesseract is CPU-bound) but wrapped for async compat.
        """
        if not Image or not pytesseract:
            raise RuntimeError(
                "Tesseract dependencies (Pillow, pytesseract) are not installed."
            )

        import fitz  # PyMuPDF

        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        pages: list[PageText] = []

        for page_num in range(len(doc)):
            page = doc[page_num]
            # Render page to pixmap at high DPI for better OCR accuracy
            pix = page.get_pixmap(dpi=self.dpi)

            # Convert pixmap to PIL Image
            img_data = pix.tobytes("png")
            img = Image.open(io.BytesIO(img_data))

            # Run Tesseract OCR
            text = pytesseract.image_to_string(img, lang=self.lang)
            text = text.strip()

            logger.debug(
                f"Tesseract page {page_num + 1}/{len(doc)} of '{file_name}': "
                f"{len(text)} chars"
            )
            pages.append(PageText(page_number=page_num + 1, text=text))

        doc.close()
        return pages

"""
OCR Provider interface — all OCR implementations follow this protocol.
"""

from dataclasses import dataclass
from typing import Protocol


@dataclass
class PageText:
    """One page of extracted text."""
    page_number: int
    text: str


class OcrProvider(Protocol):
    """Interface for OCR/text extraction from PDFs."""

    async def extract(self, pdf_bytes: bytes, file_name: str) -> list[PageText]:
        """Extract text from a PDF, returning one PageText per page."""
        ...

"""
Sarvam OCR — Document AI Parse endpoint.

Flow: submit job → poll status → download results → extract text per page.
Endpoint: POST /doc-ai/v1/job/parse (multipart form with file)
Auth header: api-subscription-key
"""

import asyncio
import logging
import io
import zipfile

import httpx
from app.core.config import settings
from app.services.ocr.base import PageText

logger = logging.getLogger("gapfinder")

SARVAM_BASE_URL = "https://api.sarvam.ai"
TIMEOUT_PER_FILE = 120  # seconds
POLL_INTERVAL = 3  # seconds
MAX_RETRIES = 2


class SarvamOcr:
    """Extract text from PDFs using Sarvam Document AI."""

    def __init__(self):
        self.api_key = settings.sarvam_api_key
        self.headers = {"api-subscription-key": self.api_key}

    async def extract(self, pdf_bytes: bytes, file_name: str) -> list[PageText]:
        """
        Submit PDF to Sarvam, poll for completion, download markdown results.
        Returns one PageText per page.
        """
        for attempt in range(MAX_RETRIES + 1):
            try:
                return await self._do_extract(pdf_bytes, file_name)
            except Exception as e:
                logger.warning(f"Sarvam OCR attempt {attempt+1} failed: {e}")
                if attempt == MAX_RETRIES:
                    raise
                # Exponential backoff: 2s, 4s
                await asyncio.sleep(2 ** (attempt + 1))

        # Should not reach here, but just in case
        raise RuntimeError("Sarvam OCR failed after all retries")

    async def _do_extract(self, pdf_bytes: bytes, file_name: str) -> list[PageText]:
        async with httpx.AsyncClient(timeout=TIMEOUT_PER_FILE) as client:
            # Step 1: Submit parse job
            files = {"file": (file_name, pdf_bytes, "application/pdf")}
            data = {"output_format": "md", "language": "en-IN"}

            resp = await client.post(
                f"{SARVAM_BASE_URL}/doc-ai/v1/job/parse",
                headers=self.headers,
                files=files,
                data=data,
            )
            resp.raise_for_status()
            job_data = resp.json()
            job_id = job_data.get("job_id") or job_data.get("id")

            if not job_id:
                raise RuntimeError(f"Sarvam did not return a job_id: {job_data}")

            # Step 2: Poll for completion
            elapsed = 0
            while elapsed < TIMEOUT_PER_FILE:
                await asyncio.sleep(POLL_INTERVAL)
                elapsed += POLL_INTERVAL

                status_resp = await client.get(
                    f"{SARVAM_BASE_URL}/doc-ai/v1/job/{job_id}/status",
                    headers=self.headers,
                )
                status_resp.raise_for_status()
                status_data = status_resp.json()
                status = status_data.get("status", "")

                if status == "completed":
                    break
                elif status == "failed":
                    raise RuntimeError(f"Sarvam job failed: {status_data}")
            else:
                raise TimeoutError(f"Sarvam job {job_id} timed out after {TIMEOUT_PER_FILE}s")

            # Step 3: Download results
            download_resp = await client.get(
                f"{SARVAM_BASE_URL}/doc-ai/v1/job/{job_id}/download",
                headers=self.headers,
            )
            download_resp.raise_for_status()

            # Parse the downloaded content — could be zip or direct text
            return self._parse_results(download_resp.content, download_resp.headers)

    def _parse_results(self, content: bytes, headers: dict) -> list[PageText]:
        """Parse Sarvam download response into PageText list."""
        content_type = headers.get("content-type", "")

        if "zip" in content_type or "octet-stream" in content_type:
            return self._parse_zip(content)
        else:
            # Plain text/markdown response — treat as single page
            text = content.decode("utf-8", errors="replace")
            return self._split_pages(text)

    def _parse_zip(self, zip_bytes: bytes) -> list[PageText]:
        """Extract text from a Sarvam ZIP download."""
        pages = []
        with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
            # Sort files to maintain page order
            names = sorted(zf.namelist())
            for idx, name in enumerate(names):
                if name.endswith((".md", ".txt", ".html")):
                    text = zf.read(name).decode("utf-8", errors="replace")
                    pages.append(PageText(page_number=idx + 1, text=text))

        if not pages:
            raise RuntimeError("Sarvam ZIP contained no readable files")
        return pages

    def _split_pages(self, text: str) -> list[PageText]:
        """Split a single markdown text into pages (by page break markers or as one page)."""
        # Sarvam sometimes uses "---" or "<!-- page N -->" as page delimiters
        # Try to split on common patterns
        import re
        parts = re.split(r'\n---\n|\n<!-- page \d+ -->\n', text)
        pages = []
        for idx, part in enumerate(parts):
            part = part.strip()
            if part:
                pages.append(PageText(page_number=idx + 1, text=part))

        if not pages:
            pages.append(PageText(page_number=1, text=text))
        return pages

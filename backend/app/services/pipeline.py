"""
Pipeline orchestrator — runs the full processing pipeline for a subject.

Flow:
1. OCR each file (syllabus first, then rest in parallel)
2. Step 1: Extract topics from syllabus + Gate A
3. Step 2: Chunk all files, index with FTS, match topics, parse PYQs
4. Compute Exam Value scores
5. Mark subject as ready

Idempotent: re-running deletes derived data before rebuilding (keeps ocr_pages unless force_ocr).
"""

import asyncio
import logging
import time

from app.core.config import settings
from app.core.db import get_pool
from app.services.s3 import get_object_bytes
from app.services.ocr.sarvam import SarvamOcr
from app.services.ocr.pdf_text_fallback import PdfTextFallback
from app.services.ocr.tesseract import TesseractOcr
from app.services.llm.gemini import GeminiClient
from app.services.topic_extractor import extract_and_validate
from app.services.chunker import chunk_text
from app.services.matcher import match_all_topics
from app.services.pyq_parser import parse_questions_from_chunks, fill_missing_marks_with_llm
from app.services.scoring import compute_exam_values

logger = logging.getLogger("gapfinder")

MIN_CHARS_PER_PAGE = 20  # Below this, try Tesseract OCR as final fallback


def get_ocr_provider():
    """Get the configured OCR provider."""
    if settings.ocr_provider == "sarvam" and settings.sarvam_api_key:
        return SarvamOcr()
    return PdfTextFallback()


async def run_pipeline(subject_id: str, user_id: str, force_ocr: bool = False):
    """
    Main pipeline entry point. Runs as a background task.
    Updates status in DB at every step so the UI can track progress.
    """
    pool = get_pool()
    start_time = time.time()

    try:
        # Mark subject as processing
        await pool.execute(
            "UPDATE subjects SET pipeline_status = 'processing', pipeline_error = NULL WHERE id = $1",
            subject_id,
        )

        # Clean up derived data for idempotency (keep ocr_pages unless force_ocr)
        await _cleanup_derived(subject_id, force_ocr)

        # Get all files for this subject
        files = await pool.fetch(
            """
            SELECT id, source_type, file_name, s3_key, mime_type, paper_year, status
            FROM source_files
            WHERE subject_id = $1 AND user_id = $2
            ORDER BY
              CASE source_type WHEN 'syllabus' THEN 0 ELSE 1 END,
              created_at
            """,
            subject_id, user_id,
        )

        if not files:
            await _fail_subject(subject_id, "No files uploaded")
            return

        # Check there's a syllabus
        syllabus_file = next((f for f in files if f["source_type"] == "syllabus"), None)
        if not syllabus_file:
            await _fail_subject(subject_id, "No syllabus file. Please upload a syllabus first.")
            return

        ocr_provider = get_ocr_provider()
        llm = GeminiClient()

        # ---- STEP 1: OCR all files ----
        # Syllabus first (required for topic extraction)
        syllabus_text = await _ocr_file(syllabus_file, ocr_provider, force_ocr)
        if syllabus_text is None:
            await _fail_subject(subject_id, "Syllabus could not be read")
            return

        # OCR remaining files (max 3 concurrent)
        other_files = [f for f in files if f["source_type"] != "syllabus"]
        semaphore = asyncio.Semaphore(3)

        async def ocr_with_limit(file_row):
            async with semaphore:
                return await _ocr_file(file_row, ocr_provider, force_ocr)

        await asyncio.gather(*[ocr_with_limit(f) for f in other_files])

        # ---- STEP 2: Extract topics from syllabus (Gate A) ----
        result, all_aliases = await extract_and_validate(syllabus_text, llm)

        # Save topics to DB
        for unit_idx, unit in enumerate(result.units):
            for topic_idx, topic_name in enumerate(unit.topics):
                aliases = all_aliases.get(topic_name, [])
                await pool.execute(
                    """
                    INSERT INTO syllabus_topics
                      (user_id, subject_id, unit_order, unit_name, topic_order, topic_name, search_keywords)
                    VALUES ($1, $2, $3, $4, $5, $6, $7)
                    ON CONFLICT (subject_id, unit_order, topic_order) DO UPDATE
                      SET unit_name = $4, topic_name = $6, search_keywords = $7
                    """,
                    user_id, subject_id, unit_idx + 1, unit.unit_name,
                    topic_idx + 1, topic_name, aliases,
                )

        # ---- STEP 3: Chunk non-syllabus files ----
        content_files = await pool.fetch(
            """
            SELECT id, source_type, file_name, paper_year, status
            FROM source_files
            WHERE subject_id = $1 AND source_type != 'syllabus' AND status = 'ocr_done'
            """,
            subject_id,
        )

        for file_row in content_files:
            await _chunk_file(file_row, subject_id, user_id, llm)

        # ---- STEP 4: Match topics to chunks ----
        await match_all_topics(subject_id, user_id)

        # ---- STEP 5: Aggregate PYQ data and compute Exam Value ----
        await _aggregate_pyq(subject_id, user_id)
        await compute_exam_values(subject_id, user_id)

        # ---- DONE ----
        duration = int((time.time() - start_time) * 1000)
        await pool.execute(
            "UPDATE subjects SET pipeline_status = 'ready' WHERE id = $1",
            subject_id,
        )
        logger.info(
            "Pipeline complete",
            extra={"subject_id": subject_id, "step": "done", "duration_ms": duration},
        )

    except Exception as e:
        logger.error(f"Pipeline failed: {e}", extra={"subject_id": subject_id, "step": "error"})
        await _fail_subject(subject_id, str(e))


async def _cleanup_derived(subject_id: str, force_ocr: bool):
    """Delete derived data before rebuilding. Keep ocr_pages unless force_ocr."""
    pool = get_pool()

    # Phase 2 tables first (they reference quiz_questions / quiz_attempts)
    # Delete in FK-safe order: answers -> scores -> attempts -> questions
    await pool.execute(
        """DELETE FROM quiz_answers WHERE attempt_id IN
           (SELECT id FROM quiz_attempts WHERE subject_id = $1)""",
        subject_id,
    )
    await pool.execute(
        """DELETE FROM topic_scores WHERE attempt_id IN
           (SELECT id FROM quiz_attempts WHERE subject_id = $1)""",
        subject_id,
    )
    await pool.execute("DELETE FROM quiz_attempts WHERE subject_id = $1", subject_id)
    await pool.execute("DELETE FROM quiz_questions WHERE subject_id = $1", subject_id)

    # Phase 1 derived data (order matters due to foreign keys)
    await pool.execute("DELETE FROM pyq_questions WHERE subject_id = $1", subject_id)
    await pool.execute(
        """DELETE FROM chunk_topic_map WHERE chunk_id IN
           (SELECT id FROM document_chunks WHERE subject_id = $1)""",
        subject_id,
    )
    await pool.execute("DELETE FROM document_chunks WHERE subject_id = $1", subject_id)
    await pool.execute("DELETE FROM syllabus_topics WHERE subject_id = $1", subject_id)

    if force_ocr:
        await pool.execute(
            """DELETE FROM ocr_pages WHERE source_file_id IN
               (SELECT id FROM source_files WHERE subject_id = $1)""",
            subject_id,
        )
        # Reset file statuses
        await pool.execute(
            "UPDATE source_files SET status = 'uploaded', page_count = NULL WHERE subject_id = $1",
            subject_id,
        )


async def _ocr_file(file_row, ocr_provider, force_ocr: bool) -> str | None:
    """
    OCR a single file. Returns concatenated text, or None on failure.
    Skips OCR if already done (unless force_ocr).
    """
    pool = get_pool()
    file_id = str(file_row["id"])

    # Check if OCR already done
    if not force_ocr and file_row["status"] in ("ocr_done", "chunked"):
        pages = await pool.fetch(
            "SELECT text FROM ocr_pages WHERE source_file_id = $1 ORDER BY page_number",
            file_id,
        )
        if pages:
            return "\n\n".join(p["text"] for p in pages)

    try:
        # Update status
        await pool.execute(
            "UPDATE source_files SET status = 'ocr_running' WHERE id = $1",
            file_id,
        )

        # Handle TXT files directly
        if file_row["mime_type"] == "text/plain":
            file_bytes = get_object_bytes(file_row["s3_key"])
            text = file_bytes.decode("utf-8", errors="replace")
            await pool.execute(
                """
                INSERT INTO ocr_pages (source_file_id, page_number, text)
                VALUES ($1, 1, $2)
                ON CONFLICT (source_file_id, page_number) DO UPDATE SET text = $2
                """,
                file_id, text,
            )
            await pool.execute(
                "UPDATE source_files SET status = 'ocr_done', page_count = 1 WHERE id = $1",
                file_id,
            )
            return text

        # PDF files — OCR
        pdf_bytes = get_object_bytes(file_row["s3_key"])

        try:
            pages = await ocr_provider.extract(pdf_bytes, file_row["file_name"])
        except Exception:
            # Fallback to PyMuPDF text extraction
            logger.warning(f"OCR failed for {file_row['file_name']}, trying PyMuPDF fallback")
            fallback = PdfTextFallback()
            pages = await fallback.extract(pdf_bytes, file_row["file_name"])

        # Check quality: average chars per page
        total_chars = sum(len(p.text) for p in pages)
        if pages and total_chars / len(pages) < MIN_CHARS_PER_PAGE:
            # Scanned/image PDF — try Tesseract OCR as final fallback
            logger.info(
                f"Low text ({total_chars} chars in {len(pages)} pages) for "
                f"'{file_row['file_name']}' — running Tesseract OCR"
            )
            try:
                tesseract = TesseractOcr()
                pages = await tesseract.extract(pdf_bytes, file_row["file_name"])
                total_chars = sum(len(p.text) for p in pages)
                logger.info(f"Tesseract extracted {total_chars} chars from {len(pages)} pages")
            except Exception as te:
                logger.error(f"Tesseract OCR also failed: {te}")
                raise ValueError(
                    f"Scanned PDF could not be read. Install Tesseract-OCR "
                    f"or upload a text-based PDF. Error: {te}"
                )

        # Save to ocr_pages
        for page in pages:
            await pool.execute(
                """
                INSERT INTO ocr_pages (source_file_id, page_number, text)
                VALUES ($1, $2, $3)
                ON CONFLICT (source_file_id, page_number) DO UPDATE SET text = $3
                """,
                file_id, page.page_number, page.text,
            )

        await pool.execute(
            "UPDATE source_files SET status = 'ocr_done', page_count = $1 WHERE id = $2",
            len(pages), file_id,
        )

        return "\n\n".join(p.text for p in pages)

    except Exception as e:
        logger.error(f"OCR failed for file {file_id}: {e}")
        await pool.execute(
            "UPDATE source_files SET status = 'failed', error = $1 WHERE id = $2",
            str(e)[:500], file_id,
        )
        return None


async def _chunk_file(file_row, subject_id: str, user_id: str, llm: GeminiClient):
    """Chunk a single file and insert into document_chunks."""
    pool = get_pool()
    file_id = str(file_row["id"])
    source_type = file_row["source_type"]

    try:
        # Get OCR pages
        pages = await pool.fetch(
            "SELECT page_number, text FROM ocr_pages WHERE source_file_id = $1 ORDER BY page_number",
            file_id,
        )
        if not pages:
            return

        pages_text = [(p["page_number"], p["text"]) for p in pages]

        # Chunk the text
        chunks = chunk_text(pages_text, source_type)

        # Insert chunks
        for chunk in chunks:
            await pool.execute(
                """
                INSERT INTO document_chunks
                  (user_id, subject_id, source_file_id, source_type, chunk_index,
                   section_title, page_number, content)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                """,
                user_id, subject_id, file_id, source_type,
                chunk.chunk_index, chunk.section_title, chunk.page_number, chunk.content,
            )

        # PYQ-specific: parse questions
        if source_type == "pyq":
            chunk_dicts = [
                {"content": c.content, "page_number": c.page_number, "chunk_index": c.chunk_index}
                for c in chunks
            ]
            questions = parse_questions_from_chunks(
                chunk_dicts, file_row["file_name"], file_row["paper_year"]
            )
            questions = await fill_missing_marks_with_llm(questions, llm)

            # Get chunk IDs for linking
            db_chunks = await pool.fetch(
                "SELECT id, chunk_index FROM document_chunks WHERE source_file_id = $1 ORDER BY chunk_index",
                file_id,
            )
            chunk_id_map = {c["chunk_index"]: str(c["id"]) for c in db_chunks}

            for idx, q in enumerate(questions):
                chunk_id = chunk_id_map.get(idx)
                await pool.execute(
                    """
                    INSERT INTO pyq_questions
                      (user_id, subject_id, source_file_id, chunk_id,
                       question_no, question_text, marks, paper_year, page_number)
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
                    """,
                    user_id, subject_id, file_id, chunk_id,
                    q["question_no"], q["question_text"], q["marks"],
                    q["paper_year"], q["page_number"],
                )

        # Update file status
        await pool.execute(
            "UPDATE source_files SET status = 'chunked' WHERE id = $1",
            file_id,
        )

    except Exception as e:
        logger.error(f"Chunking failed for file {file_id}: {e}")
        await pool.execute(
            "UPDATE source_files SET status = 'failed', error = $1 WHERE id = $2",
            str(e)[:500], file_id,
        )


async def _aggregate_pyq(subject_id: str, user_id: str):
    """
    Aggregate PYQ marks and frequency onto topics.
    Link PYQ questions to their best-matching topic.
    """
    pool = get_pool()

    # Link unlinked PYQ questions to best-matching topic via chunk_topic_map
    await pool.execute(
        """
        UPDATE pyq_questions pq
        SET topic_id = (
            SELECT ctm.topic_id
            FROM chunk_topic_map ctm
            WHERE ctm.chunk_id = pq.chunk_id
            ORDER BY ctm.rank DESC
            LIMIT 1
        )
        WHERE pq.subject_id = $1 AND pq.topic_id IS NULL AND pq.chunk_id IS NOT NULL
        """,
        subject_id,
    )

    # Aggregate: total marks per topic
    await pool.execute(
        """
        UPDATE syllabus_topics st
        SET pyq_total_marks = COALESCE(agg.total, 0)
        FROM (
            SELECT topic_id, SUM(COALESCE(marks, 0)) as total
            FROM pyq_questions
            WHERE subject_id = $1 AND topic_id IS NOT NULL
            GROUP BY topic_id
        ) agg
        WHERE st.id = agg.topic_id
        """,
        subject_id,
    )

    # Aggregate: frequency (distinct papers per topic)
    await pool.execute(
        """
        UPDATE syllabus_topics st
        SET pyq_frequency = COALESCE(agg.freq, 0)
        FROM (
            SELECT topic_id, COUNT(DISTINCT paper_year) as freq
            FROM pyq_questions
            WHERE subject_id = $1 AND topic_id IS NOT NULL AND paper_year IS NOT NULL
            GROUP BY topic_id
        ) agg
        WHERE st.id = agg.topic_id
        """,
        subject_id,
    )


async def _fail_subject(subject_id: str, error: str):
    """Mark a subject as failed."""
    pool = get_pool()
    await pool.execute(
        "UPDATE subjects SET pipeline_status = 'failed', pipeline_error = $1 WHERE id = $2",
        error[:500], subject_id,
    )


async def recover_stuck_jobs():
    """
    On startup, mark subjects stuck in 'processing' for >15 minutes as 'failed'.
    Called from app lifespan.
    """
    pool = get_pool()
    result = await pool.execute(
        """
        UPDATE subjects
        SET pipeline_status = 'failed',
            pipeline_error = 'Processing was interrupted. Please retry.'
        WHERE pipeline_status = 'processing'
          AND created_at < now() - interval '15 minutes'
        """,
    )
    logger.info(f"Recovered stuck jobs: {result}")

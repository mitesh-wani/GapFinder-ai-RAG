"""
Process + Status + Topics + Chunks API routes.
"""

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from app.api.deps import get_user_id
from app.core.db import get_pool
from app.schemas.models import TopicResponse, ChunkResponse, PYQQuestionResponse, PipelineStatusResponse
from app.services.pipeline import run_pipeline

router = APIRouter(prefix="/api/v1", tags=["process"])


@router.post("/subjects/{subject_id}/process", status_code=202)
async def start_processing(
    subject_id: str,
    background_tasks: BackgroundTasks,
    force_ocr: bool = False,
    user_id: str = Depends(get_user_id),
):
    """Start the processing pipeline for a subject."""
    pool = get_pool()

    # Verify ownership
    subj = await pool.fetchrow(
        "SELECT id, pipeline_status FROM subjects WHERE id = $1 AND user_id = $2",
        subject_id, user_id,
    )
    if not subj:
        raise HTTPException(status_code=404, detail="Subject not found")

    # Don't allow if already processing (but allow retry on failed/ready/etc.)
    if subj["pipeline_status"] == "processing":
        raise HTTPException(status_code=409, detail="Pipeline is already running")

    # Reset failed status so the pipeline can restart
    if subj["pipeline_status"] == "failed":
        await pool.execute(
            "UPDATE subjects SET pipeline_status = 'empty', pipeline_error = NULL WHERE id = $1",
            subject_id,
        )
        # Also reset any failed files back to 'uploaded'
        await pool.execute(
            "UPDATE source_files SET status = 'uploaded', error = NULL WHERE subject_id = $1 AND status = 'failed'",
            subject_id,
        )

    # Start background job
    background_tasks.add_task(run_pipeline, subject_id, user_id, force_ocr)

    return {"status": "started", "message": "Processing has begun"}


@router.get("/subjects/{subject_id}/status", response_model=PipelineStatusResponse)
async def get_status(subject_id: str, user_id: str = Depends(get_user_id)):
    """Get current pipeline status for a subject."""
    pool = get_pool()

    subj = await pool.fetchrow(
        "SELECT pipeline_status, pipeline_error FROM subjects WHERE id = $1 AND user_id = $2",
        subject_id, user_id,
    )
    if not subj:
        raise HTTPException(status_code=404, detail="Subject not found")

    # Get file statuses
    files = await pool.fetch(
        """
        SELECT id, source_type, file_name, status, error, paper_year, page_count, created_at
        FROM source_files WHERE subject_id = $1 ORDER BY source_type, created_at
        """,
        subject_id,
    )

    # Get counts
    counts = {}
    for table, label in [
        ("source_files", "files"),
        ("syllabus_topics", "topics"),
        ("document_chunks", "chunks"),
        ("pyq_questions", "pyq_questions"),
    ]:
        row = await pool.fetchrow(
            f"SELECT count(*) as cnt FROM {table} WHERE subject_id = $1",
            subject_id,
        )
        counts[label] = row["cnt"] if row else 0

    # Count OCR pages
    ocr_row = await pool.fetchrow(
        """
        SELECT count(*) as cnt FROM ocr_pages op
        JOIN source_files sf ON sf.id = op.source_file_id
        WHERE sf.subject_id = $1
        """,
        subject_id,
    )
    counts["pages"] = ocr_row["cnt"] if ocr_row else 0

    # Count unmapped topics
    unmapped_row = await pool.fetchrow(
        "SELECT count(*) as cnt FROM syllabus_topics WHERE subject_id = $1 AND chunk_count = 0",
        subject_id,
    )
    counts["unmapped_topics"] = unmapped_row["cnt"] if unmapped_row else 0

    # Gate A summary
    gate_a = None
    if counts["topics"] > 0:
        units_count = await pool.fetchval(
            "SELECT COUNT(DISTINCT unit_name) FROM syllabus_topics WHERE subject_id = $1",
            subject_id,
        )
        gate_a = {
            "passed": True,
            "units": units_count or 0,
            "topics": counts["topics"],
        }

    # Determine current step
    step = None
    if subj["pipeline_status"] == "processing":
        # Guess the step from file statuses
        all_ocr_done = all(f["status"] in ("ocr_done", "chunked", "failed") for f in files)
        any_chunked = any(f["status"] == "chunked" for f in files)
        has_topics = counts["topics"] > 0

        if not all_ocr_done:
            step = "Reading files"
        elif not has_topics:
            step = "Extracting topics"
        elif not any_chunked:
            step = "Indexing content"
        else:
            step = "Scoring exam value"

    return PipelineStatusResponse(
        pipeline_status=subj["pipeline_status"],
        step=step,
        files=[dict(f) for f in files],
        gate_a=gate_a,
        counts=counts,
    )


@router.get("/subjects/{subject_id}/topics", response_model=list[TopicResponse])
async def list_topics(subject_id: str, user_id: str = Depends(get_user_id)):
    """Get the Master Checklist (topics grouped by unit) for a subject."""
    pool = get_pool()

    # Verify ownership
    subj = await pool.fetchrow(
        "SELECT id FROM subjects WHERE id = $1 AND user_id = $2",
        subject_id, user_id,
    )
    if not subj:
        raise HTTPException(status_code=404, detail="Subject not found")

    topics = await pool.fetch(
        """
        SELECT
            st.id, st.unit_order, st.unit_name, st.topic_order, st.topic_name,
            st.search_keywords, st.pyq_total_marks, st.pyq_frequency,
            st.exam_value, st.chunk_count,
            -- Coverage flags: does this topic have chunks from each source type?
            EXISTS(
                SELECT 1 FROM chunk_topic_map ctm
                JOIN document_chunks dc ON dc.id = ctm.chunk_id
                WHERE ctm.topic_id = st.id AND dc.source_type = 'notes'
            ) as has_notes,
            EXISTS(
                SELECT 1 FROM chunk_topic_map ctm
                JOIN document_chunks dc ON dc.id = ctm.chunk_id
                WHERE ctm.topic_id = st.id AND dc.source_type = 'textbook'
            ) as has_textbook,
            EXISTS(
                SELECT 1 FROM chunk_topic_map ctm
                JOIN document_chunks dc ON dc.id = ctm.chunk_id
                WHERE ctm.topic_id = st.id AND dc.source_type = 'pyq'
            ) as has_pyq
        FROM syllabus_topics st
        WHERE st.subject_id = $1 AND st.user_id = $2
        ORDER BY st.unit_order, st.topic_order
        """,
        subject_id, user_id,
    )

    return [dict(t) for t in topics]


@router.get("/topics/{topic_id}/chunks", response_model=list[ChunkResponse])
async def get_topic_chunks(topic_id: str, user_id: str = Depends(get_user_id)):
    """
    Get all matched chunks for a topic.
    Ordered: notes -> textbook -> pyq, then by chunk_index.
    """
    pool = get_pool()

    # Verify ownership
    topic = await pool.fetchrow(
        "SELECT id FROM syllabus_topics WHERE id = $1 AND user_id = $2",
        topic_id, user_id,
    )
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")

    chunks = await pool.fetch(
        """
        SELECT
            dc.id, dc.source_type, dc.chunk_index, dc.section_title,
            dc.page_number, dc.content, sf.file_name, dc.source_file_id
        FROM chunk_topic_map ctm
        JOIN document_chunks dc ON dc.id = ctm.chunk_id
        JOIN source_files sf ON sf.id = dc.source_file_id
        WHERE ctm.topic_id = $1 AND dc.user_id = $2
        ORDER BY
            CASE dc.source_type
                WHEN 'notes' THEN 1
                WHEN 'textbook' THEN 2
                WHEN 'pyq' THEN 3
            END,
            dc.chunk_index ASC
        """,
        topic_id, user_id,
    )

    return [dict(c) for c in chunks]


@router.get("/chunks/{chunk_id}", response_model=ChunkResponse)
async def get_chunk(chunk_id: str, user_id: str = Depends(get_user_id)):
    """Get a single chunk with provenance info."""
    pool = get_pool()

    chunk = await pool.fetchrow(
        """
        SELECT
            dc.id, dc.source_type, dc.chunk_index, dc.section_title,
            dc.page_number, dc.content, sf.file_name, dc.source_file_id
        FROM document_chunks dc
        JOIN source_files sf ON sf.id = dc.source_file_id
        WHERE dc.id = $1 AND dc.user_id = $2
        """,
        chunk_id, user_id,
    )
    if not chunk:
        raise HTTPException(status_code=404, detail="Chunk not found")

    return dict(chunk)


@router.get("/subjects/{subject_id}/pyq/unmapped", response_model=list[PYQQuestionResponse])
async def get_unmapped_pyq(subject_id: str, user_id: str = Depends(get_user_id)):
    """Get PYQ questions that couldn't be mapped to any topic."""
    pool = get_pool()

    questions = await pool.fetch(
        """
        SELECT id, question_no, question_text, marks, paper_year, page_number, topic_id
        FROM pyq_questions
        WHERE subject_id = $1 AND user_id = $2 AND topic_id IS NULL
        ORDER BY paper_year, question_no
        """,
        subject_id, user_id,
    )

    return [dict(q) for q in questions]

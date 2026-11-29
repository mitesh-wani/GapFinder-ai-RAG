"""
Explain-this-topic assistant — stateless RAG.
Retrieves chunks via SQL, generates answer via LLM, validates citations.
"""

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_user_id
from app.core.config import settings
from app.core.db import get_pool
from app.schemas.quiz import AskRequest
from app.services.llm.gemini import GeminiClient

router = APIRouter(prefix="/api/v1", tags=["ask"])

COULDNT_FIND = "I couldn't find this in your uploaded material."

ASK_SYSTEM = """You are a study helper. Answer the student's question using ONLY the passages provided.
If the passages do not contain the answer, set "answer" to "I couldn't find this in your uploaded material." and "used_chunk_ids" to [].
Keep the answer under 150 words, in simple language. Do not mention "the passages". Do not use outside knowledge."""


@router.post("/subjects/{subject_id}/ask")
async def ask_question(
    subject_id: str,
    body: AskRequest,
    user_id: str = Depends(get_user_id),
):
    """Answer a student question using only their uploaded material."""
    pool = get_pool()

    # Verify ownership
    subject = await pool.fetchrow(
        "SELECT id FROM subjects WHERE id = $1 AND user_id = $2", subject_id, user_id
    )
    if not subject:
        raise HTTPException(404, {"error": {"code": "NOT_FOUND", "message": "Subject not found."}})

    # Validate question length
    if len(body.question) > settings.ask_max_question_chars:
        raise HTTPException(400, {"error": {"code": "VALIDATION_ERROR", "message": "Question is too long."}})

    # Retrieve relevant chunks via FTS
    rows = await pool.fetch(
        """
        SELECT c.id, c.content, c.page_number, c.section_title, f.file_name,
               ts_rank_cd(c.tsv, q.query) as rank
        FROM document_chunks c
        JOIN source_files f ON f.id = c.source_file_id,
             LATERAL (SELECT replace(plainto_tsquery('english', $1)::text, '&', '|')::tsquery as query) q
        WHERE c.subject_id = $2 AND c.user_id = $3
          AND c.source_type IN ('notes', 'textbook')
          AND c.tsv @@ q.query
          AND ($4::uuid IS NULL OR c.id IN (SELECT chunk_id FROM chunk_topic_map WHERE topic_id = $4))
        ORDER BY rank DESC
        LIMIT $5
        """,
        body.question, subject_id, user_id,
        body.topic_id, settings.ask_top_chunks,
    )

    # No matching chunks -> return without calling LLM
    if not rows:
        return {"answer": COULDNT_FIND, "citations": []}

    # Build prompt
    chunks_by_id = {}
    passage_parts = ["Passages:"]
    for r in rows:
        cid = str(r["id"])
        chunks_by_id[cid] = {
            "file_name": r["file_name"],
            "page_number": r["page_number"],
            "section_title": r["section_title"],
        }
        section = r["section_title"] or "N/A"
        passage_parts.append(
            f'[chunk_id: {cid} | file: {r["file_name"]} | page: {r["page_number"]} | section: {section}]'
        )
        passage_parts.append(r["content"])
        passage_parts.append("")

    passage_parts.append(f"Question: {body.question}")
    passage_parts.append('Return JSON: {"answer":"","used_chunk_ids":[""]}')
    user_prompt = "\n".join(passage_parts)

    # Call LLM
    from pydantic import BaseModel

    class AskOutput(BaseModel):
        answer: str
        used_chunk_ids: list[str] = []

    try:
        llm = GeminiClient()
        result = await llm.generate_json(
            system=ASK_SYSTEM,
            user=user_prompt,
            schema=AskOutput,
            temperature=0.0,
            max_retries=1,
        )
    except Exception:
        return {"answer": COULDNT_FIND, "citations": []}

    # Validate used_chunk_ids
    valid_ids = [cid for cid in result.used_chunk_ids if cid in chunks_by_id]

    if not valid_ids or not result.answer.strip():
        return {"answer": COULDNT_FIND, "citations": []}

    # Build citations from DB metadata
    citations = []
    for cid in valid_ids:
        meta = chunks_by_id[cid]
        citations.append({
            "chunk_id": cid,
            "file_name": meta["file_name"],
            "page_number": meta["page_number"],
            "section_title": meta["section_title"],
        })

    return {"answer": result.answer, "citations": citations}

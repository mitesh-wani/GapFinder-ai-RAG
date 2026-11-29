"""
Quiz API routes — start, poll, submit, result, list attempts.
"""

import json
from datetime import datetime, timezone
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException

from app.api.deps import get_user_id
from app.core.db import get_pool
from app.schemas.quiz import QuizStartRequest, QuizSubmitRequest
from app.services.quiz_generator import generate_attempt
from app.services.grading import points_for, score_topic, AnswerRow
from app.services.reason_builder import build_reason

router = APIRouter(prefix="/api/v1", tags=["quiz"])


@router.post("/subjects/{subject_id}/quizzes", status_code=202)
async def start_quiz(
    subject_id: str,
    body: QuizStartRequest,
    bg: BackgroundTasks,
    user_id: str = Depends(get_user_id),
):
    """Start quiz generation. Returns attempt_id immediately."""
    pool = get_pool()

    # Verify subject ownership
    subject = await pool.fetchrow(
        "SELECT id, pipeline_status FROM subjects WHERE id = $1 AND user_id = $2",
        subject_id, user_id,
    )
    if not subject:
        raise HTTPException(404, {"error": {"code": "NOT_FOUND", "message": "Subject not found."}})

    if subject["pipeline_status"] == "processing":
        raise HTTPException(409, {"error": {"code": "PIPELINE_BUSY", "message": "Subject is still processing."}})

    # Diagnostic mode requires unit_name
    if body.mode == "diagnostic":
        if not body.unit_name:
            raise HTTPException(400, {"error": {"code": "VALIDATION_ERROR", "message": "unit_name is required for diagnostic mode."}})
        has_material = await pool.fetchval(
            """
            SELECT 1 FROM syllabus_topics t
            WHERE t.subject_id = $1 AND t.user_id = $2 AND t.unit_name = $3
              AND EXISTS (
                SELECT 1 FROM chunk_topic_map m
                JOIN document_chunks c ON c.id = m.chunk_id
                WHERE m.topic_id = t.id AND c.source_type IN ('notes', 'textbook')
              )
            LIMIT 1
            """,
            subject_id, user_id, body.unit_name,
        )
        if not has_material:
            raise HTTPException(400, {"error": {"code": "NO_TOPICS", "message": "None of the topics in this chapter have notes or textbook material yet."}})

    # Create attempt
    row = await pool.fetchrow(
        """
        INSERT INTO quiz_attempts (user_id, subject_id, mode, unit_name, status)
        VALUES ($1, $2, $3, $4, 'generating')
        RETURNING id
        """,
        user_id, subject_id, body.mode, body.unit_name,
    )
    attempt_id = str(row["id"])

    # Run generation in background
    bg.add_task(
        generate_attempt, attempt_id, subject_id, user_id,
        body.mode, body.unit_name, body.topic_ids,
    )

    return {"attempt_id": attempt_id}


@router.get("/subjects/{subject_id}/quizzes")
async def list_attempts(subject_id: str, user_id: str = Depends(get_user_id)):
    """List quiz attempts for a subject."""
    pool = get_pool()

    # Verify ownership
    subject = await pool.fetchrow(
        "SELECT id FROM subjects WHERE id = $1 AND user_id = $2", subject_id, user_id
    )
    if not subject:
        raise HTTPException(404, {"error": {"code": "NOT_FOUND", "message": "Subject not found."}})

    rows = await pool.fetch(
        """
        SELECT a.id, a.mode, a.unit_name, a.status, a.created_at, a.submitted_at,
               CASE WHEN a.status = 'submitted' THEN
                 (SELECT ROUND(SUM(ts.score * ts.num_questions) / NULLIF(SUM(ts.num_questions), 0), 4)
                  FROM topic_scores ts WHERE ts.attempt_id = a.id)
               END as overall_score
        FROM quiz_attempts a
        WHERE a.subject_id = $1 AND a.user_id = $2
        ORDER BY a.created_at DESC
        """,
        subject_id, user_id,
    )

    return [
        {
            "attempt_id": str(r["id"]),
            "mode": r["mode"],
            "unit_name": r["unit_name"],
            "status": r["status"],
            "overall_score": float(r["overall_score"]) if r["overall_score"] is not None else None,
            "created_at": r["created_at"].isoformat(),
            "submitted_at": r["submitted_at"].isoformat() if r["submitted_at"] else None,
        }
        for r in rows
    ]


@router.get("/quizzes/{attempt_id}")
async def get_attempt(attempt_id: str, user_id: str = Depends(get_user_id)):
    """Get attempt status. When ready, returns questions without answers."""
    pool = get_pool()

    attempt = await pool.fetchrow(
        "SELECT * FROM quiz_attempts WHERE id = $1 AND user_id = $2",
        attempt_id, user_id,
    )
    if not attempt:
        raise HTTPException(404, {"error": {"code": "NOT_FOUND", "message": "Attempt not found."}})

    result = {
        "attempt_id": str(attempt["id"]),
        "status": attempt["status"],
        "mode": attempt["mode"],
        "unit_name": attempt["unit_name"],
        "warning": attempt["error"] if attempt["status"] == "ready" else None,
    }

    if attempt["status"] in ("ready", "submitted"):
        # Return questions in position order (without answers)
        rows = await pool.fetch(
            """
            SELECT qa.position, qq.id as question_id, qq.topic_id, qq.topic_name,
                   qq.chapter_name, qq.question_text, qq.options
            FROM quiz_answers qa
            JOIN quiz_questions qq ON qq.id = qa.question_id
            WHERE qa.attempt_id = $1
            ORDER BY qa.position
            """,
            attempt_id,
        )
        result["questions"] = [
            {
                "question_id": str(r["question_id"]),
                "position": r["position"],
                "topic_id": str(r["topic_id"]),
                "topic_name": r["topic_name"],
                "chapter_name": r["chapter_name"],
                "question_text": r["question_text"],
                "options": json.loads(r["options"]) if isinstance(r["options"], str) else r["options"],
            }
            for r in rows
        ]

    if attempt["status"] == "failed":
        result["error"] = attempt["error"]

    return result


@router.post("/quizzes/{attempt_id}/submit")
async def submit_quiz(
    attempt_id: str,
    body: QuizSubmitRequest,
    user_id: str = Depends(get_user_id),
):
    """Submit quiz answers. Grades and updates mastery."""
    pool = get_pool()

    attempt = await pool.fetchrow(
        "SELECT * FROM quiz_attempts WHERE id = $1 AND user_id = $2",
        attempt_id, user_id,
    )
    if not attempt:
        raise HTTPException(404, {"error": {"code": "NOT_FOUND", "message": "Attempt not found."}})

    if attempt["status"] == "submitted":
        raise HTTPException(409, {"error": {"code": "ALREADY_SUBMITTED", "message": "This quiz was already submitted."}})

    if attempt["status"] != "ready":
        raise HTTPException(400, {"error": {"code": "VALIDATION_ERROR", "message": "Quiz is not ready for submission."}})

    # Get all answer rows for this attempt
    answer_rows = await pool.fetch(
        """
        SELECT qa.id, qa.question_id, qq.correct_index, qq.topic_id,
               qq.section_title, qq.topic_name
        FROM quiz_answers qa
        JOIN quiz_questions qq ON qq.id = qa.question_id
        WHERE qa.attempt_id = $1
        """,
        attempt_id,
    )

    # Build lookup from submitted answers
    submitted = {a.question_id: a for a in body.answers}

    # Validate: every question must be answered
    for row in answer_rows:
        qid = str(row["question_id"])
        if qid not in submitted:
            raise HTTPException(400, {"error": {"code": "VALIDATION_ERROR", "message": "Please answer all questions."}})

    # Grade each answer and update DB
    topic_answers: dict[str, list] = {}  # topic_id -> list of (AnswerRow, section_title, is_unsure_correct)

    for row in answer_rows:
        qid = str(row["question_id"])
        sub = submitted[qid]
        is_correct = sub.selected_index == row["correct_index"]

        # Update the answer row
        await pool.execute(
            """
            UPDATE quiz_answers
            SET selected_index = $1, confident = $2, is_correct = $3
            WHERE id = $4
            """,
            sub.selected_index, sub.confident, is_correct, str(row["id"]),
        )

        # Group by topic
        tid = str(row["topic_id"])
        if tid not in topic_answers:
            topic_answers[tid] = {"answers": [], "sections": [], "topic_name": row["topic_name"]}

        topic_answers[tid]["answers"].append(AnswerRow(is_correct, sub.confident))

        # Track missed/unsure sections for reason builder
        if not is_correct or (is_correct and not sub.confident):
            topic_answers[tid]["sections"].append(row["section_title"])

    # Score each topic and save
    total_points = 0.0
    total_questions = 0
    total_correct = 0
    topic_results = []

    for tid, data in topic_answers.items():
        result = score_topic(data["answers"])
        unsure_correct = sum(1 for a in data["answers"] if a.is_correct and not a.confident)

        reason = build_reason(
            result.status, result.num_questions, result.num_correct,
            unsure_correct, data["sections"],
        )

        # Save to topic_scores
        await pool.execute(
            """
            INSERT INTO topic_scores (attempt_id, topic_id, user_id, num_questions, num_correct, score, status, reason)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
            ON CONFLICT (attempt_id, topic_id) DO UPDATE
              SET num_questions=$4, num_correct=$5, score=$6, status=$7, reason=$8
            """,
            attempt_id, tid, user_id, result.num_questions, result.num_correct,
            result.score, result.status, reason,
        )

        # Update syllabus_topics with latest status
        await pool.execute(
            """
            UPDATE syllabus_topics
            SET mastery_score = $1, status = $2
            WHERE id = $3 AND user_id = $4
            """,
            result.score, result.status, tid, user_id,
        )

        total_points += sum(points_for(a.is_correct, a.confident) for a in data["answers"])
        total_questions += result.num_questions
        total_correct += result.num_correct

        topic_results.append({
            "topic_id": tid,
            "topic_name": data["topic_name"],
            "score": result.score,
            "status": result.status,
            "reason": reason,
        })

    # Mark attempt as submitted
    overall = round(total_points / total_questions, 4) if total_questions else 0.0
    await pool.execute(
        "UPDATE quiz_attempts SET status = 'submitted', submitted_at = $1 WHERE id = $2",
        datetime.now(timezone.utc), attempt_id,
    )

    return await _build_result_response(attempt_id, user_id, overall, total_correct, total_questions, topic_results)


@router.get("/quizzes/{attempt_id}/result")
async def get_result(attempt_id: str, user_id: str = Depends(get_user_id)):
    """Get full quiz result with explanations and citations (after submit only)."""
    pool = get_pool()

    attempt = await pool.fetchrow(
        "SELECT * FROM quiz_attempts WHERE id = $1 AND user_id = $2",
        attempt_id, user_id,
    )
    if not attempt:
        raise HTTPException(404, {"error": {"code": "NOT_FOUND", "message": "Attempt not found."}})

    if attempt["status"] != "submitted":
        raise HTTPException(409, {"error": {"code": "NOT_SUBMITTED", "message": "Quiz has not been submitted yet."}})

    # Get topic scores
    topic_rows = await pool.fetch(
        "SELECT * FROM topic_scores WHERE attempt_id = $1", attempt_id
    )
    topic_results = [
        {
            "topic_id": str(r["topic_id"]),
            "score": float(r["score"]),
            "status": r["status"],
            "reason": r["reason"],
        }
        for r in topic_rows
    ]

    # Overall score
    total_q = sum(r["num_questions"] for r in topic_rows)
    total_c = sum(r["num_correct"] for r in topic_rows)
    # Need to recalc from answers for weighted score
    answers_rows = await pool.fetch(
        """
        SELECT qa.selected_index, qa.confident, qa.is_correct
        FROM quiz_answers qa WHERE qa.attempt_id = $1
        """,
        attempt_id,
    )
    total_points = sum(
        points_for(r["is_correct"], r["confident"]) for r in answers_rows
    )
    overall = round(total_points / len(answers_rows), 4) if answers_rows else 0.0

    # Add topic_name from syllabus_topics
    for tr in topic_results:
        name_row = await pool.fetchrow(
            "SELECT topic_name FROM syllabus_topics WHERE id = $1", tr["topic_id"]
        )
        tr["topic_name"] = name_row["topic_name"] if name_row else ""

    return await _build_result_response(attempt_id, user_id, overall, total_c, total_q, topic_results)


async def _build_result_response(
    attempt_id: str, user_id: str,
    overall: float, correct: int, total: int,
    topic_results: list[dict],
):
    """Build the full result JSON with per-question details."""
    pool = get_pool()

    # Get detailed question results
    rows = await pool.fetch(
        """
        SELECT qa.position, qa.selected_index, qa.confident, qa.is_correct,
               qq.id as question_id, qq.question_text, qq.options, qq.correct_index,
               qq.explanation, qq.evidence_quote, qq.topic_id, qq.topic_name,
               qq.source_chunk_id, qq.source_file_name, qq.page_number, qq.section_title
        FROM quiz_answers qa
        JOIN quiz_questions qq ON qq.id = qa.question_id
        WHERE qa.attempt_id = $1
        ORDER BY qa.position
        """,
        attempt_id,
    )

    # Get file_id for each chunk
    questions = []
    for r in rows:
        # Look up file_id from the chunk
        chunk_row = await pool.fetchrow(
            "SELECT source_file_id FROM document_chunks WHERE id = $1", str(r["source_chunk_id"])
        )
        file_id = str(chunk_row["source_file_id"]) if chunk_row else None

        questions.append({
            "question_id": str(r["question_id"]),
            "question_text": r["question_text"],
            "options": json.loads(r["options"]) if isinstance(r["options"], str) else r["options"],
            "selected_index": r["selected_index"],
            "correct_index": r["correct_index"],
            "is_correct": r["is_correct"],
            "confident": r["confident"],
            "explanation": r["explanation"],
            "evidence_quote": r["evidence_quote"],
            "citation": {
                "file_id": file_id,
                "file_name": r["source_file_name"],
                "page_number": r["page_number"],
                "section_title": r["section_title"],
                "chunk_id": str(r["source_chunk_id"]),
            },
        })

    return {
        "attempt_id": attempt_id,
        "overall_score": overall,
        "correct": correct,
        "total": total,
        "topics": topic_results,
        "questions": questions,
    }

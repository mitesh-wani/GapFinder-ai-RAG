"""
Dashboard routes — readiness score, attempt history, topic history.
"""

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_user_id
from app.core.db import get_pool
from app.services.dashboard import readiness, ReadinessTopic

router = APIRouter(prefix="/api/v1", tags=["dashboard"])


@router.get("/subjects/{subject_id}/dashboard")
async def get_dashboard(subject_id: str, user_id: str = Depends(get_user_id)):
    """Full dashboard data: readiness, counts, attempts, topic history."""
    pool = get_pool()

    # Verify ownership
    subject = await pool.fetchrow(
        "SELECT id FROM subjects WHERE id = $1 AND user_id = $2", subject_id, user_id
    )
    if not subject:
        raise HTTPException(404, {"error": {"code": "NOT_FOUND", "message": "Subject not found."}})

    # Get topics for readiness calc
    topic_rows = await pool.fetch(
        "SELECT exam_value, mastery_score, status FROM syllabus_topics WHERE subject_id = $1 AND user_id = $2",
        subject_id, user_id,
    )

    topics = [
        ReadinessTopic(
            exam_value=float(r["exam_value"]),
            mastery_score=float(r["mastery_score"]) if r["mastery_score"] is not None else None,
        )
        for r in topic_rows
    ]
    readiness_score = readiness(topics)

    # Counts
    counts = {"weak": 0, "medium": 0, "strong": 0, "untested": 0}
    for r in topic_rows:
        s = r["status"]
        if s == "WEAK":
            counts["weak"] += 1
        elif s == "SHAKY":
            counts["medium"] += 1
        elif s == "MASTERED":
            counts["strong"] += 1
        else:
            counts["untested"] += 1

    # Attempt history
    attempt_rows = await pool.fetch(
        """
        SELECT a.id as attempt_id, a.created_at, a.mode,
               SUM(ts.score * ts.num_questions) / NULLIF(SUM(ts.num_questions), 0) as overall_score
        FROM quiz_attempts a
        JOIN topic_scores ts ON ts.attempt_id = a.id
        WHERE a.subject_id = $1 AND a.user_id = $2 AND a.status = 'submitted'
        GROUP BY a.id
        ORDER BY a.created_at
        """,
        subject_id, user_id,
    )

    attempts = [
        {
            "attempt_id": str(r["attempt_id"]),
            "date": r["created_at"].isoformat(),
            "mode": r["mode"],
            "overall_score": round(float(r["overall_score"]), 4) if r["overall_score"] is not None else 0,
        }
        for r in attempt_rows
    ]

    # Topic history (score per topic across attempts)
    history_rows = await pool.fetch(
        """
        SELECT t.id as topic_id, t.topic_name, ts.score, a.created_at,
               ROW_NUMBER() OVER (PARTITION BY ts.topic_id ORDER BY a.created_at) as attempt_no
        FROM topic_scores ts
        JOIN quiz_attempts a ON a.id = ts.attempt_id
        JOIN syllabus_topics t ON t.id = ts.topic_id
        WHERE a.subject_id = $1 AND a.user_id = $2 AND a.status = 'submitted'
        ORDER BY t.topic_order, a.created_at
        """,
        subject_id, user_id,
    )

    # Group by topic
    topic_history = {}
    for r in history_rows:
        tid = str(r["topic_id"])
        if tid not in topic_history:
            topic_history[tid] = {"topic_name": r["topic_name"], "points": []}
        topic_history[tid]["points"].append({
            "attempt_no": r["attempt_no"],
            "score": round(float(r["score"]), 4),
        })

    return {
        "readiness": readiness_score,
        "counts": counts,
        "attempts": attempts,
        "topic_history": list(topic_history.values()),
    }

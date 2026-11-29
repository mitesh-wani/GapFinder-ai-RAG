"""
Gap report + plan settings + revision routes.
"""

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_user_id
from app.core.db import get_pool
from app.schemas.quiz import PlanSettingsRequest

router = APIRouter(prefix="/api/v1", tags=["gap"])


# --- Label mapping ---
LABEL_MAP = {"WEAK": "Weak", "SHAKY": "Medium", "MASTERED": "Strong", "UNTESTED": "Not tested"}


@router.get("/subjects/{subject_id}/gap-report")
async def get_gap_report(subject_id: str, user_id: str = Depends(get_user_id)):
    """Gap report: all topics grouped by status with reason text."""
    pool = get_pool()

    # Verify ownership
    subject = await pool.fetchrow(
        "SELECT id FROM subjects WHERE id = $1 AND user_id = $2", subject_id, user_id
    )
    if not subject:
        raise HTTPException(404, {"error": {"code": "NOT_FOUND", "message": "Subject not found."}})

    rows = await pool.fetch(
        """
        SELECT t.id, t.unit_order, t.unit_name, t.topic_order, t.topic_name,
               t.status, t.mastery_score, t.exam_value, t.pyq_total_marks, t.pyq_frequency,
               ls.reason, ls.attempt_id,
               EXISTS (
                 SELECT 1 FROM chunk_topic_map m
                 JOIN document_chunks c ON c.id = m.chunk_id
                 WHERE m.topic_id = t.id AND c.source_type IN ('notes', 'textbook')
               ) as has_material
        FROM syllabus_topics t
        LEFT JOIN LATERAL (
          SELECT ts.reason, ts.attempt_id FROM topic_scores ts
          JOIN quiz_attempts a ON a.id = ts.attempt_id
          WHERE ts.topic_id = t.id ORDER BY a.created_at DESC LIMIT 1
        ) ls ON true
        WHERE t.subject_id = $1 AND t.user_id = $2
        ORDER BY t.unit_order, t.topic_order
        """,
        subject_id, user_id,
    )

    # Count statuses
    counts = {"weak": 0, "medium": 0, "strong": 0, "untested": 0}
    topics = []
    for r in rows:
        status = r["status"]
        if status == "WEAK":
            counts["weak"] += 1
        elif status == "SHAKY":
            counts["medium"] += 1
        elif status == "MASTERED":
            counts["strong"] += 1
        else:
            counts["untested"] += 1

        topics.append({
            "topic_id": str(r["id"]),
            "unit_name": r["unit_name"],
            "topic_name": r["topic_name"],
            "status": status,
            "label": LABEL_MAP.get(status, status),
            "score": float(r["mastery_score"]) if r["mastery_score"] is not None else None,
            "reason": r["reason"] or ("Not tested yet" if status == "UNTESTED" else None),
            "exam_value": float(r["exam_value"]),
            "has_material": r["has_material"],
            "last_attempt_id": str(r["attempt_id"]) if r["attempt_id"] else None,
        })

    tested = sum(1 for t in topics if t["status"] != "UNTESTED")

    return {
        "counts": counts,
        "tested": tested,
        "total": len(topics),
        "topics": topics,
    }


@router.patch("/subjects/{subject_id}/plan-settings")
async def update_plan_settings(
    subject_id: str,
    body: PlanSettingsRequest,
    user_id: str = Depends(get_user_id),
):
    """Update study plan settings (days + hours per day)."""
    pool = get_pool()

    result = await pool.execute(
        """
        UPDATE subjects SET plan_days = $1, plan_hours_per_day = $2
        WHERE id = $3 AND user_id = $4
        """,
        body.plan_days, body.plan_hours_per_day, subject_id, user_id,
    )

    if result == "UPDATE 0":
        raise HTTPException(404, {"error": {"code": "NOT_FOUND", "message": "Subject not found."}})

    return {"ok": True}


@router.get("/subjects/{subject_id}/plan")
async def get_plan(subject_id: str, user_id: str = Depends(get_user_id)):
    """Calculate and return revision plan (computed fresh each time)."""
    pool = get_pool()

    subject = await pool.fetchrow(
        "SELECT id, plan_days, plan_hours_per_day FROM subjects WHERE id = $1 AND user_id = $2",
        subject_id, user_id,
    )
    if not subject:
        raise HTTPException(404, {"error": {"code": "NOT_FOUND", "message": "Subject not found."}})

    days = subject["plan_days"] or 5
    hours = float(subject["plan_hours_per_day"] or 2)

    # Get all topics with material info
    rows = await pool.fetch(
        """
        SELECT t.id, t.topic_name, t.unit_name, t.status, t.mastery_score,
               t.exam_value, t.pyq_total_marks, t.pyq_frequency,
               EXISTS (
                 SELECT 1 FROM chunk_topic_map m
                 JOIN document_chunks c ON c.id = m.chunk_id
                 WHERE m.topic_id = t.id AND c.source_type IN ('notes', 'textbook')
               ) as has_material
        FROM syllabus_topics t
        WHERE t.subject_id = $1 AND t.user_id = $2
        ORDER BY t.unit_order, t.topic_order
        """,
        subject_id, user_id,
    )

    from app.services.planner import build_plan, PlanTopic

    topics = [
        PlanTopic(
            topic_id=str(r["id"]),
            topic_name=r["topic_name"],
            unit_name=r["unit_name"],
            status=r["status"],
            mastery=float(r["mastery_score"]) if r["mastery_score"] is not None else None,
            exam_value=float(r["exam_value"]),
            pyq_total_marks=float(r["pyq_total_marks"]),
            pyq_frequency=r["pyq_frequency"],
            has_material=r["has_material"],
        )
        for r in rows
    ]

    plan = build_plan(topics, days, hours)

    # Serialize
    return {
        "settings": {"plan_days": days, "plan_hours_per_day": hours},
        "days": [
            {
                "day": d.day,
                "total_minutes": d.total_minutes,
                "items": [
                    {
                        "topic_id": item.topic_id,
                        "topic_name": item.topic_name,
                        "unit_name": item.unit_name,
                        "status": item.status,
                        "minutes": item.minutes,
                        "priority": item.priority,
                        "why": item.why,
                    }
                    for item in d.items
                ],
            }
            for d in plan.days
        ],
        "dropped": plan.dropped,
        "no_material": plan.no_material,
        "summary": plan.summary,
    }

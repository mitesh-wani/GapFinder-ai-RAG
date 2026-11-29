"""
Teacher/class routes — create class, join, heatmap, brief.
"""

import random
import string

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_user_id
from app.core.config import settings
from app.core.db import get_pool
from app.schemas.quiz import CreateClassRequest, JoinClassRequest

router = APIRouter(prefix="/api/v1", tags=["classes"])

# Characters for join code (exclude 0, O, 1, I)
JOIN_CODE_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def make_join_code() -> str:
    """Generate a random join code."""
    return "".join(random.choices(JOIN_CODE_CHARS, k=settings.class_join_code_len))


async def _require_teacher(user_id: str):
    """Check that the user has teacher role. Raises 403 if not."""
    pool = get_pool()
    row = await pool.fetchrow("SELECT role FROM profiles WHERE id = $1", user_id)
    if not row or row["role"] != "teacher":
        raise HTTPException(403, {"error": {"code": "FORBIDDEN", "message": "Teacher access required."}})


@router.post("/classes")
async def create_class(body: CreateClassRequest, user_id: str = Depends(get_user_id)):
    """Teacher creates a class with an auto-generated join code."""
    await _require_teacher(user_id)
    pool = get_pool()

    # Generate unique join code (retry up to 5 times)
    for _ in range(5):
        code = make_join_code()
        try:
            row = await pool.fetchrow(
                """
                INSERT INTO classes (teacher_id, name, join_code)
                VALUES ($1, $2, $3)
                RETURNING id, name, join_code
                """,
                user_id, body.name, code,
            )
            return {"id": str(row["id"]), "name": row["name"], "join_code": row["join_code"]}
        except Exception:
            continue

    raise HTTPException(500, {"error": {"code": "INTERNAL", "message": "Could not generate join code."}})


@router.get("/classes")
async def list_classes(user_id: str = Depends(get_user_id)):
    """List classes for a teacher."""
    await _require_teacher(user_id)
    pool = get_pool()

    rows = await pool.fetch(
        """
        SELECT c.id, c.name, c.join_code, c.created_at,
               (SELECT COUNT(DISTINCT s.id) FROM subjects s WHERE s.class_id = c.id) as students
        FROM classes c
        WHERE c.teacher_id = $1
        ORDER BY c.created_at DESC
        """,
        user_id,
    )

    return [
        {
            "id": str(r["id"]),
            "name": r["name"],
            "join_code": r["join_code"],
            "students": r["students"],
            "created_at": r["created_at"].isoformat(),
        }
        for r in rows
    ]


@router.post("/classes/join")
async def join_class(body: JoinClassRequest, user_id: str = Depends(get_user_id)):
    """Student joins a class with a join code."""
    pool = get_pool()

    # Find the class
    cls = await pool.fetchrow(
        "SELECT id, name FROM classes WHERE join_code = $1", body.join_code.upper()
    )
    if not cls:
        raise HTTPException(404, {"error": {"code": "NOT_FOUND", "message": "Invalid join code."}})

    # Check subject ownership and not already joined
    subject = await pool.fetchrow(
        "SELECT id, class_id FROM subjects WHERE id = $1 AND user_id = $2",
        body.subject_id, user_id,
    )
    if not subject:
        raise HTTPException(404, {"error": {"code": "NOT_FOUND", "message": "Subject not found."}})

    if subject["class_id"] is not None:
        raise HTTPException(409, {"error": {"code": "ALREADY_JOINED", "message": "Subject is already in a class."}})

    # Link subject to class
    await pool.execute(
        "UPDATE subjects SET class_id = $1 WHERE id = $2", str(cls["id"]), body.subject_id
    )

    return {"class_name": cls["name"]}


@router.get("/classes/{class_id}/heatmap")
async def get_heatmap(class_id: str, user_id: str = Depends(get_user_id)):
    """Teacher gets topic heatmap for their class."""
    pool = get_pool()

    # Verify teacher owns this class
    cls = await pool.fetchrow(
        "SELECT id FROM classes WHERE id = $1 AND teacher_id = $2", class_id, user_id
    )
    if not cls:
        raise HTTPException(404, {"error": {"code": "NOT_FOUND", "message": "Class not found."}})

    # Student count
    student_count = await pool.fetchval(
        "SELECT COUNT(DISTINCT id) FROM subjects WHERE class_id = $1", class_id
    )

    # Heatmap data
    rows = await pool.fetch(
        """
        SELECT lower(trim(t.topic_name)) as topic_key,
               min(t.topic_name) as topic_name,
               min(t.unit_name) as unit_name,
               COUNT(*) FILTER (WHERE t.status <> 'UNTESTED') as students_tested,
               COUNT(*) FILTER (WHERE t.status = 'WEAK') as students_weak,
               AVG(t.mastery_score) FILTER (WHERE t.status <> 'UNTESTED') as avg_score
        FROM syllabus_topics t
        JOIN subjects s ON s.id = t.subject_id
        WHERE s.class_id = $1
        GROUP BY lower(trim(t.topic_name))
        """,
        class_id,
    )

    tiles = []
    for r in rows:
        tested = r["students_tested"]
        weak = r["students_weak"]
        pct_weak = round(weak / tested, 2) if tested > 0 else None

        # Color: green < 0.3, amber 0.3-0.6, red > 0.6, grey if null
        if pct_weak is None:
            color = "grey"
        elif pct_weak < 0.3:
            color = "green"
        elif pct_weak <= 0.6:
            color = "amber"
        else:
            color = "red"

        tiles.append({
            "topic_name": r["topic_name"],
            "unit_name": r["unit_name"],
            "students_tested": tested,
            "students_weak": weak,
            "pct_weak": pct_weak,
            "avg_score": round(float(r["avg_score"]), 2) if r["avg_score"] is not None else None,
            "color": color,
        })

    # Sort by pct_weak desc, then students_tested desc
    tiles.sort(key=lambda t: (-(t["pct_weak"] or -1), -(t["students_tested"] or 0)))

    return {"students": student_count, "tiles": tiles}


@router.get("/classes/{class_id}/brief")
async def get_brief(class_id: str, user_id: str = Depends(get_user_id)):
    """Teacher gets a pre-lecture brief: top 3 weak topics with most-missed questions."""
    pool = get_pool()

    cls = await pool.fetchrow(
        "SELECT id FROM classes WHERE id = $1 AND teacher_id = $2", class_id, user_id
    )
    if not cls:
        raise HTTPException(404, {"error": {"code": "NOT_FOUND", "message": "Class not found."}})

    # Get top 3 weak topics from the heatmap
    rows = await pool.fetch(
        """
        SELECT lower(trim(t.topic_name)) as topic_key,
               min(t.topic_name) as topic_name,
               COUNT(*) FILTER (WHERE t.status <> 'UNTESTED') as students_tested,
               COUNT(*) FILTER (WHERE t.status = 'WEAK') as students_weak
        FROM syllabus_topics t
        JOIN subjects s ON s.id = t.subject_id
        WHERE s.class_id = $1
        GROUP BY lower(trim(t.topic_name))
        HAVING COUNT(*) FILTER (WHERE t.status <> 'UNTESTED') > 0
        ORDER BY COUNT(*) FILTER (WHERE t.status = 'WEAK')::float
                 / COUNT(*) FILTER (WHERE t.status <> 'UNTESTED') DESC
        LIMIT 3
        """,
        class_id,
    )

    bullets = []
    for r in rows:
        tested = r["students_tested"]
        weak = r["students_weak"]
        pct = round(100 * weak / tested) if tested > 0 else 0
        topic_key = r["topic_key"]

        # Find most-missed question for this topic
        missed = await pool.fetch(
            """
            SELECT q.question_text, COUNT(*) as wrong_count
            FROM quiz_answers a
            JOIN quiz_questions q ON q.id = a.question_id
            JOIN quiz_attempts at ON at.id = a.attempt_id
            JOIN subjects s ON s.id = at.subject_id
            WHERE s.class_id = $1 AND a.is_correct = false
              AND lower(trim(q.topic_name)) = $2
            GROUP BY q.id
            ORDER BY wrong_count DESC
            LIMIT 1
            """,
            class_id, topic_key,
        )

        if missed:
            bullet = f"{pct}% of the class struggled with {r['topic_name']}. Most missed: {missed[0]['question_text']}"
        else:
            bullet = f"{pct}% of the class struggled with {r['topic_name']}."

        bullets.append(bullet)

    return {"bullets": bullets, "source": "template"}

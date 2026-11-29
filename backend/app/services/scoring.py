"""
Exam Value scoring.

ExamValue = w_m * (TotalMarks / MaxTopicMarks) + w_f * (Appearances / TotalPapers)

- w_m = 0.6, w_f = 0.4 (from env, must sum to 1.0)
- Guards against division by zero
- Result is always within 0..1
"""

import logging
from app.core.config import settings
from app.core.db import get_pool

logger = logging.getLogger("gapfinder")


async def compute_exam_values(subject_id: str, user_id: str):
    """
    Compute and store Exam Value for all topics in a subject.

    Reads PYQ aggregates and writes exam_value to syllabus_topics.
    """
    pool = get_pool()
    w_m = settings.exam_w_marks
    w_f = settings.exam_w_freq

    # Get all topics with their PYQ aggregates
    topics = await pool.fetch(
        """
        SELECT id, pyq_total_marks, pyq_frequency
        FROM syllabus_topics
        WHERE subject_id = $1 AND user_id = $2
        """,
        subject_id, user_id,
    )

    if not topics:
        return

    # Find the max marks across all topics (for normalization)
    max_marks = max((float(t["pyq_total_marks"]) for t in topics), default=0)

    # Count total PYQ papers
    total_papers_row = await pool.fetchrow(
        "SELECT count(*) as cnt FROM source_files WHERE subject_id = $1 AND source_type = 'pyq'",
        subject_id,
    )
    total_papers = total_papers_row["cnt"] if total_papers_row else 0

    # Compute exam_value for each topic
    for topic in topics:
        total_marks = float(topic["pyq_total_marks"])
        frequency = int(topic["pyq_frequency"])

        # Guard divisions by zero
        marks_term = (total_marks / max_marks) if max_marks > 0 else 0
        freq_term = (frequency / total_papers) if total_papers > 0 else 0

        exam_value = w_m * marks_term + w_f * freq_term

        # Clamp to 0..1
        exam_value = max(0.0, min(1.0, exam_value))

        await pool.execute(
            "UPDATE syllabus_topics SET exam_value = $1 WHERE id = $2",
            exam_value, topic["id"],
        )

    logger.info(
        f"Exam values computed for {len(topics)} topics",
        extra={"subject_id": subject_id, "step": "scoring"},
    )

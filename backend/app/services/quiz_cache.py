"""
Topic-level cache for quiz questions.

Stores generated questions per topic so repeat requests
(e.g. page refresh, retry) skip the LLM call entirely.
"""

import json
from datetime import datetime, timezone, timedelta

from app.core.db import get_pool
from app.core.config import settings


async def get_cached_questions(topic_id: str) -> list[dict] | None:
    """Return cached questions if they exist and are fresh, else None."""
    pool = get_pool()
    row = await pool.fetchrow(
        "SELECT questions, generated_at FROM quiz_topic_cache WHERE topic_id = $1",
        topic_id,
    )
    if not row:
        return None

    age = datetime.now(timezone.utc) - row["generated_at"]
    if age > timedelta(minutes=settings.quiz_cache_ttl_minutes):
        # stale — drop it
        await pool.execute(
            "DELETE FROM quiz_topic_cache WHERE topic_id = $1", topic_id
        )
        return None

    # row["questions"] is already a JSON list from asyncpg
    qs = row["questions"]
    if isinstance(qs, str):
        qs = json.loads(qs)
    return qs


async def set_cached_questions(topic_id: str, questions: list[dict]) -> None:
    """Upsert the cache for a topic."""
    pool = get_pool()
    await pool.execute(
        """
        INSERT INTO quiz_topic_cache (topic_id, questions, generated_at)
        VALUES ($1, $2::jsonb, now())
        ON CONFLICT (topic_id) DO UPDATE
          SET questions   = EXCLUDED.questions,
              generated_at = EXCLUDED.generated_at
        """,
        topic_id,
        json.dumps(questions),
    )

"""
Matcher — FTS-based chunk-to-topic matching.

Uses PostgreSQL's match_topic_chunks() function for deterministic
SQL-based matching. No LLM involved.
"""

import logging
from app.core.db import get_pool

logger = logging.getLogger("gapfinder")


async def match_all_topics(subject_id: str, user_id: str):
    """
    For every topic in the subject, find matching chunks using FTS.
    Keeps top 8 per source_type (notes, textbook, pyq).
    Inserts results into chunk_topic_map and updates chunk_count.
    """
    pool = get_pool()

    # Get all topics for this subject
    topics = await pool.fetch(
        "SELECT id, topic_name, search_keywords FROM syllabus_topics WHERE subject_id = $1 AND user_id = $2",
        subject_id, user_id,
    )

    for topic in topics:
        topic_id = str(topic["id"])
        total_matched = 0

        # Call the SQL function to find matching chunks
        matches = await pool.fetch(
            "SELECT chunk_id, rank FROM match_topic_chunks($1, $2, 0.01)",
            subject_id, topic_id,
        )

        # Group by source_type and keep top 8 per type
        # First, get the source_type for each matched chunk
        if matches:
            chunk_ids = [str(m["chunk_id"]) for m in matches]
            ranks = {str(m["chunk_id"]): m["rank"] for m in matches}

            chunks_info = await pool.fetch(
                "SELECT id, source_type FROM document_chunks WHERE id = ANY($1::uuid[])",
                chunk_ids,
            )

            # Group by source_type
            by_type: dict[str, list[tuple[str, float]]] = {}
            for ci in chunks_info:
                cid = str(ci["id"])
                stype = ci["source_type"]
                if stype not in by_type:
                    by_type[stype] = []
                by_type[stype].append((cid, ranks.get(cid, 0)))

            # Keep top 8 per type, insert into chunk_topic_map
            for stype, items in by_type.items():
                items.sort(key=lambda x: x[1], reverse=True)
                top_items = items[:8]

                for chunk_id, rank in top_items:
                    await pool.execute(
                        """
                        INSERT INTO chunk_topic_map (chunk_id, topic_id, rank)
                        VALUES ($1, $2, $3)
                        ON CONFLICT (chunk_id, topic_id) DO UPDATE SET rank = $3
                        """,
                        chunk_id, topic_id, rank,
                    )
                    total_matched += 1

        # Update chunk_count on the topic
        await pool.execute(
            "UPDATE syllabus_topics SET chunk_count = $1 WHERE id = $2",
            total_matched, topic_id,
        )

    logger.info(
        f"Matching complete for subject {subject_id}",
        extra={"subject_id": subject_id, "step": "matching"},
    )

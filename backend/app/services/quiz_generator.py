"""
Quiz generator — creates MCQ questions from student's uploaded chunks.

Flow per topic:
1. Retrieve top 3 chunks (notes/textbook only) via SQL
2. Build LLM prompt with chunk text + metadata
3. Validate each question (grounding check)
4. Save valid questions to quiz_questions
"""

import asyncio
import logging
import random

from app.core.config import settings
from app.core.db import get_pool
from app.services.llm.gemini import GeminiClient
from app.services.grounding import validate_question, normalize
from app.schemas.quiz import LlmQuizOutput
from app.services.quiz_cache import get_cached_questions, set_cached_questions

logger = logging.getLogger("gapfinder")


SYSTEM_PROMPT = """You write multiple-choice exam questions for a student, using ONLY the source passages provided.
Rules:
1. Every question must be answerable from the passages. Never use outside knowledge.
2. Write exactly {n} question(s) about the topic "{topic_name}" (chapter: "{chapter_name}").
3. Each question has exactly 4 options. Exactly one is correct. The wrong options must be plausible but clearly wrong according to the passages.
4. "evidence_quote" must be ONE sentence copied word for word from a passage, which proves the correct answer.
5. "chunk_id" must be the id of the passage that contains the evidence_quote.
6. "explanation" is 1-2 sentences explaining why the correct option is right, in your own words, based on the passage.
7. Do not mention "the passage" or "the text" in the question or options. Do not use "all of the above" or "none of the above".
8. If the passages cannot support a good question, return {{"questions": []}}.
Vary difficulty: one conceptual question and one applied/detail question when n >= 2."""


def _build_user_prompt(chunks: list[dict], existing_texts: list[str] | None = None) -> str:
    """Build the user prompt with chunk passages."""
    parts = ["Passages:"]
    for c in chunks:
        section = c.get("section_title") or "N/A"
        parts.append(
            f'[chunk_id: {c["id"]} | file: {c["file_name"]} | page: {c["page_number"]} | section: {section}]'
        )
        parts.append(c["content"])
        parts.append("")

    if existing_texts:
        parts.append("Avoid these existing questions: " + "; ".join(existing_texts))
        parts.append("")

    parts.append(
        'Return JSON: {"questions":[{"question_text":"","options":["","","",""],'
        '"correct_index":0,"explanation":"","evidence_quote":"","chunk_id":""}]}'
    )
    return "\n".join(parts)


def _truncate_chunks(chunks: list[dict], max_chars: int) -> list[dict]:
    """Truncate combined chunk text to max_chars at a paragraph boundary."""
    total = 0
    result = []
    for c in chunks:
        content = c["content"]
        remaining = max_chars - total
        if remaining <= 0:
            break
        if len(content) > remaining:
            # Cut at paragraph boundary
            cut = content[:remaining].rfind("\n\n")
            if cut > 0:
                c = {**c, "content": content[:cut]}
            else:
                c = {**c, "content": content[:remaining]}
        result.append(c)
        total += len(c["content"])
    return result


def _shuffle_options(q: dict) -> dict:
    """Shuffle options and update correct_index to avoid LLM position bias."""
    pairs = [(opt, i == q["correct_index"]) for i, opt in enumerate(q["options"])]
    random.shuffle(pairs)
    new_options = [p[0] for p in pairs]
    new_correct = next(i for i, p in enumerate(pairs) if p[1])
    return {**q, "options": new_options, "correct_index": new_correct}


async def get_chunks_for_topic(
    topic_id: str, exclude_chunk_ids: list[str] | None = None
) -> list[dict]:
    """Retrieve top chunks for a topic from the DB (notes/textbook only)."""
    pool = get_pool()
    exclude = exclude_chunk_ids or []

    rows = await pool.fetch(
        """
        SELECT c.id, c.content, c.page_number, c.section_title, c.source_type,
               f.file_name, m.rank
        FROM chunk_topic_map m
        JOIN document_chunks c ON c.id = m.chunk_id
        JOIN source_files f ON f.id = c.source_file_id
        WHERE m.topic_id = $1
          AND c.source_type IN ('notes', 'textbook')
          AND ($2::uuid[] IS NULL OR c.id != ALL($2::uuid[]))
        ORDER BY CASE c.source_type WHEN 'notes' THEN 1 ELSE 2 END, m.rank DESC
        LIMIT $3
        """,
        topic_id, exclude if exclude else None, settings.quiz_chunks_per_topic,
    )

    # If excluding left us with nothing, retry without exclusion
    if not rows and exclude:
        rows = await pool.fetch(
            """
            SELECT c.id, c.content, c.page_number, c.section_title, c.source_type,
                   f.file_name, m.rank
            FROM chunk_topic_map m
            JOIN document_chunks c ON c.id = m.chunk_id
            JOIN source_files f ON f.id = c.source_file_id
            WHERE m.topic_id = $1
              AND c.source_type IN ('notes', 'textbook')
            ORDER BY CASE c.source_type WHEN 'notes' THEN 1 ELSE 2 END, m.rank DESC
            LIMIT $2
            """,
            topic_id, settings.quiz_chunks_per_topic,
        )

    return [
        {
            "id": str(r["id"]),
            "content": r["content"],
            "page_number": r["page_number"],
            "section_title": r["section_title"],
            "source_type": r["source_type"],
            "file_name": r["file_name"],
        }
        for r in rows
    ]


async def _generate_for_topic(
    topic: dict,
    n_questions: int,
    llm: GeminiClient,
    is_retest: bool = False,
) -> list[dict]:
    """Generate and validate questions for one topic. Returns valid questions."""
    pool = get_pool()

    # ── Cache check: skip LLM if we already generated for this topic recently ──
    if not is_retest:
        cached = await get_cached_questions(topic["id"])
        if cached:
            logger.info(f"Cache HIT for topic {topic['topic_name']} — skipping LLM call")
            return cached[:n_questions]

    # For retest, exclude chunks already used for this topic
    exclude_ids = []
    if is_retest:
        existing = await pool.fetch(
            "SELECT source_chunk_id FROM quiz_questions WHERE topic_id = $1",
            topic["id"],
        )
        exclude_ids = [str(r["source_chunk_id"]) for r in existing]

    chunks = await get_chunks_for_topic(topic["id"], exclude_ids)
    if not chunks:
        return []

    chunks = _truncate_chunks(chunks, settings.quiz_max_chars_per_topic)
    chunks_by_id = {c["id"]: c["content"] for c in chunks}

    # Get existing question texts for this topic (to avoid duplicates)
    existing_rows = await pool.fetch(
        "SELECT question_text FROM quiz_questions WHERE topic_id = $1",
        topic["id"],
    )
    existing_texts = {normalize(r["question_text"]) for r in existing_rows}
    existing_list = [r["question_text"] for r in existing_rows] if is_retest else None

    # Build prompt
    system = SYSTEM_PROMPT.format(
        n=n_questions,
        topic_name=topic["topic_name"],
        chapter_name=topic["unit_name"],
    )
    user_prompt = _build_user_prompt(chunks, existing_list)

    # Call LLM
    try:
        result = await llm.generate_json(
            system=system,
            user=user_prompt,
            schema=LlmQuizOutput,
            temperature=0.0,
            max_retries=2,
        )
    except Exception as e:
        logger.warning(f"LLM failed for topic {topic['topic_name']}: {e}")
        return []

    # Validate each question
    valid = []
    for q in result.questions:
        q_dict = q.model_dump()
        if validate_question(q_dict, chunks_by_id, existing_texts):
            q_dict = _shuffle_options(q_dict)
            existing_texts.add(normalize(q_dict["question_text"]))
            valid.append(q_dict)

    # Retry if we got fewer than requested
    if len(valid) < n_questions:
        missing = n_questions - len(valid)
        retry_system = SYSTEM_PROMPT.format(
            n=missing,
            topic_name=topic["topic_name"],
            chapter_name=topic["unit_name"],
        )
        try:
            retry_result = await llm.generate_json(
                system=retry_system,
                user=user_prompt,
                schema=LlmQuizOutput,
                temperature=0.0,
                max_retries=1,
            )
            for q in retry_result.questions:
                q_dict = q.model_dump()
                if validate_question(q_dict, chunks_by_id, existing_texts):
                    q_dict = _shuffle_options(q_dict)
                    existing_texts.add(normalize(q_dict["question_text"]))
                    valid.append(q_dict)
        except Exception:
            pass

    # Attach DB metadata (not from LLM)
    for q_dict in valid:
        chunk_id = q_dict["chunk_id"]
        chunk_data = next((c for c in chunks if c["id"] == chunk_id), chunks[0])
        q_dict["_chapter_name"] = topic["unit_name"]
        q_dict["_topic_name"] = topic["topic_name"]
        q_dict["_topic_id"] = topic["id"]
        q_dict["_source_chunk_id"] = chunk_id
        q_dict["_source_file_name"] = chunk_data["file_name"]
        q_dict["_page_number"] = chunk_data["page_number"]
        q_dict["_section_title"] = chunk_data["section_title"]

    # ── Cache write: store generated questions so next request skips LLM ──
    if valid:
        await set_cached_questions(topic["id"], valid)

    return valid[:n_questions]


async def generate_attempt(
    attempt_id: str,
    subject_id: str,
    user_id: str,
    mode: str,
    unit_name: str | None,
    topic_ids: list[str] | None,
) -> None:
    """
    Main entry point — runs as a background task.
    Generates questions for all selected topics, saves them, creates answer rows.
    """
    pool = get_pool()
    llm = GeminiClient()

    try:
        # Determine which topics to quiz
        topics = await _select_topics(subject_id, user_id, mode, unit_name, topic_ids)

        if not topics:
            await pool.execute(
                "UPDATE quiz_attempts SET status = 'failed', error = $1 WHERE id = $2",
                "None of the topics in this chapter have notes or textbook material yet.",
                attempt_id,
            )
            return

        # Determine questions per topic
        n_per_topic = {
            "diagnostic": settings.questions_per_topic_diagnostic,
            "retest": settings.questions_per_topic_retest,
            "pulse": settings.questions_per_topic_pulse,
        }[mode]

        is_retest = mode == "retest"

        # Generate questions with concurrency limit
        semaphore = asyncio.Semaphore(settings.quiz_topic_concurrency)
        all_questions = []
        no_questions_topics = []

        async def gen_with_limit(topic):
            async with semaphore:
                return topic, await _generate_for_topic(topic, n_per_topic, llm, is_retest)

        results = await asyncio.gather(*[gen_with_limit(t) for t in topics])

        for topic, questions in results:
            if questions:
                all_questions.extend(questions)
            else:
                no_questions_topics.append(topic["topic_name"])

        # Gate B: if zero questions total, fail
        if not all_questions:
            await pool.execute(
                "UPDATE quiz_attempts SET status = 'failed', error = $1 WHERE id = $2",
                "We couldn't create questions from your material. Please try again or check that your notes cover this chapter.",
                attempt_id,
            )
            return

        # Save questions to DB
        question_ids = []
        for q in all_questions:
            row = await pool.fetchrow(
                """
                INSERT INTO quiz_questions
                  (user_id, subject_id, topic_id, source_chunk_id, chapter_name, topic_name,
                   source_file_name, page_number, section_title, question_text, options,
                   correct_index, explanation, evidence_quote)
                VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11::jsonb,$12,$13,$14)
                RETURNING id
                """,
                user_id, subject_id, q["_topic_id"], q["_source_chunk_id"],
                q["_chapter_name"], q["_topic_name"], q["_source_file_name"],
                q["_page_number"], q["_section_title"], q["question_text"],
                __import__("json").dumps(q["options"]), q["correct_index"],
                q["explanation"], q["evidence_quote"],
            )
            question_ids.append(str(row["id"]))

        # Create answer rows in shuffled order
        shuffled_indices = list(range(len(question_ids)))
        random.shuffle(shuffled_indices)

        for position, idx in enumerate(shuffled_indices, start=1):
            await pool.execute(
                """
                INSERT INTO quiz_answers (attempt_id, question_id, position)
                VALUES ($1, $2, $3)
                """,
                attempt_id, question_ids[idx], position,
            )

        # Set warning if some topics had no questions
        warning = None
        if no_questions_topics:
            warning = "Some topics were skipped because no question could be made: " + ", ".join(no_questions_topics)

        await pool.execute(
            "UPDATE quiz_attempts SET status = 'ready', error = $1 WHERE id = $2",
            warning, attempt_id,
        )

        logger.info(
            f"Quiz generated: {len(all_questions)} questions for attempt {attempt_id}",
            extra={"attempt_id": attempt_id, "mode": mode},
        )

    except Exception as e:
        logger.error(f"Quiz generation failed: {e}", extra={"attempt_id": attempt_id})
        await pool.execute(
            "UPDATE quiz_attempts SET status = 'failed', error = $1 WHERE id = $2",
            "We couldn't create questions from your material. Please try again.",
            attempt_id,
        )


async def _select_topics(
    subject_id: str, user_id: str, mode: str,
    unit_name: str | None, topic_ids: list[str] | None,
) -> list[dict]:
    """Select which topics to generate questions for based on quiz mode."""
    pool = get_pool()

    # "has study material" = has at least one notes/textbook chunk
    material_filter = """
        AND EXISTS (
            SELECT 1 FROM chunk_topic_map m
            JOIN document_chunks c ON c.id = m.chunk_id
            WHERE m.topic_id = t.id AND c.source_type IN ('notes', 'textbook')
        )
    """

    if mode == "diagnostic":
        rows = await pool.fetch(
            f"""
            SELECT t.id, t.topic_name, t.unit_name
            FROM syllabus_topics t
            WHERE t.subject_id = $1 AND t.user_id = $2 AND t.unit_name = $3
              {material_filter}
            ORDER BY t.topic_order
            """,
            subject_id, user_id, unit_name,
        )
    elif mode == "retest":
        if topic_ids:
            rows = await pool.fetch(
                f"""
                SELECT t.id, t.topic_name, t.unit_name
                FROM syllabus_topics t
                WHERE t.subject_id = $1 AND t.user_id = $2
                  AND t.id = ANY($3::uuid[])
                  {material_filter}
                ORDER BY t.topic_order
                """,
                subject_id, user_id, topic_ids,
            )
        else:
            rows = await pool.fetch(
                f"""
                SELECT t.id, t.topic_name, t.unit_name
                FROM syllabus_topics t
                WHERE t.subject_id = $1 AND t.user_id = $2
                  AND t.status IN ('WEAK', 'SHAKY')
                  {material_filter}
                ORDER BY t.mastery_score ASC NULLS FIRST
                LIMIT $3
                """,
                subject_id, user_id, settings.retest_max_topics,
            )
    else:  # pulse
        rows = await pool.fetch(
            f"""
            SELECT t.id, t.topic_name, t.unit_name
            FROM syllabus_topics t
            WHERE t.subject_id = $1 AND t.user_id = $2
              AND t.status IN ('WEAK', 'SHAKY')
              {material_filter}
            ORDER BY t.mastery_score ASC NULLS FIRST
            LIMIT $3
            """,
            subject_id, user_id, settings.pulse_topics,
        )
        # Top up with UNTESTED if fewer than pulse_topics
        if len(rows) < settings.pulse_topics:
            needed = settings.pulse_topics - len(rows)
            existing_ids = [str(r["id"]) for r in rows]
            extra = await pool.fetch(
                f"""
                SELECT t.id, t.topic_name, t.unit_name
                FROM syllabus_topics t
                WHERE t.subject_id = $1 AND t.user_id = $2
                  AND t.status = 'UNTESTED'
                  AND t.id != ALL($3::uuid[])
                  {material_filter}
                ORDER BY random()
                LIMIT $4
                """,
                subject_id, user_id, existing_ids if existing_ids else [], needed,
            )
            rows = list(rows) + list(extra)

    return [
        {"id": str(r["id"]), "topic_name": r["topic_name"], "unit_name": r["unit_name"]}
        for r in rows
    ]

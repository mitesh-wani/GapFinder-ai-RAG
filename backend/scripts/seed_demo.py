"""
Complete Demo seed script for GapFinder AI (Phases 1, 2, and 3).

1. Seeds Demo Student: demo@gapfinder.app
2. Seeds Demo Teacher: teacher@gapfinder.app (role: 'teacher')
3. Seeds Teacher Class: 'OS Section A' (join_code: 'DEMO01')
4. Seeds 5 Fake Students with random mastery scores (Unit 3 weighted toward WEAK)
5. Seeds Subject 'Operating Systems (Demo)' with topics & chunks
6. Pre-seeds 2 diagnostic quiz attempts for demo student (attempt 1 ~40%, attempt 2 ~70%)
   WITHOUT calling the LLM, so progress chart and plan immediately populate!
"""

import asyncio
import json
import random
from pathlib import Path
from datetime import datetime, timedelta, timezone

from app.core.config import settings
from app.core.db import create_pool, close_pool, get_pool
from app.services.pipeline import run_pipeline

DEMO_USER_ID = "00000000-0000-0000-0000-000000000001"
TEACHER_USER_ID = "00000000-0000-0000-0000-000000000002"
STUDENT_IDS = [f"00000000-0000-0000-0000-00000000000{i}" for i in range(3, 8)]

DEMO_SUBJECT_NAME = "Operating Systems (Demo)"
SAMPLES_DIR = Path(__file__).resolve().parent.parent.parent / "samples"

SAMPLE_FILES = [
    {"type": "syllabus", "name": "demo_syllabus.txt", "year": None},
    {"type": "notes", "name": "demo_notes.txt", "year": None},
    {"type": "pyq", "name": "demo_pyq_2023.txt", "year": 2023},
    {"type": "pyq", "name": "demo_pyq_2024.txt", "year": 2024},
]


async def seed():
    print("Connecting to database...")
    await create_pool()
    pool = get_pool()

    try:
        # 1. Profiles (Demo student + teacher)
        print("Seeding profiles...")
        await pool.execute(
            """
            INSERT INTO profiles (id, display_name, role)
            VALUES ($1, 'Demo Student', 'student')
            ON CONFLICT (id) DO UPDATE SET role = 'student'
            """,
            DEMO_USER_ID,
        )
        await pool.execute(
            """
            INSERT INTO profiles (id, display_name, role)
            VALUES ($1, 'Prof. Teacher', 'teacher')
            ON CONFLICT (id) DO UPDATE SET role = 'teacher'
            """,
            TEACHER_USER_ID,
        )

        for i, sid in enumerate(STUDENT_IDS, start=1):
            await pool.execute(
                """
                INSERT INTO profiles (id, display_name, role)
                VALUES ($1, $2, 'student')
                ON CONFLICT (id) DO NOTHING
                """,
                sid, f"Student {i}",
            )

        # 2. Teacher Class
        print("Seeding class...")
        cls = await pool.fetchrow(
            """
            INSERT INTO classes (teacher_id, name, join_code)
            VALUES ($1, 'OS Section A', 'DEMO01')
            ON CONFLICT (join_code) DO UPDATE SET name = 'OS Section A'
            RETURNING id
            """,
            TEACHER_USER_ID,
        )
        class_id = str(cls["id"])

        # 3. Create Demo Subject
        subj = await pool.fetchrow(
            "SELECT id FROM subjects WHERE user_id = $1 AND name = $2",
            DEMO_USER_ID, DEMO_SUBJECT_NAME,
        )
        if not subj:
            subj = await pool.fetchrow(
                """
                INSERT INTO subjects (user_id, name, class_id, plan_days, plan_hours_per_day)
                VALUES ($1, $2, $3, 5, 2.0) RETURNING id
                """,
                DEMO_USER_ID, DEMO_SUBJECT_NAME, class_id,
            )
        else:
            await pool.execute(
                "UPDATE subjects SET class_id = $1 WHERE id = $2",
                class_id, subj["id"],
            )

        subject_id = str(subj["id"])

        # 4. Insert files & run Phase 1 pipeline
        for f in SAMPLE_FILES:
            file_path = SAMPLES_DIR / f["name"]
            if not file_path.exists():
                continue
            content = file_path.read_text(encoding="utf-8")
            size_bytes = len(content.encode("utf-8"))

            existing = await pool.fetchrow(
                "SELECT id FROM source_files WHERE subject_id = $1 AND file_name = $2",
                subject_id, f["name"],
            )
            if not existing:
                await pool.execute(
                    """
                    INSERT INTO source_files
                      (user_id, subject_id, source_type, file_name, s3_key, mime_type, size_bytes, paper_year, status)
                    VALUES ($1, $2, $3, $4, $5, 'text/plain', $6, $7, 'uploaded')
                    """,
                    DEMO_USER_ID, subject_id, f["type"], f["name"],
                    f"users/{DEMO_USER_ID}/subjects/{subject_id}/{f['name']}",
                    size_bytes, f["year"],
                )

        print("Running ingestion pipeline...")
        await run_pipeline(subject_id, DEMO_USER_ID, force_ocr=False)

        # 5. Pre-seed Synthetic Diagnostic Attempts for Demo Student
        # Clean previous quiz data for this subject
        await pool.execute(
            """DELETE FROM quiz_answers WHERE attempt_id IN
               (SELECT id FROM quiz_attempts WHERE subject_id = $1)""",
            subject_id,
        )
        await pool.execute(
            """DELETE FROM topic_scores WHERE attempt_id IN
               (SELECT id FROM quiz_attempts WHERE subject_id = $1)""",
            subject_id,
        )
        await pool.execute("DELETE FROM quiz_attempts WHERE subject_id = $1", subject_id)
        await pool.execute("DELETE FROM quiz_questions WHERE subject_id = $1", subject_id)

        topics = await pool.fetch(
            "SELECT id, topic_name, unit_name FROM syllabus_topics WHERE subject_id = $1 ORDER BY unit_order, topic_order",
            subject_id,
        )
        chunks = await pool.fetch(
            "SELECT id, page_number, section_title FROM document_chunks WHERE subject_id = $1 LIMIT 5",
            subject_id,
        )

        if topics and chunks:
            chunk = chunks[0]
            print("Seeding synthetic quiz attempts...")

            # Create synthetic questions for top 4 topics
            created_questions = []
            for t in topics[:4]:
                q_row = await pool.fetchrow(
                    """
                    INSERT INTO quiz_questions
                      (user_id, subject_id, topic_id, source_chunk_id, chapter_name, topic_name,
                       source_file_name, page_number, section_title, question_text, options,
                       correct_index, explanation, evidence_quote)
                    VALUES ($1, $2, $3, $4, $5, $6, 'demo_notes.txt', $7, $8, $9, $10::jsonb, $11, $12, $13)
                    RETURNING id, topic_id
                    """,
                    DEMO_USER_ID, subject_id, t["id"], chunk["id"],
                    t["unit_name"], t["topic_name"], chunk["page_number"],
                    chunk["section_title"] or "Intro",
                    f"Sample diagnostic question regarding {t['topic_name']}?",
                    json.dumps(["Option A", "Option B (Correct)", "Option C", "Option D"]),
                    1, f"{t['topic_name']} is defined in the source text.",
                    f"This sentence covers {t['topic_name']} accurately.",
                )
                created_questions.append(q_row)

            # Attempt 1: Lower score (~40%) a week ago
            now = datetime.now(timezone.utc)
            att1 = await pool.fetchrow(
                """
                INSERT INTO quiz_attempts (user_id, subject_id, mode, unit_name, status, created_at, submitted_at)
                VALUES ($1, $2, 'diagnostic', 'Unit 1: Introduction', 'submitted', $3, $3)
                RETURNING id
                """,
                DEMO_USER_ID, subject_id, now - timedelta(days=7),
            )
            att1_id = str(att1["id"])

            for idx, q in enumerate(created_questions, start=1):
                # mostly wrong
                is_correct = idx == 1
                await pool.execute(
                    """
                    INSERT INTO quiz_answers (attempt_id, question_id, position, selected_index, confident, is_correct)
                    VALUES ($1, $2, $3, $4, true, $5)
                    """,
                    att1_id, q["id"], idx, 1 if is_correct else 0, is_correct,
                )
                score = 1.0 if is_correct else 0.0
                status = "MASTERED" if score >= 0.8 else ("SHAKY" if score >= 0.5 else "WEAK")
                await pool.execute(
                    """
                    INSERT INTO topic_scores (attempt_id, topic_id, user_id, num_questions, num_correct, score, status, reason)
                    VALUES ($1, $2, $3, 1, $4, $5, $6, 'Diagnostic baseline attempt')
                    """,
                    att1_id, q["topic_id"], DEMO_USER_ID, 1 if is_correct else 0, score, status,
                )

            # Attempt 2: Improved score (~75%) 2 days ago
            att2 = await pool.fetchrow(
                """
                INSERT INTO quiz_attempts (user_id, subject_id, mode, unit_name, status, created_at, submitted_at)
                VALUES ($1, $2, 'diagnostic', 'Unit 1: Introduction', 'submitted', $3, $3)
                RETURNING id
                """,
                DEMO_USER_ID, subject_id, now - timedelta(days=2),
            )
            att2_id = str(att2["id"])

            for idx, q in enumerate(created_questions, start=1):
                # 3 out of 4 correct
                is_correct = idx <= 3
                await pool.execute(
                    """
                    INSERT INTO quiz_answers (attempt_id, question_id, position, selected_index, confident, is_correct)
                    VALUES ($1, $2, $3, $4, true, $5)
                    """,
                    att2_id, q["id"], idx, 1 if is_correct else 0, is_correct,
                )
                score = 1.0 if is_correct else 0.0
                status = "MASTERED" if score >= 0.8 else ("SHAKY" if score >= 0.5 else "WEAK")
                await pool.execute(
                    """
                    INSERT INTO topic_scores (attempt_id, topic_id, user_id, num_questions, num_correct, score, status, reason)
                    VALUES ($1, $2, $3, 1, $4, $5, $6, 'Targeted revision re-test')
                    """,
                    att2_id, q["topic_id"], DEMO_USER_ID, 1 if is_correct else 0, score, status,
                )
                # Update topic status on syllabus_topics
                await pool.execute(
                    "UPDATE syllabus_topics SET mastery_score = $1, status = $2 WHERE id = $3",
                    score, status, q["topic_id"],
                )

        # 6. Seed 5 Fake Students with copies of syllabus_topics linked to class
        print("Seeding class student matrix for heatmap...")
        rng = random.Random(42)
        for sid in STUDENT_IDS:
            fake_subj = await pool.fetchrow(
                "INSERT INTO subjects (user_id, name, class_id) VALUES ($1, 'OS Class Copy', $2) RETURNING id",
                sid, class_id,
            )
            fake_subj_id = str(fake_subj["id"])

            for t in topics:
                # Unit 3 weighted toward WEAK
                is_unit3 = "3" in t["unit_name"] or "Memory" in t["unit_name"]
                if is_unit3:
                    st = rng.choice(["WEAK", "WEAK", "SHAKY"])
                    sc = 0.3 if st == "WEAK" else 0.6
                else:
                    st = rng.choice(["MASTERED", "SHAKY", "MASTERED", "UNTESTED"])
                    sc = 0.9 if st == "MASTERED" else (0.6 if st == "SHAKY" else None)

                await pool.execute(
                    """
                    INSERT INTO syllabus_topics
                      (user_id, subject_id, unit_order, unit_name, topic_order, topic_name, status, mastery_score)
                    VALUES ($1, $2, 1, $3, 1, $4, $5, $6)
                    """,
                    sid, fake_subj_id, t["unit_name"], t["topic_name"], st, sc,
                )

        print("\n========================================================")
        print("DEMO SEEDING COMPLETE!")
        print("Demo Student: demo@gapfinder.app  /  Demo@12345")
        print("Demo Teacher: teacher@gapfinder.app  /  Demo@12345")
        print(f"Class Join Code: DEMO01 (linked to {len(STUDENT_IDS) + 1} students)")
        print("========================================================\n")

    finally:
        await close_pool()


if __name__ == "__main__":
    asyncio.run(seed())

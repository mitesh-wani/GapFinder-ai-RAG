"""
PYQ Parser — extracts question numbers, marks, and years from PYQ chunks.

Strategy: regex first, LLM fallback if regex fails for >50% of questions.
"""

import re
import logging
from typing import TYPE_CHECKING
from app.schemas.models import PYQMarksResult

if TYPE_CHECKING:
    from app.services.llm.gemini import GeminiClient

logger = logging.getLogger("gapfinder")

# Regex patterns for marks extraction
MARKS_PATTERNS = [
    re.compile(r'\[(\d+)\]'),                    # [5]
    re.compile(r'\((\d+)\s*marks?\)', re.I),     # (5 marks) or (5 mark)
    re.compile(r'(\d+)\s*M\b'),                  # 5 M
    re.compile(r'Marks?\s*:\s*(\d+)', re.I),     # Marks: 5
    re.compile(r'(\d+)\s*marks?\b', re.I),       # 5 marks
]

# Pattern to extract year from text or filename
YEAR_PATTERN = re.compile(r'(20\d{2})')

# Pattern to extract question number
QUESTION_NO_PATTERN = re.compile(
    r'(?:Q\.?\s*(\d+[a-z]?)|(\d+)\.\s|Question\s+(\d+))',
    re.IGNORECASE,
)


def extract_marks(text: str) -> float | None:
    """Extract marks from a question chunk using regex. Returns None if not found."""
    for pattern in MARKS_PATTERNS:
        match = pattern.search(text)
        if match:
            try:
                return float(match.group(1))
            except (ValueError, IndexError):
                continue
    return None


def extract_year(text: str, file_name: str) -> int | None:
    """Extract the exam year from text or filename."""
    # Try filename first
    match = YEAR_PATTERN.search(file_name)
    if match:
        return int(match.group(1))

    # Then try the text (usually in first few lines)
    first_lines = text[:500]
    match = YEAR_PATTERN.search(first_lines)
    if match:
        return int(match.group(1))

    return None


def extract_question_no(text: str) -> str | None:
    """Extract the question number from a chunk."""
    match = QUESTION_NO_PATTERN.search(text)
    if match:
        return match.group(1) or match.group(2) or match.group(3)
    return None


def parse_questions_from_chunks(
    chunks: list[dict],
    file_name: str,
    paper_year: int | None,
) -> list[dict]:
    """
    Parse PYQ chunks into structured questions.

    Args:
        chunks: list of chunk dicts with 'content', 'page_number', 'chunk_index'
        file_name: original filename (for year extraction)
        paper_year: user-provided year (overrides extraction)

    Returns:
        list of question dicts ready for DB insertion
    """
    # Determine the year
    if paper_year is None and chunks:
        full_text = " ".join(c.get("content", "") for c in chunks[:3])
        paper_year = extract_year(full_text, file_name)

    questions = []
    for chunk in chunks:
        content = chunk.get("content", "")
        if not content.strip():
            continue

        question = {
            "question_no": extract_question_no(content),
            "question_text": content,
            "marks": extract_marks(content),
            "paper_year": paper_year,
            "page_number": chunk.get("page_number"),
        }
        questions.append(question)

    return questions


async def fill_missing_marks_with_llm(
    questions: list[dict],
    llm: GeminiClient,
) -> list[dict]:
    """
    If >50% of questions have no marks, use LLM to extract them.
    Only called as a fallback.
    """
    total = len(questions)
    missing = sum(1 for q in questions if q["marks"] is None)

    if total == 0 or missing / total <= 0.5:
        return questions  # Regex was good enough

    logger.info(f"PYQ marks: {missing}/{total} missing, using LLM fallback")

    # Build a text summary for the LLM
    text_parts = []
    for q in questions:
        qno = q["question_no"] or "?"
        text_parts.append(f"Q{qno}: {q['question_text'][:200]}")

    questions_text = "\n\n".join(text_parts)

    try:
        result = await llm.generate_json(
            system="Extract the marks/score for each question. Return null if marks cannot be determined. Never guess.",
            user=f"Extract marks for these exam questions:\n\n{questions_text}",
            schema=PYQMarksResult,
        )

        # Map LLM results back to our questions
        llm_marks = {item.question_no: item.marks for item in result.questions}
        for q in questions:
            if q["marks"] is None and q["question_no"] in llm_marks:
                q["marks"] = llm_marks[q["question_no"]]

    except Exception as e:
        logger.warning(f"LLM marks extraction failed: {e}. Marks will remain null.")

    return questions

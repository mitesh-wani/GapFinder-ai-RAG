"""
Quiz question grounding validator — checks that LLM-generated questions
are properly grounded in the source chunks.

A question passes only if ALL checks hold (spec Appendix N.2).
"""

import re


def normalize(s: str) -> str:
    """
    Normalize text for comparison:
    - lowercase
    - replace curly quotes with straight quotes
    - replace en/em dashes with hyphen
    - collapse all whitespace to single spaces
    - strip
    """
    s = s.lower()
    # Curly quotes -> straight
    s = s.replace("\u2018", "'").replace("\u2019", "'")   # ' '
    s = s.replace("\u201c", '"').replace("\u201d", '"')   # " "
    # En/em dashes -> hyphen
    s = s.replace("\u2013", "-").replace("\u2014", "-")
    # Collapse whitespace
    s = re.sub(r"\s+", " ", s).strip()
    return s


def validate_question(
    q: dict,
    chunks_by_id: dict[str, str],
    existing_texts: set[str],
) -> bool:
    """
    Validate one LLM-generated question against grounding rules.

    Args:
        q: dict with keys: question_text, options, correct_index,
           explanation, evidence_quote, chunk_id
        chunks_by_id: mapping of chunk_id -> chunk content text
        existing_texts: set of normalized existing question texts for this topic

    Returns:
        True if the question passes all checks.
    """
    options = q.get("options", [])
    correct_index = q.get("correct_index")
    chunk_id = q.get("chunk_id", "")
    evidence = q.get("evidence_quote", "")
    question_text = q.get("question_text", "")

    # 1. Exactly 4 non-empty, distinct options
    if len(options) != 4:
        return False
    stripped = [o.strip() for o in options]
    if any(not o for o in stripped):
        return False
    if len(set(o.lower() for o in stripped)) != 4:
        return False

    # 2. correct_index is 0-3
    if correct_index is None or not (0 <= correct_index <= 3):
        return False

    # 3. chunk_id is one of the chunks we sent
    if chunk_id not in chunks_by_id:
        return False

    # 4. evidence_quote exists in the chunk content (normalized) and has >= 5 words
    norm_evidence = normalize(evidence)
    norm_chunk = normalize(chunks_by_id[chunk_id])
    if norm_evidence not in norm_chunk:
        return False
    if len(norm_evidence.split()) < 5:
        return False

    # 5. question_text has >= 10 characters and is not a duplicate
    if len(question_text.strip()) < 10:
        return False
    if normalize(question_text) in existing_texts:
        return False

    # 6. No "all of the above" or "none of the above" options
    forbidden = {"all of the above", "none of the above"}
    for opt in stripped:
        if opt.lower() in forbidden:
            return False

    return True

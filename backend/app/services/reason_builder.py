"""
Reason builder — template-based reason sentences for gap report.
No LLM. Pure function.

Templates (from spec Appendix P.3):
  WEAK:     "You got {wrong} of {total} questions wrong. Review: {sections}."
  SHAKY:    "You got {correct} of {total} right, but {unsure} answer(s) were unsure or guesses. Review: {sections}."
  SHAKY (no unsure, some wrong): "You got {correct} of {total} right. Review: {sections}."
  MASTERED: "You answered {correct} of {total} correctly with confidence."
"""


def build_reason(
    status: str,
    total: int,
    correct: int,
    unsure_correct: int,
    missed_sections: list[str],
) -> str:
    """
    Build a human-readable reason sentence.

    Args:
        status: WEAK | SHAKY | MASTERED
        total: total questions for this topic
        correct: number answered correctly
        unsure_correct: number correct but not confident
        missed_sections: section_title values from missed/unsure questions (may have None)
    """
    wrong = total - correct

    # Build sections string: up to 3 distinct, joined by "; "
    clean_sections = []
    seen = set()
    for s in missed_sections:
        if s and s not in seen:
            seen.add(s)
            clean_sections.append(s)
        if len(clean_sections) >= 3:
            break
    sections_text = "; ".join(clean_sections) if clean_sections else ""

    if status == "MASTERED":
        return f"You answered {correct} of {total} correctly with confidence."

    if status == "WEAK":
        reason = f"You got {wrong} of {total} questions wrong."
        if sections_text:
            reason += f" Review: {sections_text}."
        return reason

    # SHAKY
    if unsure_correct > 0:
        reason = f"You got {correct} of {total} right, but {unsure_correct} answer(s) were unsure or guesses."
    else:
        # All confident but some wrong
        reason = f"You got {correct} of {total} right."

    if sections_text:
        reason += f" Review: {sections_text}."
    return reason

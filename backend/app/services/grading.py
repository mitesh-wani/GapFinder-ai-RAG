"""
Grading logic — pure functions, no DB or LLM.

Scoring:
  correct + confident  = 1.0 point
  correct + not sure   = 0.5 point
  wrong (any)          = 0.0 point

Status thresholds:
  score < 0.5   -> WEAK
  0.5 <= score < 0.8  -> SHAKY
  score >= 0.8  -> MASTERED
"""

from dataclasses import dataclass


@dataclass
class AnswerRow:
    """One answer from a quiz submission."""
    is_correct: bool
    confident: bool


@dataclass
class TopicScore:
    """Computed score for one topic in an attempt."""
    num_questions: int
    num_correct: int
    score: float    # 0..1
    status: str     # WEAK | SHAKY | MASTERED


def points_for(is_correct: bool, confident: bool) -> float:
    """Return points for a single answer."""
    if not is_correct:
        return 0.0
    return 1.0 if confident else 0.5


def status_for(score: float) -> str:
    """Map a 0..1 score to a mastery status."""
    # Round to 4 decimals before comparing (spec requirement)
    score = round(score, 4)
    if score < 0.5:
        return "WEAK"
    if score < 0.8:
        return "SHAKY"
    return "MASTERED"


def score_topic(answers: list[AnswerRow]) -> TopicScore:
    """Compute the score for a topic from its answers."""
    if not answers:
        return TopicScore(num_questions=0, num_correct=0, score=0.0, status="WEAK")

    total_points = sum(points_for(a.is_correct, a.confident) for a in answers)
    num_correct = sum(1 for a in answers if a.is_correct)
    score = total_points / len(answers)

    return TopicScore(
        num_questions=len(answers),
        num_correct=num_correct,
        score=round(score, 4),
        status=status_for(score),
    )

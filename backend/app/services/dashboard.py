"""
Dashboard service — Exam Readiness Score computation.
Pure function, no LLM.

Readiness formula:
  weight_i = readiness_weight_base + exam_value_i
  readiness = round(100 * sum(weight_i * mastery_i) / sum(weight_i))
  untested topics: mastery_i = 0
"""

from dataclasses import dataclass
from app.core.config import settings


@dataclass
class ReadinessTopic:
    """Input for readiness calculation."""
    exam_value: float       # 0..1
    mastery_score: float | None  # 0..1 or None (untested)


def readiness(topics: list[ReadinessTopic]) -> int:
    """
    Compute the Exam Readiness Score (0-100).

    Returns 0 if no topics.
    """
    if not topics:
        return 0

    total_weighted = 0.0
    total_weight = 0.0

    for t in topics:
        weight = settings.readiness_weight_base + t.exam_value
        mastery = t.mastery_score if t.mastery_score is not None else 0.0
        total_weighted += weight * mastery
        total_weight += weight

    if total_weight == 0:
        return 0

    return int(100 * total_weighted / total_weight + 0.5)

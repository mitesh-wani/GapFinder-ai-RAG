"""
Revision planner — pure function, no LLM, no DB table.
Computed fresh on every request from current topic statuses.

Algorithm:
1. eligible = topics where status != MASTERED and has study material
2. gap = 1 - (mastery_score or 0)
3. priority = gap * (plan_priority_base + plan_priority_exam * exam_value)
4. minutes = plan_min_weak if WEAK/UNTESTED else plan_min_shaky
5. sort by priority desc
6. first-fit into days (capacity = hours_per_day * 60)
"""

from dataclasses import dataclass
from app.core.config import settings


@dataclass
class PlanTopic:
    """Input topic for the planner."""
    topic_id: str
    topic_name: str
    unit_name: str
    status: str           # WEAK | SHAKY | UNTESTED
    mastery: float | None # 0..1 or None for untested
    exam_value: float     # 0..1
    pyq_total_marks: float
    pyq_frequency: int
    has_material: bool    # has notes/textbook chunks


@dataclass
class PlanItem:
    """One topic in the plan."""
    topic_id: str
    topic_name: str
    unit_name: str
    status: str
    minutes: int
    priority: float
    why: str


@dataclass
class PlanDay:
    """One day in the plan."""
    day: int
    total_minutes: int
    items: list[PlanItem]


@dataclass
class PlanResult:
    """Full plan output."""
    days: list[PlanDay]
    dropped: list[dict]      # {topic_id, topic_name, reason}
    no_material: list[dict]  # {topic_id, topic_name}
    summary: dict            # {planned_topics, dropped_topics, total_minutes}


def priority(status: str, mastery: float | None, exam_value: float) -> float:
    """Compute priority score for a topic."""
    gap = 1.0 - (mastery if mastery is not None else 0.0)
    return gap * (settings.plan_priority_base + settings.plan_priority_exam * exam_value)


def _build_why(status: str, exam_value: float, pyq_total_marks: float, pyq_frequency: int) -> str:
    """Build a human-readable reason for the plan item."""
    # Status label
    label_map = {"WEAK": "Weak", "SHAKY": "Medium", "UNTESTED": "Not tested"}
    label = label_map.get(status, status)
    why = f"{label} topic"

    # Exam value note
    if exam_value > 0.6:
        why += ", exam value high"

    # PYQ note
    if pyq_total_marks > 0:
        marks = int(pyq_total_marks) if pyq_total_marks == int(pyq_total_marks) else pyq_total_marks
        why += f" ({marks} marks in {pyq_frequency} paper(s))"

    return why


def build_plan(topics: list[PlanTopic], days: int, hours_per_day: float) -> PlanResult:
    """
    Build a revision plan from current topic statuses.

    Args:
        topics: all topics for the subject (planner filters eligible ones)
        days: number of study days
        hours_per_day: hours per day (e.g. 2.0)

    Returns:
        PlanResult with day-by-day plan, dropped, and no-material lists.
    """
    capacity_per_day = int(hours_per_day * 60)

    # Separate: no material vs eligible vs already mastered
    no_material = []
    eligible = []
    for t in topics:
        if not t.has_material:
            no_material.append({"topic_id": t.topic_id, "topic_name": t.topic_name})
            continue
        if t.status == "MASTERED":
            continue
        eligible.append(t)

    # Compute priority and minutes for each eligible topic
    items_to_place = []
    for t in eligible:
        p = priority(t.status, t.mastery, t.exam_value)
        minutes = settings.plan_min_weak if t.status in ("WEAK", "UNTESTED") else settings.plan_min_shaky
        why = _build_why(t.status, t.exam_value, t.pyq_total_marks, t.pyq_frequency)
        items_to_place.append(PlanItem(
            topic_id=t.topic_id,
            topic_name=t.topic_name,
            unit_name=t.unit_name,
            status=t.status,
            minutes=minutes,
            priority=round(p, 4),
            why=why,
        ))

    # Sort by priority descending
    items_to_place.sort(key=lambda x: x.priority, reverse=True)

    # First-fit into days
    plan_days = [PlanDay(day=d + 1, total_minutes=0, items=[]) for d in range(days)]
    dropped = []

    for item in items_to_place:
        placed = False
        for day in plan_days:
            if day.total_minutes + item.minutes <= capacity_per_day:
                day.items.append(item)
                day.total_minutes += item.minutes
                placed = True
                break
        if not placed:
            dropped.append({
                "topic_id": item.topic_id,
                "topic_name": item.topic_name,
                "reason": "Not enough time",
            })

    # Remove empty days from the end
    while plan_days and not plan_days[-1].items:
        plan_days.pop()

    total_minutes = sum(d.total_minutes for d in plan_days)
    planned = sum(len(d.items) for d in plan_days)

    return PlanResult(
        days=plan_days,
        dropped=dropped,
        no_material=no_material,
        summary={
            "planned_topics": planned,
            "dropped_topics": len(dropped),
            "total_minutes": total_minutes,
        },
    )

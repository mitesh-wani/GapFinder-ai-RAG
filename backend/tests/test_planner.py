"""
Tests for planner.py — plan generation logic.
Uses the worked example from spec Appendix P.4.
"""

import unittest
from unittest.mock import patch
from app.services.planner import build_plan, priority, PlanTopic


class TestPriority(unittest.TestCase):
    def test_weak_high_exam(self):
        # T1: WEAK, mastery 0.2, exam 0.9
        # gap=0.8, priority = 0.8 * (0.3 + 0.7*0.9) = 0.8 * 0.93 = 0.744
        p = priority("WEAK", 0.2, 0.9)
        self.assertAlmostEqual(p, 0.744, places=3)

    def test_weak_low_exam(self):
        # T2: WEAK, mastery 0.0, exam 0.1
        # gap=1.0, priority = 1.0 * (0.3 + 0.07) = 0.37
        p = priority("WEAK", 0.0, 0.1)
        self.assertAlmostEqual(p, 0.37, places=3)

    def test_shaky(self):
        # T3: SHAKY, mastery 0.6, exam 0.5
        # gap=0.4, priority = 0.4 * (0.3 + 0.35) = 0.26
        p = priority("SHAKY", 0.6, 0.5)
        self.assertAlmostEqual(p, 0.26, places=3)

    def test_untested(self):
        # T4: UNTESTED, mastery None, exam 0.0
        # gap=1.0, priority = 1.0 * 0.3 = 0.30
        p = priority("UNTESTED", None, 0.0)
        self.assertAlmostEqual(p, 0.30, places=3)

    def test_no_pyq(self):
        # exam_value = 0 -> priority still uses base
        p = priority("WEAK", 0.0, 0.0)
        self.assertAlmostEqual(p, 0.3, places=3)


class TestBuildPlan(unittest.TestCase):
    def _make_topics(self):
        """The 4 topics from spec Appendix P.4."""
        return [
            PlanTopic("t1", "T1", "Unit 3", "WEAK", 0.2, 0.9, 14, 3, True),
            PlanTopic("t2", "T2", "Unit 3", "WEAK", 0.0, 0.1, 2, 1, True),
            PlanTopic("t3", "T3", "Unit 4", "SHAKY", 0.6, 0.5, 5, 2, True),
            PlanTopic("t4", "T4", "Unit 4", "UNTESTED", None, 0.0, 0, 0, True),
        ]

    def test_spec_example(self):
        """2 days, 1 hour/day -> Day1: T1+T3, Day2: T2, Dropped: T4."""
        topics = self._make_topics()
        result = build_plan(topics, days=2, hours_per_day=1.0)

        # Day 1: T1 (40min) + T3 (20min) = 60
        self.assertEqual(len(result.days), 2)
        day1_ids = [item.topic_id for item in result.days[0].items]
        self.assertIn("t1", day1_ids)
        self.assertIn("t3", day1_ids)
        self.assertEqual(result.days[0].total_minutes, 60)

        # Day 2: T2 (40min)
        day2_ids = [item.topic_id for item in result.days[1].items]
        self.assertIn("t2", day2_ids)

        # Dropped: T4
        dropped_ids = [d["topic_id"] for d in result.dropped]
        self.assertIn("t4", dropped_ids)
        self.assertEqual(result.dropped[0]["reason"], "Not enough time")

    def test_all_mastered(self):
        """All topics MASTERED -> empty plan."""
        topics = [
            PlanTopic("t1", "T1", "U1", "MASTERED", 1.0, 0.5, 10, 2, True),
        ]
        result = build_plan(topics, days=5, hours_per_day=2.0)
        self.assertEqual(len(result.days), 0)
        self.assertEqual(len(result.dropped), 0)

    def test_no_material(self):
        """Topics without material go to no_material list."""
        topics = [
            PlanTopic("t1", "T1", "U1", "WEAK", 0.0, 0.5, 0, 0, False),
        ]
        result = build_plan(topics, days=5, hours_per_day=2.0)
        self.assertEqual(len(result.no_material), 1)
        self.assertEqual(result.no_material[0]["topic_id"], "t1")
        self.assertEqual(len(result.days), 0)

    def test_enough_time(self):
        """Plenty of time -> nothing dropped."""
        topics = self._make_topics()
        result = build_plan(topics, days=5, hours_per_day=2.0)
        self.assertEqual(len(result.dropped), 0)
        total_planned = sum(len(d.items) for d in result.days)
        self.assertEqual(total_planned, 4)

    def test_priority_order(self):
        """Items are placed in priority order: T1 > T2 > T4 > T3."""
        topics = self._make_topics()
        result = build_plan(topics, days=10, hours_per_day=10.0)
        # Collect all items in order
        all_items = []
        for day in result.days:
            all_items.extend(day.items)
        priorities = [item.priority for item in all_items]
        self.assertEqual(priorities, sorted(priorities, reverse=True))


if __name__ == "__main__":
    unittest.main()

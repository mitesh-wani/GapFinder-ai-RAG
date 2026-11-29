"""
Tests for dashboard.py — readiness score calculation.
"""

import unittest
from app.services.dashboard import readiness, ReadinessTopic


class TestReadiness(unittest.TestCase):

    def test_spec_example(self):
        """
        Topic A: exam_value=0.5, mastery=0.8 (weight=1.0)
        Topic B: exam_value=0.0, UNTESTED (weight=0.5, mastery=0)
        readiness = int(100 * (1.0*0.8 + 0.5*0) / (1.0 + 0.5) + 0.5) = 53
        """
        topics = [
            ReadinessTopic(exam_value=0.5, mastery_score=0.8),
            ReadinessTopic(exam_value=0.0, mastery_score=None),
        ]
        self.assertEqual(readiness(topics), 53)

    def test_empty(self):
        """No topics -> 0."""
        self.assertEqual(readiness([]), 0)

    def test_all_mastered(self):
        """All mastered with same exam value -> 100."""
        topics = [
            ReadinessTopic(exam_value=0.5, mastery_score=1.0),
            ReadinessTopic(exam_value=0.5, mastery_score=1.0),
        ]
        self.assertEqual(readiness(topics), 100)

    def test_all_untested(self):
        """All untested -> 0."""
        topics = [
            ReadinessTopic(exam_value=0.5, mastery_score=None),
            ReadinessTopic(exam_value=0.3, mastery_score=None),
        ]
        self.assertEqual(readiness(topics), 0)

    def test_result_range(self):
        """Result should be between 0 and 100."""
        topics = [
            ReadinessTopic(exam_value=0.9, mastery_score=0.4),
            ReadinessTopic(exam_value=0.1, mastery_score=0.9),
        ]
        score = readiness(topics)
        self.assertTrue(0 <= score <= 100)

    def test_no_pyq_works(self):
        """exam_value=0 -> weight = base (0.5), still works."""
        topics = [
            ReadinessTopic(exam_value=0.0, mastery_score=0.6),
        ]
        score = readiness(topics)
        # weight=0.5, weighted=0.5*0.6=0.3, score = int(100*0.3/0.5 + 0.5) = 60
        self.assertEqual(score, 60)


if __name__ == "__main__":
    unittest.main()

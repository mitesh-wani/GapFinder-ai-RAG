"""
Tests for grading.py — pure function tests.
"""

import unittest
from app.services.grading import points_for, status_for, score_topic, AnswerRow


class TestPointsFor(unittest.TestCase):
    def test_correct_confident(self):
        self.assertEqual(points_for(True, True), 1.0)

    def test_correct_unsure(self):
        self.assertEqual(points_for(True, False), 0.5)

    def test_wrong_confident(self):
        self.assertEqual(points_for(False, True), 0.0)

    def test_wrong_unsure(self):
        self.assertEqual(points_for(False, False), 0.0)


class TestStatusFor(unittest.TestCase):
    def test_weak(self):
        self.assertEqual(status_for(0.0), "WEAK")
        self.assertEqual(status_for(0.375), "WEAK")
        self.assertEqual(status_for(0.499), "WEAK")

    def test_shaky_boundary(self):
        self.assertEqual(status_for(0.5), "SHAKY")

    def test_shaky(self):
        self.assertEqual(status_for(0.6), "SHAKY")
        self.assertEqual(status_for(0.799), "SHAKY")

    def test_mastered_boundary(self):
        self.assertEqual(status_for(0.8), "MASTERED")

    def test_mastered(self):
        self.assertEqual(status_for(0.9), "MASTERED")
        self.assertEqual(status_for(1.0), "MASTERED")


class TestScoreTopic(unittest.TestCase):
    def test_example_from_spec_1(self):
        """correct+sure, correct+unsure, wrong, wrong -> 0.375 WEAK"""
        answers = [
            AnswerRow(True, True),
            AnswerRow(True, False),
            AnswerRow(False, False),
            AnswerRow(False, False),
        ]
        result = score_topic(answers)
        self.assertEqual(result.score, 0.375)
        self.assertEqual(result.status, "WEAK")
        self.assertEqual(result.num_questions, 4)
        self.assertEqual(result.num_correct, 2)

    def test_example_from_spec_2(self):
        """correct+sure, wrong -> 0.5 SHAKY (boundary)"""
        answers = [AnswerRow(True, True), AnswerRow(False, False)]
        result = score_topic(answers)
        self.assertEqual(result.score, 0.5)
        self.assertEqual(result.status, "SHAKY")

    def test_example_from_spec_3(self):
        """5 questions: 4 correct+sure, 1 wrong -> 0.8 MASTERED (boundary)"""
        answers = [AnswerRow(True, True)] * 4 + [AnswerRow(False, False)]
        result = score_topic(answers)
        self.assertEqual(result.score, 0.8)
        self.assertEqual(result.status, "MASTERED")

    def test_example_from_spec_4(self):
        """2 questions: both correct+unsure -> 0.5 SHAKY"""
        answers = [AnswerRow(True, False), AnswerRow(True, False)]
        result = score_topic(answers)
        self.assertEqual(result.score, 0.5)
        self.assertEqual(result.status, "SHAKY")

    def test_empty_answers(self):
        """No answers -> 0 score, WEAK status."""
        result = score_topic([])
        self.assertEqual(result.score, 0.0)
        self.assertEqual(result.status, "WEAK")
        self.assertEqual(result.num_questions, 0)

    def test_all_correct_confident(self):
        """Perfect score -> 1.0 MASTERED."""
        answers = [AnswerRow(True, True)] * 3
        result = score_topic(answers)
        self.assertEqual(result.score, 1.0)
        self.assertEqual(result.status, "MASTERED")


if __name__ == "__main__":
    unittest.main()

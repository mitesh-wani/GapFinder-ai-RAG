import unittest

class TestScoring(unittest.TestCase):
    def test_scoring_formula(self):
        w_m = 0.6
        w_f = 0.4
        self.assertEqual(w_m + w_f, 1.0)

        # MaxTopicMarks = 20, TotalPapers = 2
        total_marks = 15.0
        max_marks = 20.0
        frequency = 2
        total_papers = 2

        marks_term = total_marks / max_marks
        freq_term = frequency / total_papers
        exam_value = w_m * marks_term + w_f * freq_term

        self.assertTrue(0.0 <= exam_value <= 1.0)
        self.assertEqual(round(exam_value, 2), 0.85)

    def test_scoring_zero_guards(self):
        w_m = 0.6
        w_f = 0.4

        # When no PYQs or 0 marks
        max_marks = 0
        total_papers = 0
        marks_term = 0 if max_marks == 0 else (10 / max_marks)
        freq_term = 0 if total_papers == 0 else (1 / total_papers)
        exam_value = w_m * marks_term + w_f * freq_term

        self.assertEqual(exam_value, 0.0)

if __name__ == "__main__":
    unittest.main()

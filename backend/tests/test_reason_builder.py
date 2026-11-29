"""
Tests for reason_builder.py — template-based reason sentences.
"""

import unittest
from app.services.reason_builder import build_reason


class TestBuildReason(unittest.TestCase):

    def test_weak_with_sections(self):
        result = build_reason("WEAK", 4, 1, 0, ["3.2 Paging", "3.3 Segmentation"])
        self.assertIn("3 of 4 questions wrong", result)
        self.assertIn("3.2 Paging", result)
        self.assertIn("Review:", result)

    def test_weak_no_sections(self):
        result = build_reason("WEAK", 2, 0, 0, [])
        self.assertEqual(result, "You got 2 of 2 questions wrong.")

    def test_shaky_with_unsure(self):
        result = build_reason("SHAKY", 4, 3, 2, ["3.2 Paging"])
        self.assertIn("3 of 4 right", result)
        self.assertIn("2 answer(s) were unsure", result)
        self.assertIn("3.2 Paging", result)

    def test_shaky_no_unsure(self):
        """All confident but some wrong -> different template."""
        result = build_reason("SHAKY", 4, 3, 0, ["3.2 Paging"])
        self.assertIn("3 of 4 right", result)
        self.assertNotIn("unsure", result)
        self.assertIn("Review:", result)

    def test_mastered(self):
        result = build_reason("MASTERED", 4, 4, 0, [])
        self.assertEqual(result, "You answered 4 of 4 correctly with confidence.")

    def test_max_three_sections(self):
        sections = ["Sec A", "Sec B", "Sec C", "Sec D", "Sec E"]
        result = build_reason("WEAK", 5, 0, 0, sections)
        # Should only have 3 sections
        self.assertIn("Sec A", result)
        self.assertIn("Sec C", result)
        self.assertNotIn("Sec D", result)

    def test_none_sections_filtered(self):
        """None values in sections should be skipped."""
        result = build_reason("WEAK", 3, 1, 0, [None, "Paging", None])
        self.assertIn("Paging", result)

    def test_duplicate_sections_deduped(self):
        result = build_reason("WEAK", 3, 1, 0, ["Paging", "Paging", "Paging"])
        # "Paging" should appear only once
        self.assertEqual(result.count("Paging"), 1)


if __name__ == "__main__":
    unittest.main()

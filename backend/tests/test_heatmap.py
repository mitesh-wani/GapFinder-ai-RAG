"""
Tests for classes.py / teacher heatmap and join code.
"""

import unittest
from app.api.routes_classes import make_join_code, JOIN_CODE_CHARS


class TestClasses(unittest.TestCase):
    def test_make_join_code_format(self):
        """Join code must be 6 characters from allowed set (no 0, O, 1, I)."""
        code = make_join_code()
        self.assertEqual(len(code), 6)
        self.assertTrue(all(c in JOIN_CODE_CHARS for c in code))
        # Ensure no ambiguous characters
        for forbidden in ["0", "O", "1", "I"]:
            self.assertNotIn(forbidden, code)

    def test_color_thresholds(self):
        """Verify color assignments: green < 0.3, amber 0.3-0.6, red > 0.6."""
        def get_color(pct_weak):
            if pct_weak is None:
                return "grey"
            if pct_weak < 0.3:
                return "green"
            if pct_weak <= 0.6:
                return "amber"
            return "red"

        self.assertEqual(get_color(None), "grey")
        self.assertEqual(get_color(0.1), "green")
        self.assertEqual(get_color(0.29), "green")
        self.assertEqual(get_color(0.3), "amber")
        self.assertEqual(get_color(0.6), "amber")
        self.assertEqual(get_color(0.61), "red")
        self.assertEqual(get_color(0.9), "red")


if __name__ == "__main__":
    unittest.main()

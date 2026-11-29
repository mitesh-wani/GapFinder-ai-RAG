"""
Tests for routes_ask / ask logic.
"""

import unittest
from unittest.mock import AsyncMock, patch


class TestAskAssistant(unittest.TestCase):
    def test_validation_question_length(self):
        """Question length max 500 chars."""
        from app.schemas.quiz import AskRequest
        from pydantic import ValidationError

        # Valid
        req = AskRequest(question="What is paging?")
        self.assertEqual(req.question, "What is paging?")

        # Too long
        with self.assertRaises(ValidationError):
            AskRequest(question="a" * 501)

    def test_couldnt_find_answer_text(self):
        """Standard answer when no chunks match or outside knowledge needed."""
        from app.api.routes_ask import COULDNT_FIND
        self.assertEqual(COULDNT_FIND, "I couldn't find this in your uploaded material.")


if __name__ == "__main__":
    unittest.main()

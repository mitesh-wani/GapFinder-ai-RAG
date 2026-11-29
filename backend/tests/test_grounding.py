"""
Tests for grounding.py — quiz question validation.
"""

import unittest
from app.services.grounding import validate_question, normalize


SAMPLE_CHUNK = (
    "Paging is a memory management scheme that eliminates the need for contiguous "
    "allocation of physical memory. The process address space is divided into fixed-size "
    "blocks called pages. The physical memory is divided into frames of the same size."
)

CHUNKS_BY_ID = {
    "chunk-1": SAMPLE_CHUNK,
    "chunk-2": "Segmentation divides memory into variable-length segments based on logical divisions.",
}


class TestNormalize(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(normalize("  Hello   World  "), "hello world")

    def test_curly_quotes(self):
        self.assertEqual(normalize("\u2018test\u2019"), "'test'")
        self.assertEqual(normalize("\u201ctest\u201d"), '"test"')

    def test_dashes(self):
        self.assertEqual(normalize("a\u2013b\u2014c"), "a-b-c")


class TestValidateQuestion(unittest.TestCase):
    def _make_valid_q(self):
        return {
            "question_text": "What is paging in memory management?",
            "options": [
                "A scheme that eliminates contiguous allocation",
                "A disk scheduling algorithm",
                "A file system structure",
                "A CPU scheduling method",
            ],
            "correct_index": 0,
            "explanation": "Paging eliminates the need for contiguous physical memory.",
            "evidence_quote": "Paging is a memory management scheme that eliminates the need for contiguous allocation of physical memory",
            "chunk_id": "chunk-1",
        }

    def test_valid_question_passes(self):
        q = self._make_valid_q()
        self.assertTrue(validate_question(q, CHUNKS_BY_ID, set()))

    def test_evidence_not_in_chunk(self):
        q = self._make_valid_q()
        q["evidence_quote"] = "This text does not exist in any chunk at all anywhere"
        self.assertFalse(validate_question(q, CHUNKS_BY_ID, set()))

    def test_foreign_chunk_id(self):
        q = self._make_valid_q()
        q["chunk_id"] = "chunk-99"
        self.assertFalse(validate_question(q, CHUNKS_BY_ID, set()))

    def test_duplicate_options(self):
        q = self._make_valid_q()
        q["options"][1] = q["options"][0]
        self.assertFalse(validate_question(q, CHUNKS_BY_ID, set()))

    def test_correct_index_out_of_range(self):
        q = self._make_valid_q()
        q["correct_index"] = 5
        self.assertFalse(validate_question(q, CHUNKS_BY_ID, set()))

    def test_too_few_options(self):
        q = self._make_valid_q()
        q["options"] = ["A", "B", "C"]
        self.assertFalse(validate_question(q, CHUNKS_BY_ID, set()))

    def test_empty_option(self):
        q = self._make_valid_q()
        q["options"][2] = ""
        self.assertFalse(validate_question(q, CHUNKS_BY_ID, set()))

    def test_short_question_text(self):
        q = self._make_valid_q()
        q["question_text"] = "What?"
        self.assertFalse(validate_question(q, CHUNKS_BY_ID, set()))

    def test_duplicate_question_text(self):
        q = self._make_valid_q()
        existing = {normalize(q["question_text"])}
        self.assertFalse(validate_question(q, CHUNKS_BY_ID, existing))

    def test_all_of_the_above_rejected(self):
        q = self._make_valid_q()
        q["options"][3] = "All of the above"
        self.assertFalse(validate_question(q, CHUNKS_BY_ID, set()))

    def test_none_of_the_above_rejected(self):
        q = self._make_valid_q()
        q["options"][3] = "None of the above"
        self.assertFalse(validate_question(q, CHUNKS_BY_ID, set()))

    def test_evidence_too_short(self):
        q = self._make_valid_q()
        # Only 3 words - must be in chunk but < 5 words
        q["evidence_quote"] = "divided into frames"
        self.assertFalse(validate_question(q, CHUNKS_BY_ID, set()))


if __name__ == "__main__":
    unittest.main()

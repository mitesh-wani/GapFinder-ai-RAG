import unittest
from app.services.pyq_parser import extract_marks, extract_year, extract_question_no, parse_questions_from_chunks

class TestPyqParser(unittest.TestCase):
    def test_extract_marks_regex(self):
        self.assertEqual(extract_marks("Explain LRU page replacement algorithm. [5]"), 5.0)
        self.assertEqual(extract_marks("What is Belady's Anomaly? (5 marks)"), 5.0)
        self.assertEqual(extract_marks("Explain Banker's algorithm for deadlock avoidance. 10 M"), 10.0)
        self.assertEqual(extract_marks("Write short notes on Semaphore. Marks: 5"), 5.0)
        self.assertIsNone(extract_marks("Define thread without marks pattern."))

    def test_extract_year(self):
        self.assertEqual(extract_year("Exam paper text here...", "OS_PYQ_2023_May.pdf"), 2023)
        self.assertEqual(extract_year("DECEMBER 2024 EXAMINATION\nOperating Systems", "paper.pdf"), 2024)
        self.assertIsNone(extract_year("Sample Paper without year", "notes.pdf"))

    def test_extract_question_no(self):
        self.assertEqual(extract_question_no("Q1. What is process scheduling?"), "1")
        self.assertEqual(extract_question_no("Q.2 Explain virtual memory."), "2")
        self.assertEqual(extract_question_no("3. Difference between paging and segmentation."), "3")
        self.assertEqual(extract_question_no("Question 4 Describe page faults."), "4")

    def test_parse_questions(self):
        chunks = [
            {"content": "Q1. What is an OS? [2]", "page_number": 1, "chunk_index": 0},
            {"content": "Q2. Explain round-robin scheduling. [5]", "page_number": 1, "chunk_index": 1},
        ]
        parsed = parse_questions_from_chunks(chunks, "PYQ_2024.pdf", None)
        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0]["marks"], 2.0)
        self.assertEqual(parsed[0]["paper_year"], 2024)
        self.assertEqual(parsed[1]["marks"], 5.0)

if __name__ == "__main__":
    unittest.main()

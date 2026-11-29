import unittest
from app.services.chunker import chunk_text

class TestChunker(unittest.TestCase):
    def test_chunker_notes_ordering_and_sequential_index(self):
        pages = [
            (1, "1.1 Introduction\n" + "Operating systems manage computer hardware and software resources. " * 20),
            (2, "1.2 Process Management\n" + "A process is a program in execution with its own address space. " * 20),
        ]
        chunks = chunk_text(pages, "notes")
        self.assertGreaterEqual(len(chunks), 2)
        source_text = pages[0][1] + " " + pages[1][1]
        for i, c in enumerate(chunks):
            self.assertEqual(c.chunk_index, i)
            self.assertIn(c.page_number, (1, 2))
            self.assertGreater(len(c.content.strip()), 0)
            self.assertIsNotNone(c.section_title)
            # Must be an exact substring of source text (whitespace normalized)
            self.assertTrue(c.content.strip() in source_text or any(c.content.strip() in p[1] for p in pages))

    def test_chunker_pyq_question_splitting(self):
        pages = [
            (1, "Q1. Explain Process State Transition Diagram with neat sketch. [5]\nQ2. What is Belady's anomaly? (5 marks)\n3. Describe Demand Paging in detail. [10]")
        ]
        chunks = chunk_text(pages, "pyq")
        self.assertEqual(len(chunks), 3)
        for i, c in enumerate(chunks):
            self.assertEqual(c.chunk_index, i)
            self.assertEqual(c.page_number, 1)
            self.assertTrue("Q" in c.content or "3." in c.content)

if __name__ == "__main__":
    unittest.main()

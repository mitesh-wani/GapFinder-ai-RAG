import unittest

class TestMatcher(unittest.TestCase):
    def test_topic_matching_ranking(self):
        """Simulates FTS keyword overlap ranking for topics against chunks."""
        topic_name = "Paging and Virtual Memory"
        aliases = ["page table", "TLB", "logical address", "frames", "page fault"]
        # Ignore common English stop words as Postgres FTS does
        stop_words = {"and", "or", "the", "a", "an", "is", "with", "like", "in", "to", "for"}
        search_terms = set(
            w.lower() for w in topic_name.split() if w.lower() not in stop_words
        )
        for a in aliases:
            search_terms.update(w.lower() for w in a.split() if w.lower() not in stop_words)

        chunk_1 = "Paging is a memory management scheme. The physical memory is divided into frames. Page table maps pages."
        chunk_2 = "CPU scheduling deals with ready queue and algorithms like FCFS and Round Robin."

        def score(text: str) -> float:
            words = [w.strip(".,()").lower() for w in text.split()]
            meaningful_words = [w for w in words if w not in stop_words]
            matches = sum(1 for w in meaningful_words if w in search_terms)
            return matches / (len(meaningful_words) or 1)

        score_1 = score(chunk_1)
        score_2 = score(chunk_2)

        # Relevant chunk has rank > 0.1
        self.assertGreater(score_1, 0.1)
        # Unrelated chunk has zero overlap
        self.assertEqual(score_2, 0.0)
        self.assertGreater(score_1, score_2)

if __name__ == "__main__":
    unittest.main()

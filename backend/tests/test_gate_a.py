import unittest
from unittest.mock import AsyncMock
from app.services.topic_extractor import extract_and_validate
from app.schemas.models import TopicExtractionResult, UnitTopics, AliasResult

class TestGateA(unittest.IsolatedAsyncioTestCase):
    async def test_gate_a_success_with_empty_unit_retry(self):
        mock_llm = AsyncMock()
        # Mock LLM calls:
        # 1. extract_topics returns an empty Unit 2
        # 2. Retry for Unit 2 returns topics
        # 3. Aliases for Unit 1
        # 4. Aliases for Unit 2
        mock_llm.generate_json.side_effect = [
            TopicExtractionResult(
                units=[
                    UnitTopics(unit_name="Unit 1: Process Management", topics=["Process Scheduling", "Threads"]),
                    UnitTopics(unit_name="Unit 2: Memory Management", topics=[]),  # Empty unit -> triggers retry
                ]
            ),
            # Retry call for Unit 2
            TopicExtractionResult(
                units=[
                    UnitTopics(unit_name="Unit 2: Memory Management", topics=["Paging", "Segmentation"]),
                ]
            ),
            # Aliases for Unit 1
            AliasResult(aliases={
                "Process Scheduling": ["CPU scheduling", "FCFS", "SJF", "Round Robin", "Priority Scheduling"],
                "Threads": ["Multithreading", "Kernel threads", "User threads", "Thread pool", "Context switch"],
            }),
            # Aliases for Unit 2
            AliasResult(aliases={
                "Paging": ["Page table", "TLB", "Virtual memory", "Page fault", "Inverted page table"],
                "Segmentation": ["Segment table", "Logical address", "Memory fragmentation", "Segment register", "Protection"],
            }),
        ]

        result, aliases = await extract_and_validate("sample syllabus text", mock_llm)
        self.assertEqual(len(result.units), 2)
        self.assertEqual(sum(len(u.topics) for u in result.units), 4)
        for topic, topic_aliases in aliases.items():
            self.assertGreaterEqual(len(topic_aliases), 5)

    async def test_gate_a_fails_min_topics(self):
        mock_llm = AsyncMock()
        mock_llm.generate_json.return_value = TopicExtractionResult(
            units=[
                UnitTopics(unit_name="Unit 1", topics=["Only One Topic"]),
            ]
        )

        with self.assertRaises(ValueError) as ctx:
            await extract_and_validate("too short syllabus", mock_llm)
        self.assertIn("Syllabus could not be understood", str(ctx.exception))

if __name__ == "__main__":
    unittest.main()

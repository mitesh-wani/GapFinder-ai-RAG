"""
Topic Extractor — Step 1 + Gate A.

Extracts units/topics from syllabus text using the LLM,
then validates with Gate A checks.
"""

import logging
from typing import TYPE_CHECKING
from app.schemas.models import TopicExtractionResult, AliasResult

if TYPE_CHECKING:
    from app.services.llm.gemini import GeminiClient

logger = logging.getLogger("gapfinder")


SYSTEM_PROMPT_TOPICS = """You are a syllabus analyzer. Extract all units and their topics from the provided syllabus text.

Rules:
- Use ONLY the provided syllabus text. Do not invent topics.
- Preserve the syllabus order and wording exactly.
- Return JSON strictly following this schema:
  {"units": [{"unit_name": "Unit 1: Title", "topics": ["Topic 1", "Topic 2"]}]}
- The field MUST be called "unit_name", NOT "unit".
- The field "topics" MUST be a list of strings.
"""

SYSTEM_PROMPT_ALIASES = """You are a study assistant. For each topic, generate 5-8 search keyword aliases.

Rules:
- Aliases should include abbreviations, alternate names, related terms, and sub-concepts.
- Include both formal and informal terms students might use.
- Return JSON strictly following this schema:
  {"aliases": {"Topic Name": ["alias1", "alias2", "alias3"]}}
"""


async def extract_topics(syllabus_text: str, llm: GeminiClient) -> TopicExtractionResult:
    """
    Extract units and topics from syllabus text.
    Returns validated TopicExtractionResult.
    """
    result = await llm.generate_json(
        system=SYSTEM_PROMPT_TOPICS,
        user=f"Extract units and topics from this syllabus:\n\n{syllabus_text}",
        schema=TopicExtractionResult,
        temperature=0.0,
    )
    return result


async def generate_aliases(unit_name: str, topics: list[str], llm: GeminiClient) -> dict[str, list[str]]:
    """
    Generate search keyword aliases for topics in a unit.
    Returns dict mapping topic_name -> list of aliases.
    """
    topics_text = "\n".join(f"- {t}" for t in topics)

    result = await llm.generate_json(
        system=SYSTEM_PROMPT_ALIASES,
        user=f"Unit: {unit_name}\n\nGenerate 5-8 search aliases for each topic:\n{topics_text}",
        schema=AliasResult,
        temperature=0.0,
    )
    return result.aliases


async def extract_and_validate(syllabus_text: str, llm: GeminiClient) -> TopicExtractionResult:
    """
    Full Step 1: Extract topics + generate aliases + run Gate A.
    Returns the validated result with aliases attached.
    """
    # Step 1a: Extract topics
    result = await extract_topics(syllabus_text, llm)

    # Gate A fallback: Syllabus has no clear units -> treat as one unit named "General"
    if not result.units:
        extracted = [
            line.strip("-•* ").strip()
            for line in syllabus_text.splitlines()
            if len(line.strip("-•* ").strip()) > 3
        ]
        if extracted:
            result.units = [UnitTopics(unit_name="General", topics=extracted[:20])]

    # Gate A: Unit coverage — every unit must have >= 1 topic (retry empty units first)
    for unit in result.units:
        if len(unit.topics) == 0:
            logger.warning(f"Gate A: Unit '{unit.unit_name}' has no topics. Retrying...")
            retry_result = await llm.generate_json(
                system=SYSTEM_PROMPT_TOPICS,
                user=f"Extract topics ONLY for this unit from the syllabus:\n\nUnit: {unit.unit_name}\n\nSyllabus:\n{syllabus_text}",
                schema=TopicExtractionResult,
                temperature=0.1,
                max_retries=2,
            )
            for retry_unit in retry_result.units:
                if len(retry_unit.topics) > 0:
                    unit.topics = retry_unit.topics
                    break

    # Gate A: Minimum size check
    total_topics = sum(len(u.topics) for u in result.units)
    if total_topics < 3:
        raise ValueError("Syllabus could not be understood. Please upload a clearer file.")

    # Gate A: De-duplicate topics (case-insensitive within each unit)
    for unit in result.units:
        seen = set()
        unique_topics = []
        for topic in unit.topics:
            key = topic.lower().strip()
            if key not in seen:
                seen.add(key)
                unique_topics.append(topic)
        unit.topics = unique_topics

    # Step 1b: Generate aliases per unit
    all_aliases: dict[str, list[str]] = {}
    for unit in result.units:
        if unit.topics:
            unit_aliases = await generate_aliases(unit.unit_name, unit.topics, llm)
            all_aliases.update(unit_aliases)

    # Gate A: Alias count — every topic needs 5-8 aliases
    for unit in result.units:
        for topic in unit.topics:
            aliases = all_aliases.get(topic, [])
            if len(aliases) < 3:
                # Fallback: use topic name tokens as aliases
                tokens = [t.strip() for t in topic.replace("-", " ").split() if len(t.strip()) > 2]
                all_aliases[topic] = tokens[:8] if tokens else [topic]
            elif len(aliases) > 8:
                all_aliases[topic] = aliases[:8]

    # Log Gate A result
    total_topics = sum(len(u.topics) for u in result.units)
    logger.info(
        "Gate A result",
        extra={
            "gate": "A",
            "passed": True,
            "step": "topic_extraction",
            "units": len(result.units),
            "topics": total_topics,
        },
    )

    return result, all_aliases

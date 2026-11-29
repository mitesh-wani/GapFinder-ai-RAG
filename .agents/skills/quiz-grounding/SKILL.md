---
name: quiz-grounding
description: Rules for generating and validating quiz questions in GapFinder AI. Use when editing quiz generation, grading, mastery, or gap report code.
---
# Quiz grounding
- Questions come only from the top ranked chunks of one topic, retrieved by SQL.
- Each question needs exactly 4 distinct options, a correct_index 0-3, and an evidence_quote that exists in the chunk text (case/whitespace-insensitive).
- chunk_id must be one of the chunks sent in the prompt. Provenance fields are copied from the database.
- Grading is code: correct+confident=1, correct+unsure=0.5, wrong=0. Thresholds: <0.5 WEAK, <0.8 SHAKY, >=0.8 MASTERED.
- Status changes only on quiz submit, never on reading notes.
- Reason text comes from templates, not an LLM.

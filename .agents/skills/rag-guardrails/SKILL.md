---
name: rag-guardrails
description: Enforces retrieval-vs-generation separation for GapFinder AI. Use when writing any code that calls the LLM, builds prompts, creates quiz questions, answers student questions, or shows study material.
---
# RAG guardrails
1. Retrieval is deterministic SQL (PostgreSQL FTS). Never use an LLM to choose, rank, summarize or rewrite stored chunks.
2. Every LLM call gets only retrieved or provided text. Prompt must say "Use ONLY the text below".
3. Metadata (chapter, topic, page, file name, chunk id) always comes from the database, never from the LLM.
4. LLM output must be strict JSON validated by Pydantic. Retry once with the validation error, then fail safely.
5. Every generated question or answer must carry a citation resolved from the database.
6. Revision pages show exact stored text. No LLM on those routes.
7. Never log full document text or API keys.

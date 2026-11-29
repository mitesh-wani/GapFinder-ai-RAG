---
name: fastapi-conventions
description: Backend conventions for GapFinder AI (FastAPI, Pydantic v2, Supabase Postgres). Use when creating or editing anything under backend/.
---
# FastAPI conventions
- Routes in `api/`, logic in `services/`, models in `schemas/`. Routes stay thin.
- Every route verifies the JWT and checks ownership (`user_id`) of the subject/attempt/file.
- Errors use `{"error": {"code": "...", "message": "..."}}`. No stack traces to clients.
- Use parameterized SQL only. No string-built queries.
- Long work goes in `BackgroundTasks`; always write status to the database after each step.
- Pure logic (grading, scoring, planner, chunker) is written as pure functions with unit tests.
- Keep it simple: no extra frameworks, queues, or ORMs beyond what the spec lists.

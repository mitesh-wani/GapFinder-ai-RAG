# GapFinder AI: spec.md (PHASE 1 of 3)

> **Detail level:** the main text gives the plan. **Appendices A to L and X at the end of this file give exact values, prompts, regexes, SQL, API examples and UI text. Appendices override the main text if they differ. If anything is still unclear, ASK; never assume.**

> **Phase 1 theme:** Foundation + Ingestion + Topic Map
> **Rule for the coding agent:** Build ONLY what is in this file. Anything marked `PHASE 2/3` must not be built now. Follow the tasks in Section 13 in order. Do not move to the next task until the current task's checks pass.

---

## 0. Antigravity Agent Playbook (READ FIRST)

> The developer uses **Antigravity IDE with Claude Opus**. This section tells the agent how to work. Follow it for every task in this file and in `spec_phase2_3.md`.

### 0.1 Working loop (one task at a time)
1. **Planning mode first.** For each task (T0, T1, ...) produce a short **Plan artifact** (files to touch, steps, how the CHECK will be proven). Wait for the developer's approval on tasks T1, T5, T6, T9, T15, T16 (database, OCR, LLM, pipeline, quiz). For small tasks, proceed after showing the plan.
2. **Implement** only what the task says. Do not touch files outside the task.
3. **Verify:** run the task's CHECK (tests, `curl`, or the Browser agent for UI). Save the proof in a **Walkthrough artifact** (test output, screenshots).
4. **Commit** with message `T<number>: <short title>` so each task can be rolled back.
5. **Stop and report** (3 lines: done, proof, next task). Do not start the next task without being asked.

### 0.2 Which Antigravity feature to use when

| Need | Use |
|---|---|
| Plan a task, show intent before coding | **Plan artifact** (Planning mode) |
| Prove a task works | **Walkthrough artifact** with test output and screenshots |
| Run backend tests, migrations, seed scripts | **Terminal** (`pytest`, `python scripts/seed_demo.py`) |
| Test UI flows (login, upload, quiz, plan) | **Browser agent** (open `http://localhost:5173`, follow steps, screenshot) |
| Backend and frontend independent work | **Subagents** (one for `backend/`, one for `frontend/`, only after the API contract in Section 6 is fixed) |
| Repeating project conventions | **Skills** (Section 0.3) and **Rules** (Section 0.4) |
| Look up current library/API docs | **MCP docs server if available** (for example Context7), otherwise official docs via the browser |
| Inspect or run SQL on the database | **Supabase MCP if connected**; otherwise the SQL editor / `psql` with `DATABASE_URL` |

Rules of thumb: prefer the terminal and tests over "looks right"; prefer the Browser agent over guessing UI state; never invent an API (see Sarvam note in Section 7.2).

### 0.3 Project skills (create in T0)
Skills live in `.agents/skills/<skill-name>/SKILL.md` (Antigravity also still reads `.agent/skills`). Create these 4 small, focused skills in task T0. The agent loads them automatically by description.

**`.agents/skills/rag-guardrails/SKILL.md`**
```markdown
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
```

**`.agents/skills/fastapi-conventions/SKILL.md`**
```markdown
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
```

**`.agents/skills/react-ui-conventions/SKILL.md`**
```markdown
---
name: react-ui-conventions
description: Frontend conventions for GapFinder AI (React, Vite, TypeScript, Tailwind). Use when creating or editing anything under frontend/.
---
# React UI conventions
- Tailwind only. Reuse components from `components/ui/` (Card, Button, Badge, ProgressBar, Skeleton, EmptyState, StatusBadge, CitationBadge).
- Colors: Weak red, Medium amber, Strong green, Untested slate, primary indigo.
- Data fetching with TanStack Query; API calls only through `lib/api.ts`.
- Every page needs loading skeleton, empty state, and friendly error state.
- Mobile first. Never show raw JSON or stack traces.
- After building a page, open it with the Browser agent and take a screenshot as proof.
```

**`.agents/skills/verify-task/SKILL.md`**
```markdown
---
name: verify-task
description: Procedure to prove a GapFinder AI build task is finished. Use at the end of every numbered task (T0, T1, ...).
---
# Verify a task
1. Re-read the task's CHECK in the spec.
2. Run the relevant tests with `pytest -q` (backend) or the frontend build/lint.
3. For API tasks, call the endpoint with `curl` using a real token and show the response.
4. For UI tasks, use the Browser agent: open the page, perform the steps, take a screenshot.
5. Confirm no secrets were committed (`git diff --staged` and check `.env` is ignored).
6. Write the Walkthrough artifact: what changed, commands run, results, known gaps.
7. If any check fails, fix it before reporting. Never mark a task done with a failing check.
```

### 0.4 Project rules (create in T0 as the workspace Rule, or `AGENTS.md` at the repo root)
Put this short text in the always-on Rules (Antigravity: Customizations -> Rules; if your version reads `AGENTS.md`, put it there too):
```
- The spec files (spec.md, spec_phase2_3.md) are the source of truth. If something is unclear or conflicts, ASK before coding.
- Work on one numbered task at a time. Do not build anything marked PHASE 2/3 or "out of scope" early.
- Keep code simple and readable. No new libraries, services, or patterns that the spec does not list.
- Secrets only in .env (git-ignored). Never print or commit keys.
- Follow the skills: rag-guardrails, fastapi-conventions, react-ui-conventions, verify-task.
- Do not guess external APIs (Sarvam, LLM provider). Read their current docs first.
- Commit per task: "T<number>: <title>".
```

### 0.5 Optional helpers (only if available in your Antigravity version)
- **MCP:** Supabase MCP (inspect tables, run migrations), a docs MCP (Context7) for library docs. Skip any that are not installed. Everything in the spec also works with the terminal alone.
- **Workflow (saved prompt):** create a workflow named `next-task` with the text: "Read the spec, find the first task not yet committed, write its plan, wait for approval, implement, verify with verify-task, commit, report." Optional.

### 0.6 Suggested split for Opus (to save quota)
- Use **Opus** for: T1 (schema/RLS), T5 (OCR), T6-T9 (LLM, chunker, matcher, pipeline), T14-T16 (grading, quiz generation), T19 (planner).
- Plain UI and boilerplate tasks (T0, T3, T10, T13, T17, T21 UI parts) can use a faster model if you hit limits. Keep the same skills and rules.
- If the agent gets stuck twice on the same error: stop, summarize the error, and ask the developer instead of trying random fixes.

---

## 1. Product context (one paragraph)

GapFinder AI is a "doctor for studying". The student uploads a syllabus, textbooks/notes and past question papers (PYQs). The app finds what the student does NOT know, using a cited diagnostic quiz, and prescribes a revision plan. The main output is a **diagnosis**, not chat answers. Core loop: `Upload -> Topic map -> Diagnostic quiz -> Gap report -> Revision plan -> Re-test -> Plan updates`.

### 1.1 Phase map

| Phase | Scope |
|---|---|
| **Phase 1 (this file)** | Auth + demo login, subjects, S3 upload, OCR, Master Checklist extraction (Gate A), chunking, PostgreSQL FTS indexing, chunk-to-topic matching, PYQ parsing and Exam Value score, Topic Map UI, chunk/source viewer |
| Phase 2 | Quiz generation (Gate B), answer evaluation, mastery state machine (Red/Yellow/Green), gap report, source-only revision cards |
| Phase 3 | Time-constrained revision plan, Explain-this-topic (RAG chat), progress dashboard, re-test gate, spaced review, teacher dashboard (stretch) |

### 1.2 The RAG separation principle (applies to all phases, set up now)

| Step | Type | Rule |
|---|---|---|
| Find relevant chunks | **Retrieval (deterministic)** | PostgreSQL FTS (`ts_rank_cd`). No LLM involved. |
| Extract topics from syllabus | **Generation (LLM)** | Input = syllabus text only. Output validated by Gate A. |
| Generate keyword aliases | **Generation (LLM)** | Input = topic name + unit only. Used only to improve retrieval. |
| Parse PYQ marks/years | **Rules first, LLM fallback** | Regex first. LLM only when regex fails. Output validated. |
| Show revision text (Phase 2) | **Retrieval only** | No LLM. Exact stored text. |

Every LLM call must receive only retrieved or provided text and must return strict JSON validated by Pydantic. The LLM never "remembers" the textbook.

---

## 2. Phase 1 goal and Definition of Done

**Goal:** A logged-in student creates a subject, uploads a syllabus (+ optional notes/textbook/PYQs), and sees a complete **Topic Map**: Unit -> Topics, each with matched source chunks, PYQ marks, PYQ frequency and an Exam Value score. The data layer is ready for Phase 2 quiz generation.

**Done when ALL are true:**
1. A demo user can log in and sees only their own data (RLS verified).
2. PDF and TXT upload goes browser -> S3 via presigned URL (the file never passes through FastAPI).
3. The OCR/text-extraction job runs in the background with visible status per file.
4. Gate A passes: every unit has >= 1 topic, and every topic has 5-8 aliases.
5. Chunks are stored in document order with `chunk_index`, `page_number`, `section_title`, and are FTS-searchable.
6. Each topic shows its matched chunks (notes, textbook, PYQ) via deterministic SQL.
7. PYQ marks and frequency are aggregated onto topics, and Exam Value is computed.
8. The Topic Map UI shows units, topics, coverage badges (has-material / no-material), Exam Value and a "View source" action that opens the stored text and the S3 PDF page.
9. The acceptance tests in Section 12 pass on the seeded demo subject.

### Out of scope for Phase 1 (do NOT build)
Quiz generation, answer evaluation, gap report, mastery states, revision plan, chat/explain assistant, progress dashboard, teacher dashboard, spaced repetition, LMS, parent view.

---

## 3. Tech stack (fixed)

| Layer | Tech | Notes |
|---|---|---|
| Frontend | React 18 + Vite + TypeScript, Tailwind CSS, React Router, TanStack Query | Direct S3 upload via presigned PUT |
| Backend | Python 3.11, FastAPI, Pydantic v2, `httpx`, `asyncpg` or `psycopg[binary]` | Background jobs via FastAPI `BackgroundTasks` (MVP) |
| Storage | AWS S3 (private bucket) | Presigned PUT for upload, presigned GET for viewing |
| OCR | Sarvam OCR (primary) + PyMuPDF (automatic backup) | Wrapped behind an `OcrProvider` interface and a fallback chain (Appendix X) |
| DB + Auth | Supabase (PostgreSQL + Auth) | RLS enabled on all user tables |
| LLM | **Provider-agnostic `LlmClient` interface** | Provider/model chosen via env (see Open Question Q1) |

### 3.1 Repository structure

```
gapfinder/
  spec.md                      <- this file
  spec_phase2_3.md             <- Phase 2 + 3
  AGENTS.md                    <- project rules (Section 0.4)
  .agents/skills/              <- rag-guardrails, fastapi-conventions, react-ui-conventions, verify-task
  README.md
  .env.example
  backend/
    app/
      main.py
      core/        config.py, security.py (JWT verify), db.py, logging.py
      api/         deps.py, routes_subjects.py, routes_files.py,
                   routes_process.py, routes_topics.py, routes_chunks.py
      schemas/     pydantic models (request/response + LLM output schemas)
      services/
        s3.py                  presign put/get
        ocr/       base.py, sarvam.py, pdf_text_fallback.py
        llm/       base.py, provider_xxx.py
        topic_extractor.py     Step 1 + Gate A
        chunker.py             Step 2 chunking
        matcher.py             FTS matching
        pyq_parser.py          PYQ questions, marks, years
        scoring.py             Exam Value
        pipeline.py            orchestrates steps, updates status
      sql/         001_schema.sql, 002_rls.sql, 003_functions.sql, 999_seed_demo.sql
    tests/         test_gate_a.py, test_chunker.py, test_matcher.py,
                   test_scoring.py, test_pyq_parser.py, test_api.py
    requirements.txt
  frontend/
    src/
      lib/         supabase.ts, api.ts
      pages/       Login, Subjects, SubjectDetail (Upload + Status), TopicMap, SourceViewer
      components/  FileUploader, StatusPill, TopicCard, UnitAccordion, ProvenanceBadge
    package.json
  samples/         demo syllabus.pdf, notes.pdf, pyq_2023.pdf, pyq_2024.pdf (small)
```

### 3.2 Environment variables (`.env.example`)

```
# Supabase
SUPABASE_URL=
SUPABASE_ANON_KEY=
SUPABASE_SERVICE_ROLE_KEY=        # backend only, never in frontend
SUPABASE_JWT_SECRET=              # or JWKS URL, to verify JWTs in FastAPI
DATABASE_URL=                     # Supabase Postgres connection string

# AWS
AWS_REGION=
AWS_S3_BUCKET=
AWS_ACCESS_KEY_ID=
AWS_SECRET_ACCESS_KEY=

# OCR
SARVAM_API_KEY=
OCR_PROVIDER_ORDER=sarvam,pymupdf     # primary first, then fallbacks (see Appendix X)
SARVAM_COOLDOWN_MINUTES=30
OCR_MIN_CHARS_PER_PAGE=50

# LLM
LLM_PROVIDER=
LLM_API_KEY=
LLM_MODEL=

# App
MAX_UPLOAD_MB=25
ALLOWED_ORIGINS=http://localhost:5173
EXAM_W_MARKS=0.6
EXAM_W_FREQ=0.4
```

---

## 4. Database schema (Supabase PostgreSQL)

Create in `backend/sql/001_schema.sql`. All `user_id` columns reference `auth.users(id)`.

```sql
create extension if not exists pgcrypto;

-- 4.1 Subjects
create table subjects (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  name text not null,
  pipeline_status text not null default 'empty'
    check (pipeline_status in ('empty','processing','ready','failed')),
  pipeline_error text,
  pipeline_step text,
  gate_a jsonb,
  warnings jsonb not null default '[]',
  created_at timestamptz not null default now()
);

-- 4.2 Uploaded files
create table source_files (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  subject_id uuid not null references subjects(id) on delete cascade,
  source_type text not null check (source_type in ('syllabus','textbook','notes','pyq')),
  file_name text not null,
  s3_key text not null,
  mime_type text not null,
  size_bytes bigint,
  paper_year int,                         -- PYQ only, nullable
  status text not null default 'uploaded'
    check (status in ('uploaded','ocr_running','ocr_done','chunked','failed')),
  error text,
  page_count int,
  content_hash text,                      -- sha256 hex, duplicate check
  ocr_provider text,                      -- sarvam | pymupdf | text
  confirmed boolean not null default false,
  created_at timestamptz not null default now()
);

-- 4.3 Raw OCR output per page (kept so we can re-chunk without re-OCR)
create table ocr_pages (
  id uuid primary key default gen_random_uuid(),
  source_file_id uuid not null references source_files(id) on delete cascade,
  page_number int not null,
  text text not null,
  unique (source_file_id, page_number)
);

-- 4.4 Master Checklist
create table syllabus_topics (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  subject_id uuid not null references subjects(id) on delete cascade,
  unit_order int not null,
  unit_name text not null,
  topic_order int not null,
  topic_name text not null,
  search_keywords text[] not null default '{}',   -- LLM aliases (5-8)
  pyq_total_marks numeric not null default 0,
  pyq_frequency int not null default 0,           -- number of distinct papers it appears in
  exam_value numeric not null default 0,          -- 0..1
  chunk_count int not null default 0,
  mastery_score numeric,                          -- PHASE 2
  status text not null default 'UNTESTED'
    check (status in ('UNTESTED','WEAK','SHAKY','MASTERED')),  -- PHASE 2 uses this
  created_at timestamptz not null default now(),
  unique (subject_id, unit_order, topic_order)
);

-- 4.5 Ordered content chunks
create table document_chunks (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  subject_id uuid not null references subjects(id) on delete cascade,
  source_file_id uuid not null references source_files(id) on delete cascade,
  source_type text not null check (source_type in ('textbook','notes','pyq')),
  chunk_index int not null,                       -- sequential within the file
  section_title text,
  page_number int not null,
  content text not null,
  tsv tsvector generated always as (
    to_tsvector('english', coalesce(section_title,'') || ' ' || content)
  ) stored,
  unique (source_file_id, chunk_index)
);
create index document_chunks_tsv_gin on document_chunks using gin (tsv);
create index document_chunks_subject_idx on document_chunks (subject_id, source_type);

-- 4.6 Chunk <-> Topic mapping (many-to-many, ranked)
create table chunk_topic_map (
  chunk_id uuid not null references document_chunks(id) on delete cascade,
  topic_id uuid not null references syllabus_topics(id) on delete cascade,
  rank real not null,
  primary key (chunk_id, topic_id)
);
create index chunk_topic_map_topic_idx on chunk_topic_map (topic_id, rank desc);

-- 4.7 PYQ questions (parsed individually)
create table pyq_questions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  subject_id uuid not null references subjects(id) on delete cascade,
  source_file_id uuid not null references source_files(id) on delete cascade,
  chunk_id uuid references document_chunks(id) on delete set null,
  question_no text,
  question_text text not null,
  marks numeric,                                  -- null if not parseable
  paper_year int,
  page_number int,
  topic_id uuid references syllabus_topics(id) on delete set null
);

-- PHASE 2 (do NOT create now): quiz_questions, quiz_attempts, answers
```

**Note on a deviation from the original plan:** the strategy doc put `topic_id` directly on `document_chunks`. Phase 1 uses `chunk_topic_map` instead. One chunk can legitimately cover two topics, and a many-to-many map avoids losing coverage. Phase 2's "adjacent neighbours" retrieval works the same way.

### 4.1 Row Level Security (`002_rls.sql`)
Enable RLS on `subjects, source_files, ocr_pages, syllabus_topics, document_chunks, chunk_topic_map, pyq_questions`. Policy for each: `using (user_id = auth.uid())`. For tables without `user_id` (`ocr_pages`, `chunk_topic_map`), join through their parent. The backend worker uses the service-role key but **every query must still filter by `user_id` and `subject_id`**.

### 4.2 SQL functions (`003_functions.sql`)

```sql
-- Build an OR-style tsquery from a topic name + aliases.
-- Multi-word phrases use phrase matching; single words are OR-ed.
create or replace function build_topic_tsquery(p_name text, p_keywords text[])
returns tsquery language plpgsql immutable as $$
declare q tsquery; k text;
begin
  q := phraseto_tsquery('english', p_name);
  foreach k in array coalesce(p_keywords,'{}') loop
    if length(trim(k)) > 1 then
      q := q || phraseto_tsquery('english', k);   -- || is OR for tsquery
    end if;
  end loop;
  return q;
end $$;

-- Rank all chunks of a subject against one topic.
create or replace function match_topic_chunks(p_subject uuid, p_topic uuid, p_min_rank real default 0.01)
returns table(chunk_id uuid, rank real) language sql stable as $$
  select c.id, ts_rank_cd(c.tsv, build_topic_tsquery(t.topic_name, t.search_keywords)) as rank
  from syllabus_topics t
  join document_chunks c on c.subject_id = t.subject_id
  where t.id = p_topic and t.subject_id = p_subject
    and c.tsv @@ build_topic_tsquery(t.topic_name, t.search_keywords)
    and ts_rank_cd(c.tsv, build_topic_tsquery(t.topic_name, t.search_keywords)) >= p_min_rank
  order by rank desc;
$$;
```

> Honest note: `ts_rank_cd` is a cover-density ranking, not true BM25. It is good enough for this scope. Do not claim "BM25" in the UI or in the demo.

---

## 5. Pipeline (end-to-end for Phase 1)

```
Browser --(1) POST /subjects/{id}/files/presign--> FastAPI --> S3 presigned PUT URL
Browser --(2) PUT file to S3 directly
Browser --(3) POST /subjects/{id}/files/confirm--> FastAPI inserts source_files row (status=uploaded)
Browser --(4) POST /subjects/{id}/process--> FastAPI starts background job
Job: OCR each file -> Step 1 (topics + Gate A) -> Step 2 (chunk + index + match + PYQ) -> subject ready
Browser polls GET /subjects/{id}/status every 3 s
```

### 5.0 Rules for the job
- **Idempotent:** running `/process` again must not duplicate rows. Delete derived rows (chunks, topics, maps, pyq_questions) for the subject before rebuilding, but keep `ocr_pages` unless `?force_ocr=true`.
- **Resumable per file:** a failed file sets `source_files.status='failed'` with `error`. Other files continue. The subject becomes `failed` only if the syllabus fails (nothing works without it).
- **Order:** the syllabus must be OCR'd and processed first. Rest in parallel (max 3 concurrent).
- Persist status after every step so the UI reflects reality, and a server restart does not leave the subject stuck. On startup, mark any subject stuck in `processing` for > 15 minutes as `failed`.

### 5.1 OCR / text extraction
> **Sarvam OCR is primary, PyMuPDF is the automatic backup when Sarvam's limit is finished or it is not working. The exact rules are in Appendix X, which overrides this section.**

1. If the file is `.txt`, read it directly as page 1.
2. If the file is PDF, call `OcrProvider.extract(pdf_bytes) -> list[PageText]`.
3. Save each page to `ocr_pages`. Set `source_files.page_count`, `status='ocr_done'`.
4. **Fallback:** if Sarvam fails or times out (default 120 s per file, 2 retries with backoff), try `pdf_text_fallback` (PyMuPDF text layer). If the extracted text is under 50 characters per page on average, mark the file failed with the message "Scanned PDF could not be read".

### 5.2 Step 1: Master Checklist extraction + Gate A
**Input:** concatenated syllabus text (all pages). **Output:** rows in `syllabus_topics`.

LLM call 1 (topic extraction) returns strict JSON:
```json
{
  "units": [
    {"unit_name": "Unit 3: Memory Management",
     "topics": ["Paging", "Segmentation", "Page Replacement Algorithms"]}
  ]
}
```
LLM call 2 (aliases), one call per unit (batch the topics of a unit), returns:
```json
{"aliases": {"Page Replacement Algorithms": ["LRU", "FIFO page replacement", "Belady's anomaly", "optimal page replacement", "page fault"]}}
```
Prompt rules for both: "Use ONLY the provided syllabus text. Do not invent topics. Preserve the syllabus order and wording. Return JSON only."

**Gate A (validation, in `topic_extractor.py`):**
| Check | Pass condition | On failure |
|---|---|---|
| Unit coverage | every unit has >= 1 topic | re-run the LLM only for the empty unit using that unit's text slice; max 2 retries |
| Alias count | every topic has 5-8 aliases | re-run alias call for those topics; if still < 3, fall back to topic-name tokens |
| No duplicates | no duplicate (unit, topic) | de-duplicate case-insensitively |
| Minimum size | total topics >= 3 | fail the subject with "Syllabus could not be understood. Please upload a clearer file." |

Log the Gate A result as a structured line (`gate=A passed=true units=8 topics=47`).

### 5.3 Step 2: Chunking + FTS + matching + PYQ

**Chunking rules (`chunker.py`):**
- `notes` / `textbook`: split on detected headings (numbered like `3.2`, ALL-CAPS lines, markdown `#`, "Chapter N"). If a section exceeds ~800 words, split on paragraph boundaries into pieces of ~300-600 words with ~50 words overlap. Merge pieces under ~80 words into the previous chunk.
- `pyq`: split on question boundaries (`Q1.`, `1.`, `Q.1`, `(a)`, `Question 1`). One chunk per question.
- `chunk_index` is sequential per file (1, 2, 3...) in original reading order.
- Each chunk keeps its `page_number` (the page where it starts) and `section_title` (nearest preceding heading, else null).
- The `content` must be an **exact substring** of OCR text (no rewriting). Whitespace normalization only.

**Matching (`matcher.py`):**
For every topic call `match_topic_chunks(subject, topic)`. Keep the top 8 per source type (notes, textbook, pyq) with rank >= `p_min_rank`. Insert into `chunk_topic_map`. Update `syllabus_topics.chunk_count`.

**PYQ parsing (`pyq_parser.py`):**
1. Regex-extract marks from patterns like `[5]`, `(5 marks)`, `5 M`, `Marks: 5`.
2. Extract the year from the file name or the first page (`20\d\d`); the user can edit `paper_year` in the UI if it is missing.
3. If regex finds no marks for > 50% of questions in a paper, do one LLM call per paper to extract `{question_no, marks}`. Validate it with Pydantic. Marks stay `null` when unknown (never guess).
4. Link each PYQ question to its best-matching topic (highest `ts_rank_cd` from the matching step). Unmatched questions have `topic_id = null` and are listed under "Unmapped questions" in the UI.

**Aggregation:** for each topic: `pyq_total_marks = sum(marks)` (nulls count as 0), `pyq_frequency = count(distinct paper)` in which at least one question maps to the topic.

### 5.4 Exam Value (`scoring.py`)

```
ExamValue = w_m * (TotalMarks / MaxTopicMarks) + w_f * (Appearances / TotalPapers)
```
- `w_m = 0.6`, `w_f = 0.4` (from env, must sum to 1.0).
- `MaxTopicMarks` = the max `pyq_total_marks` across topics in the subject. `TotalPapers` = number of PYQ files.
- Guard divisions: if `MaxTopicMarks = 0` the marks term is 0; if `TotalPapers = 0` the frequency term is 0. Result is within 0..1.
- If no PYQs are uploaded, `exam_value = 0` for all topics and the UI shows "Upload past papers to see exam priority".
- In Phase 2/3 this is multiplied by the student's knowledge gap to rank revision. It is stored now, unused until then.

---

## 6. API contract (FastAPI, all routes need `Authorization: Bearer <supabase JWT>`)

Base path `/api/v1`. All responses JSON. Errors: `{"error": {"code": "...", "message": "..."}}`.

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | liveness (no auth) |
| GET | `/subjects` | list the user's subjects |
| POST | `/subjects` | body `{name}` -> create subject |
| DELETE | `/subjects/{id}` | delete subject and its S3 objects |
| POST | `/subjects/{id}/files/presign` | body `{file_name, mime_type, size_bytes, source_type, paper_year?}` -> `{upload_url, s3_key, file_id}` |
| POST | `/subjects/{id}/files/confirm` | body `{file_id}` -> verifies the S3 object exists (HEAD) and sets `status=uploaded` |
| GET | `/subjects/{id}/files` | list files with status and error |
| PATCH | `/files/{file_id}` | edit `paper_year` or `source_type` |
| DELETE | `/files/{file_id}` | delete file, S3 object and derived rows |
| POST | `/subjects/{id}/process` | start pipeline; `?force_ocr=true` optional; returns 202 |
| GET | `/subjects/{id}/status` | `{pipeline_status, step, files:[{id,status,error}], gate_a, counts}` |
| GET | `/subjects/{id}/topics` | Master Checklist grouped by unit, with `chunk_count`, `pyq_total_marks`, `pyq_frequency`, `exam_value`, and per-source-type coverage flags |
| GET | `/topics/{topic_id}/chunks` | exact stored chunks ordered `notes -> textbook -> pyq`, then `chunk_index ASC` (deterministic SQL, no LLM) |
| GET | `/chunks/{chunk_id}` | one chunk + provenance (`file_name`, `page_number`, `section_title`) |
| GET | `/files/{file_id}/view-url?page=N` | short-lived presigned GET URL (+ `#page=N`) |
| GET | `/subjects/{id}/pyq/unmapped` | PYQ questions with no topic |

**Validation rules:** MIME in `application/pdf`, `text/plain`; size <= `MAX_UPLOAD_MB`; `source_type` in the allowed set; only one `syllabus` file per subject (a new one replaces the old one after confirmation in the UI). S3 keys are namespaced `users/{user_id}/subjects/{subject_id}/{file_id}/{sanitized_name}`.

**Security checklist:** verify JWT on every route; always check `subject.user_id == jwt.sub`; presigned URLs expire in 5 min (PUT) / 10 min (GET); the S3 bucket blocks public access; CORS only to `ALLOWED_ORIGINS`; never log API keys or full document text.

---

## 7. Service interfaces (write these first, then implementations)

### 7.1 `LlmClient`
```python
class LlmClient(Protocol):
    async def generate_json(self, system: str, user: str, schema: type[BaseModel],
                            temperature: float = 0.0, max_retries: int = 2) -> BaseModel: ...
```
Behavior: low temperature, force JSON mode if the provider supports it, strip code fences, validate with Pydantic, retry with the validation error appended on failure, and raise `LlmValidationError` after retries.

### 7.2 `OcrProvider`
```python
class OcrProvider(Protocol):
    async def extract(self, pdf_bytes: bytes, file_name: str) -> list[PageText]: ...
# PageText = {page_number: int, text: str}
```
Implementations: `SarvamOcr` and `PdfTextFallback` (PyMuPDF). **Before coding `SarvamOcr`, read the current Sarvam documentation for the document/OCR endpoint, auth header, file-size limits and whether it is job-based (submit, poll, download). Do not guess endpoint names.** Keep its code isolated in `ocr/sarvam.py` so a doc mismatch is a one-file fix.

---

## 8. Frontend spec

**Pages and routes**
| Route | Page | Content |
|---|---|---|
| `/login` | Login | Email + password (Supabase Auth). A **"Use demo account"** button fills the demo credentials. |
| `/` | Subjects | List and create subjects, status pill per subject |
| `/subjects/:id` | Subject detail | Uploader (4 slots: Syllabus, Textbook, Notes, PYQs) + file list with status + "Build Topic Map" button + live progress |
| `/subjects/:id/topics` | Topic Map | Units as accordions, topics as cards |
| `/topics/:id` | Topic sources | Exact chunks list with provenance badges |

**Uploader behavior:** drag-and-drop, per-file progress bar (XHR for upload progress), client-side check of type and size, PYQ files ask for the year. Order: presign -> PUT to S3 -> confirm.

**Topic card shows:** topic name, aliases (collapsed), badges `Notes ✓ / Textbook ✓ / PYQ ✓` (grey if missing), `Exam Value` bar, `PYQ: 14 marks • 3/4 papers`, and a "View sources" button. A topic with zero chunks shows an amber **"No material found"** badge (this will matter in Phase 2 coverage).

**Provenance badge format:** `Source: My_OS_Notes.pdf • Page 14 • Section 3.2` + a button "Open PDF at page" (uses the view-url endpoint).

**Processing view:** step list (`Reading files -> Extracting topics -> Indexing content -> Scoring exam value`) with a state icon per step, polling every 3 s, with a friendly error and a "Retry" button on failure.

**UX rules:** loading skeletons, empty states with a clear next action, mobile-responsive, no raw JSON or stack traces shown to users.

---

## 9. Error handling and edge cases

| Case | Expected behavior |
|---|---|
| Scanned PDF with poor OCR | Per-file `failed` + message; the user can re-upload |
| Syllabus has no clear units | Gate A fallback: treat as one unit named "General", then validate |
| Syllabus in another script/language (Hindi, Marathi, etc.) | Sarvam OCR handles the text; topic names are kept in the original script and aliases include English transliterations. The FTS config stays `english`; a **known limitation** to note in README (a multilingual FTS config is a later improvement) |
| Topic has no matching chunks | `chunk_count=0`, "No material found" badge. Not an error |
| PYQ marks missing | `marks=null`, flagged in UI; excluded from the sum |
| Duplicate upload | De-duplicate by SHA-256 of the file per subject (store `content_hash`) and warn the user |
| LLM returns invalid JSON | Retry (see 7.1), then fail the step with a readable message |
| `/process` called twice | Return 409 if already `processing` |
| Huge PDF (> 25 MB or > 300 pages) | Reject at presign with a clear message |

> `content_hash` and `confirmed` are already in the `source_files` table above (duplicate check and upload confirmation).

---

## 10. Observability
- Structured logs with `subject_id`, `file_id`, `step`, `duration_ms`.
- `GET /subjects/{id}/status` returns the last gate results and counts: files, pages, topics, chunks, pyq_questions, unmapped_topics.
- No document text in logs.

---

## 11. Demo data and credentials
- `sql/999_seed_demo.sql` + `scripts/seed_demo.py` create:
  - Demo user: `demo@gapfinder.app` / `Demo@12345` (**change before any public deployment**).
  - One subject "Operating Systems (Demo)" with a small sample syllabus (~6 units, ~25 topics), notes PDF (~15 pages), and 2 PYQ PDFs (2023, 2024).
- The seed script must be re-runnable without duplicates.
- Demo files live in `samples/`. The script uploads them to S3 and triggers `/process`.

---

## 12. Testing and acceptance

### 12.1 Unit tests (pytest)
| Test | Asserts |
|---|---|
| `test_gate_a` | an empty-unit response triggers a retry, then passes; < 3 topics fails |
| `test_chunker` | chunks are in order, `chunk_index` is sequential, content is an exact substring of the source, no chunk is empty |
| `test_pyq_parser` | handles `[5]`, `(5 marks)`, `5 M`, missing marks -> null |
| `test_scoring` | div-by-zero guards, weights sum, result within 0..1 |
| `test_matcher` | a known topic returns the expected chunk as rank 1; an unrelated topic returns none |
| `test_api` | auth required, the user cannot read another user's subject (403/404), presign rejects bad MIME/size |

### 12.2 Acceptance checklist (manual, on the demo subject)
- [ ] Login with the demo account works. A second test user cannot see demo data.
- [ ] Upload of 4 files shows progress and ends with status `uploaded` for each.
- [ ] "Build Topic Map" completes. All files reach `chunked`, the subject reaches `ready`.
- [ ] Gate A log shows `passed=true`. Every unit has >= 1 topic, every topic has aliases.
- [ ] At least 80% of topics have >= 1 matched chunk (on the demo data).
- [ ] The topic detail page lists chunks in the order notes -> textbook -> pyq, ascending `chunk_index`.
- [ ] "Open PDF at page" opens the correct page of the original file.
- [ ] PYQ marks and frequency are shown, and the highest Exam Value topic is plausible.
- [ ] Re-running `/process` creates no duplicates (row counts unchanged).
- [ ] A broken/scanned file shows a clear error and does not break the other files.

---

## 13. Build tasks (follow in order; each ends with a CHECK)

**T0: Project scaffold + agent setup**
Create the repo structure (3.1), `.env.example`, FastAPI app with `/health`, a Vite React app, README with run steps. Create the 4 skills (0.3) and the project rules `AGENTS.md` (0.4). Add `.gitignore` (ignore `.env`, `node_modules`, `__pycache__`).
CHECK: `GET /health` returns 200; the React app loads; the 4 skills appear in Antigravity's Skills list.

**T1: Database**
Write and run `001_schema.sql`, `002_rls.sql`, `003_functions.sql` on Supabase.
CHECK: tables exist; an RLS test proves user A cannot select user B's rows; `build_topic_tsquery('Page Replacement', array['LRU'])` returns a valid tsquery.

**T2: Auth**
Supabase Auth in React (login, logout, protected routes, demo button). FastAPI JWT dependency.
CHECK: a request without a token returns 401; with a valid token returns the user's subjects.

**T3: Subjects API + UI**
CRUD for subjects, Subjects page.
CHECK: create, list and delete work; another user cannot access the subject (404).

**T4: S3 upload**
`s3.py` presign PUT/GET, the presign/confirm endpoints, the Uploader component with progress, S3 CORS config documented in README.
CHECK: a 5 MB PDF is uploaded from the browser to S3 (not via FastAPI); a `.exe` and a 40 MB file are rejected.

**T5: OCR layer (see Appendix X)**
`OcrProvider`, `SarvamOcr` (after reading the docs), `PymupdfProvider`, `chain.py` with fallback and cooldown, saving `ocr_pages` and `ocr_provider`, tests in X.6.
CHECK: a text PDF and a scanned PDF both give page-wise text saved with correct page numbers; a forced Sarvam failure triggers the fallback.

**T6: LLM client + Step 1 + Gate A**
`LlmClient`, `topic_extractor.py`, Gate A, unit tests.
CHECK: the demo syllabus yields units/topics/aliases in `syllabus_topics`; `test_gate_a` passes.

**T7: Chunker + index**
`chunker.py`, insert into `document_chunks`.
CHECK: `test_chunker` passes; `select count(*) from document_chunks where tsv @@ plainto_tsquery('paging')` > 0.

**T8: Matcher + PYQ + scoring**
`matcher.py`, `pyq_parser.py`, `scoring.py`, fill `chunk_topic_map`, `pyq_questions`, topic aggregates.
CHECK: `test_matcher`, `test_pyq_parser`, `test_scoring` pass; the demo shows non-zero Exam Value for PYQ-covered topics.

**T9: Pipeline orchestration + status**
`pipeline.py`, `/process`, `/status`, idempotency, stuck-job recovery.
CHECK: running twice gives identical row counts; killing the server mid-run and restarting marks the job failed, and retry succeeds.

**T10: Topic Map UI + source viewer**
Topic Map page, topic detail, provenance badge, "Open PDF at page".
CHECK: the full acceptance checklist (12.2) passes.

**T11: Seed + docs + hardening**
Demo seed script, README (setup, env, S3 CORS, known limitations), final pass over the security checklist (Section 6).
CHECK: a fresh clone + README steps gives a working demo in under 15 minutes.

---

## 14. Assumptions and open questions

| # | Item | Default if unanswered |
|---|---|---|
| **Q1** | Which LLM provider/model do you want to use? | Keep the `LlmClient` abstraction; implement one provider via env. Needed before T6. |
| **Q2** | Sarvam OCR: ANSWERED. Developer has it. Sarvam is primary, PyMuPDF is the automatic backup (Appendix X). | Done |
| **Q3** | Hosting target (local only vs deployed)? | Local dev for Phase 1; deploy decisions in Phase 3 |
| **Q4** | Are the three phases split the way I assumed in 1.1? | Phase 2 = quiz/diagnosis, Phase 3 = plan/chat/dashboard |
| **A1** | Background jobs use FastAPI `BackgroundTasks` (not Celery/Redis) | Simple for a hackathon; the DB status makes it recoverable |
| **A2** | One subject = one syllabus (multi-subject is a later feature, though the schema already supports it) | |
| **A3** | English FTS config; multilingual FTS is a known limitation | |

---

## 15. Preview of Phase 2 and 3 (do NOT build now)

- **Phase 2:** `quiz_questions` with provenance columns (`chapter_name, topic_id, topic_name, source_chunk_id, source_file_name, page_number`), generation from the top chunks + neighbours (`chunk_index +/- 1`), Gate B (100% coverage + citation integrity), answer evaluation with explanation, Red/Yellow/Green state machine, gap report, strict source-only revision cards with highlighting.
- **Phase 3:** time-constrained revision plan (Exam Value x knowledge gap, fit into available hours, drop low-ROI topics), Explain-this-topic over retrieved chunks only, progress dashboard, re-test gate, Exam Readiness Score, daily micro-diagnosis, teacher heatmap (stretch).

Phase 1 already stores everything those phases need: ordered chunks with page numbers, topic aliases, PYQ marks and frequency, and Exam Value.

---
---

# APPENDICES (PHASE 1): EXACT DETAILS, NO GUESSING

> **Precedence:** if the main text and an appendix differ, **the appendix wins**. If something is still not covered, the agent must ASK the developer; it must not invent behavior.

---

## Appendix A. Locked decisions and constants

### A.1 Decisions (already made, do not revisit)
| Topic | Decision |
|---|---|
| Python | 3.11 |
| DB driver | `psycopg` v3 with async connection pool (`psycopg_pool.AsyncConnectionPool`, min 1, max 10). **Raw parameterized SQL, no ORM.** |
| IDs | UUID (as strings in JSON) |
| Timestamps | UTC, ISO-8601 strings in JSON |
| JSON naming | `snake_case` everywhere (API and DB) |
| API prefix | `/api/v1` |
| Background jobs | FastAPI `BackgroundTasks` + status columns in DB |
| Auth | Supabase Auth (email + password). Backend only verifies JWTs, never creates users (except the seed script) |
| Syllabus file | Is OCR'd and used for topics only. **It is NOT chunked** and never goes into `document_chunks` |
| Frontend routing | React Router v6, TanStack Query v5 |
| Tailwind | v3.4.x with PostCSS config (not v4) |
| Text language | English FTS config (`'english'`) |

### A.2 Constants (put in `backend/app/core/config.py` as named constants, not magic numbers)
| Name | Value |
|---|---|
| `MAX_UPLOAD_MB` | 25 |
| `MAX_PAGES_PER_FILE` | 300 |
| `MAX_FILES_PER_SUBJECT` | 12 |
| `PRESIGN_PUT_TTL_S` | 300 |
| `PRESIGN_GET_TTL_S` | 600 |
| `OCR_TIMEOUT_S` | 120 (per file) |
| `OCR_RETRIES` | 2 (waits 2 s then 4 s) |
| `LLM_TIMEOUT_S` | 60 |
| `LLM_RETRIES` | 2 (on invalid JSON or timeout) |
| `LLM_TEMPERATURE` | 0.0 |
| `LLM_MAX_OUTPUT_TOKENS` | 4096 |
| `SYLLABUS_WINDOW_WORDS` | 6000 (split longer syllabi into windows) |
| `FILE_CONCURRENCY` | 3 |
| `CHUNK_SPLIT_THRESHOLD_WORDS` | 800 (a section longer than this is split) |
| `CHUNK_TARGET_WORDS` | 450 |
| `CHUNK_MAX_WORDS` | 600 |
| `CHUNK_MIN_WORDS` | 80 |
| `CHUNK_OVERLAP_WORDS` | 50 |
| `MATCH_TOP_PER_TYPE` | 8 (notes and textbook only; PYQ is not capped) |
| `MATCH_MIN_RANK` | 0.01 |
| `ALIAS_MIN` / `ALIAS_MAX` | 5 / 8 (accept >= 3 after retries) |
| `STUCK_JOB_MINUTES` | 15 |
| `STATUS_POLL_MS` (frontend) | 3000 |
| `EXAM_W_MARKS` / `EXAM_W_FREQ` | 0.6 / 0.4 |

### A.3 Demo credentials
`demo@gapfinder.app` / `Demo@12345` (student). Created by the seed script through the Supabase Admin API with email confirmation already set to confirmed.

---

## Appendix B. Dependencies

### B.1 `backend/requirements.txt` (use these packages; versions: latest stable at install time, then freeze with `pip freeze`)
```
fastapi
uvicorn[standard]
pydantic>=2
pydantic-settings
psycopg[binary,pool]
boto3
httpx
pymupdf
pyjwt[crypto]
python-dotenv
reportlab          # only for scripts/make_sample_pdfs.py
pytest
pytest-asyncio
```
Add an LLM SDK only for the provider the developer chooses (Open Question Q1). Run: `uvicorn app.main:app --reload --port 8000` from `backend/`.

### B.2 `frontend/package.json` dependencies
```
react, react-dom (18), react-router-dom (6), @tanstack/react-query (5),
@supabase/supabase-js (2), recharts, clsx
dev: vite, typescript, tailwindcss (3.4), postcss, autoprefixer, @vitejs/plugin-react, vitest (optional)
```
Run: `npm run dev` (port 5173). Frontend env (`frontend/.env`):
```
VITE_API_URL=http://localhost:8000/api/v1
VITE_SUPABASE_URL=
VITE_SUPABASE_ANON_KEY=
```

---

## Appendix C. One-time setup (the agent must write these steps into README.md; the developer performs them)

### C.1 Supabase
1. Create a project. Copy URL, anon key, service-role key, database connection string (use the **pooler / session** connection string for `DATABASE_URL`).
2. Authentication -> Providers -> Email enabled. For the demo, turn **"Confirm email" OFF** (or create users via Admin API as the seed does).
3. JWT verification: new projects expose a JWKS URL `<SUPABASE_URL>/auth/v1/.well-known/jwks.json`; older projects use a shared HS256 secret. The backend supports both: if `SUPABASE_JWT_SECRET` is set, verify HS256; otherwise fetch JWKS (cache 1 hour). Always require `aud == "authenticated"` and a valid `exp`. The user id is the `sub` claim.
4. Run the SQL files in order in the SQL editor: `001_schema.sql`, `002_rls.sql`, `003_functions.sql`.

### C.2 AWS S3
1. Create a private bucket (Block all public access = ON). Same region as `AWS_REGION`.
2. CORS configuration (so the browser can PUT and GET):
```json
[
  {
    "AllowedOrigins": ["http://localhost:5173"],
    "AllowedMethods": ["PUT", "GET", "HEAD"],
    "AllowedHeaders": ["*"],
    "ExposeHeaders": ["ETag"],
    "MaxAgeSeconds": 3000
  }
]
```
3. IAM user policy (least privilege), replace `BUCKET`:
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {"Effect": "Allow", "Action": ["s3:PutObject","s3:GetObject","s3:DeleteObject"], "Resource": "arn:aws:s3:::BUCKET/users/*"},
    {"Effect": "Allow", "Action": ["s3:ListBucket"], "Resource": "arn:aws:s3:::BUCKET"}
  ]
}
```
4. The presigned PUT must be signed with the same `Content-Type` that the browser sends. The frontend must send exactly the `mime_type` it gave in the presign request.

### C.3 Local run
```
cd backend && python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
cp ../.env.example .env   # fill values
uvicorn app.main:app --reload --port 8000
cd ../frontend && npm install && npm run dev
```

---

## Appendix D. Auth details

### D.1 Backend (`core/security.py`, `api/deps.py`)
- `get_current_user(request) -> CurrentUser(id: str, email: str)`: reads `Authorization: Bearer <jwt>`, verifies it (C.1 step 3), raises `401 UNAUTHENTICATED` on any failure.
- `get_owned_subject(subject_id, user) -> row`: selects the subject where `id = :id and user_id = :uid`; if none, raise `404 NOT_FOUND` (never 403, so existence is not leaked). Same helper pattern for files and topics.
- The DB pool connects with the service role / direct connection string, so **RLS does not protect backend queries**: every query must include the `user_id` filter shown in Appendix I.

### D.2 Frontend (`lib/supabase.ts`, `lib/api.ts`)
- `supabase.ts` creates the client from the two `VITE_` variables.
- `api.ts` exposes `apiFetch(path, options)`: gets the session token via `supabase.auth.getSession()`, adds `Authorization`, parses JSON, and throws an `ApiError {status, code, message}` if the body has an `error` object. On a 401 it signs out and redirects to `/login`.
- `AuthProvider` context: `{ user, loading, signIn(email,password), signOut }`. `ProtectedRoute` redirects to `/login` when there is no user (show a spinner while `loading`).

---

## Appendix E. LLM prompts (use these exact texts; fill `{{placeholders}}`)

All calls: temperature 0, JSON-only. The `LlmClient` appends: "Return ONLY valid JSON. No markdown fences, no commentary."

### E.1 Topic extraction (Step 1, call 1)
**System:**
```
You extract the structure of an exam syllabus. Use ONLY the syllabus text provided.
Do not invent units or topics. Keep the original order and wording (fix only obvious OCR spacing errors).
A "unit" is a top-level section (Unit, Module, Chapter, Section, Paper part). A "topic" is a listed item inside a unit.
If the syllabus lists items without units, use one unit named "General".
Split a long comma- or semicolon-separated line into separate topics only when each part is clearly a distinct topic.
```
**User:**
```
Syllabus text:
"""
{{syllabus_text}}
"""
Return JSON: {"units":[{"unit_name":"string","topics":["string","string"]}]}
```
Pydantic: `SyllabusOut{units: list[UnitOut{unit_name: constr(min_length=1), topics: list[constr(min_length=1)]}]}`.

**Windowing:** if the text exceeds `SYLLABUS_WINDOW_WORDS`, split on page boundaries into windows of about that size, call per window, then merge: units with the same normalized name (lowercase, strip punctuation and spaces) are merged and topics de-duplicated.

### E.2 Unit-only retry (Gate A)
Same prompts, but the syllabus text is replaced with the text slice that follows the unit's name up to the next unit's name (find by case-insensitive string search in the syllabus text). If the slice cannot be found, retry with the full text plus the line: `Focus on the unit named "{{unit_name}}". It must contain at least one topic.`

### E.3 Alias generation (Step 1, call 2: one call per unit)
**System:**
```
You create search keywords that help find a syllabus topic inside textbook and notes text.
For each topic give 5 to 8 short aliases: synonyms, common abbreviations, closely related terms, and terms a textbook would use for the same idea.
Aliases must be 1 to 4 words, lowercase unless an acronym, and must not repeat the topic name.
Use only well-known terms for the subject "{{subject_name}}". Do not add unrelated topics.
```
**User:**
```
Unit: {{unit_name}}
Topics: {{topics_json_list}}
Return JSON: {"aliases":{"<topic exactly as given>":["alias1","alias2"]}}
```
Validation: every given topic must be a key (exact string); values are lists of strings; trim, drop empties and duplicates, cap at 8. Missing topics or fewer than 3 aliases -> retry just those topics (max 2 times); after that fall back to `[topic_name tokens longer than 3 characters]`.

### E.4 PYQ marks fallback (only when regex fails for > 50% of questions in a paper)
**System:** `You read an exam paper and report the marks printed for each question. Use only the text. If marks are not printed for a question, use null. Never guess.`
**User:**
```
Paper text:
"""
{{paper_text}}
"""
Return JSON: {"questions":[{"question_no":"string","marks":number or null}]}
```

---

## Appendix F. Chunker algorithm (exact)

**Input:** `pages: list[(page_number, text)]`, `source_type`. **Output:** `list[Chunk(chunk_index, section_title, page_number, content)]`.

### F.1 Normalization
- Replace `\r\n` with `\n`; replace tabs with a space; collapse runs of 3+ newlines to 2; strip trailing spaces on lines.
- Do **not** change words, numbers or punctuation. `content` must be an exact substring of the normalized page text (or of the concatenated pages, see F.3).

### F.2 Heading detection (for `notes` and `textbook`). A line is a heading if it matches ANY of:
1. Markdown: `^#{1,4}\s+\S` (OCR may output markdown).
2. Numbered: `^\d{1,2}(\.\d{1,2}){0,3}[.)]?\s+[A-Z][^\n]{2,80}$` (e.g. `3.2 Page Replacement`).
3. Keyword: `^(chapter|unit|module|section|topic)\s+[\dIVXivx]+[:.\-\s]` (case-insensitive).
4. ALL CAPS: line of 3 to 80 characters with at least 3 letters, no lowercase letters, not ending with `.` or `,`.
A heading must be a line **by itself** and under 100 characters. `section_title` = the heading text with markdown `#` and leading numbers kept (e.g. `3.2 Page Replacement`).

### F.3 Algorithm
1. Concatenate pages into one stream while recording for each character offset which page it came from (`page_starts` list).
2. Walk lines; start a new **section** at each heading. Text before the first heading is a section with `section_title = null`.
3. For each section compute word count `n`.
   - If `n <= CHUNK_SPLIT_THRESHOLD_WORDS`: one chunk.
   - Else split on blank-line paragraph boundaries into pieces of about `CHUNK_TARGET_WORDS` (never above `CHUNK_MAX_WORDS`; a single paragraph longer than the max is split on sentence ends `. ` ). Each piece after the first starts with the last `CHUNK_OVERLAP_WORDS` words of the previous piece. (Overlap is the only allowed duplication of text.)
4. If a chunk has fewer than `CHUNK_MIN_WORDS` words and a previous chunk exists **in the same section or the previous section**, merge it into the previous chunk (join with `\n\n`). If it is the very first chunk, keep it.
5. `page_number` = the page on which the chunk's first character sits (use `page_starts`).
6. Assign `chunk_index = 1, 2, 3...` in order across the whole file.
7. Drop chunks whose content is empty or only symbols/page numbers.

### F.4 PYQ chunking (one chunk per question)
Question start regex (line start): `^(?:Q\.?\s*\d+|Question\s*\d+|\d{1,2}[.)])\s+` and sub-parts `^\(?[a-z]\)\s+` **stay inside** the parent question. A question runs until the next question start. Skip lines before the first question (paper header). `section_title` = the question label (e.g. `Q3`). Chunk content = full question text including marks text.
If **no** question starts are found, fall back to the notes algorithm and log a warning.

### F.5 Output checks (must be enforced by `test_chunker`)
- `chunk_index` starts at 1 and has no gaps.
- Every non-overlap chunk content is a substring of the normalized source text.
- No chunk is empty. No chunk exceeds `CHUNK_MAX_WORDS * 1.2` words.

---

## Appendix G. PYQ parsing details

**Marks regex (try in order; first match in the question text wins):**
1. `\[(\d{1,3}(?:\.\d)?)\]`  e.g. `[5]`
2. `\((\d{1,3}(?:\.\d)?)\s*(?:marks?|m)\)`  e.g. `(5 marks)`, `(5M)`
3. `(\d{1,3}(?:\.\d)?)\s*(?:marks?|m)\b`  e.g. `5 marks`, `5 M`
4. `marks?\s*[:=\-]\s*(\d{1,3}(?:\.\d)?)`
If a question has several matches (sub-parts), **sum** them only if each sub-part has its own mark; otherwise use the first. Marks above 100 are treated as `null`.

**Year:** from `source_files.paper_year` if set; else first match of `\b(20\d{2}|19\d{2})\b` in the file name; else in the first page text; else `null` (UI asks the user to enter it; frequency still counts the paper because it counts distinct files).

**question_no:** the label captured by the start regex (`Q3`, `3`, `Question 3`).

---

## Appendix H. Pipeline orchestration

### H.1 Function signatures (`services/pipeline.py` and friends)
```python
async def run_pipeline(subject_id: str, user_id: str, force_ocr: bool = False) -> None
async def ocr_file(file_id: str, force: bool) -> None                        # fills ocr_pages, sets status
async def extract_topics(subject_id: str, user_id: str) -> GateAResult       # Step 1
async def chunk_file(file_id: str) -> int                                    # returns chunk count
async def match_topics(subject_id: str, user_id: str) -> None                # fills chunk_topic_map, chunk_count
async def parse_pyqs(subject_id: str, user_id: str) -> None                  # pyq_questions, marks, topic_id
async def score_topics(subject_id: str, user_id: str) -> None                # pyq aggregates + exam_value
async def set_status(subject_id: str, step: str, status: str, error: str | None = None) -> None
```
`GateAResult = {passed: bool, units: int, topics: int, retries: int, message: str | None}`

### H.2 Order of steps and `step` names (shown in the UI)
| # | `step` value | UI label | Work |
|---|---|---|---|
| 1 | `reading_files` | Reading files | OCR all files (syllabus first, then others, `FILE_CONCURRENCY` at a time) |
| 2 | `extracting_topics` | Extracting topics | Step 1 + Gate A |
| 3 | `indexing_content` | Indexing content | chunk all non-syllabus files, then `match_topics` |
| 4 | `scoring_exam_value` | Scoring exam value | `parse_pyqs`, `score_topics` |
| 5 | `done` | Ready | subject `ready` |

### H.3 Idempotent rebuild (run at the start of step 2)
Delete in this order, filtered by `subject_id` and `user_id`: `pyq_questions`, `chunk_topic_map` (via chunks of the subject), `document_chunks`, `syllabus_topics`. Reset `source_files.status` to `ocr_done` for files that were `chunked`. Keep `ocr_pages` unless `force_ocr`. Phase 2 tables (`quiz_*`, `topic_scores`) will also be deleted here once they exist (Phase 2 adds this).
**Warning shown to the user before re-running on a subject that already has quiz attempts:** "Rebuilding will reset your quiz progress." (Phase 2.)

### H.4 Status endpoint payload and rules
- `subjects.pipeline_status`: `empty` (no files) -> `processing` -> `ready` | `failed`.
- The `step` is stored in `subjects.pipeline_step` (already in the schema).
- Syllabus OCR failure or Gate A failure -> subject `failed`. Failure of any other file -> that file `failed`, pipeline continues, subject can still be `ready` with a warning list.
- `POST /process` returns `409 PIPELINE_BUSY` if status is already `processing`, and `400 NO_SYLLABUS` if no syllabus file exists.

---

## Appendix I. Exact SQL for the main queries (all parameterized; `%s` shown for clarity)

**Topics list (`GET /subjects/{id}/topics`):**
```sql
select t.id, t.unit_order, t.unit_name, t.topic_order, t.topic_name, t.search_keywords,
       t.pyq_total_marks, t.pyq_frequency, t.exam_value, t.chunk_count, t.status, t.mastery_score,
       coalesce(bool_or(c.source_type = 'notes'), false)    as has_notes,
       coalesce(bool_or(c.source_type = 'textbook'), false) as has_textbook,
       coalesce(bool_or(c.source_type = 'pyq'), false)      as has_pyq
from syllabus_topics t
left join chunk_topic_map m on m.topic_id = t.id
left join document_chunks c on c.id = m.chunk_id
where t.subject_id = %s and t.user_id = %s
group by t.id
order by t.unit_order, t.topic_order;
```
The route groups rows into `units: [{unit_name, topics: [...]}]` in Python.

**Topic chunks (`GET /topics/{id}/chunks`):**
```sql
select c.id as chunk_id, c.source_type, c.chunk_index, c.section_title, c.page_number, c.content,
       f.id as file_id, f.file_name, m.rank
from chunk_topic_map m
join syllabus_topics t on t.id = m.topic_id
join document_chunks c on c.id = m.chunk_id
join source_files f on f.id = c.source_file_id
where m.topic_id = %s and t.user_id = %s
order by case c.source_type when 'notes' then 1 when 'textbook' then 2 else 3 end,
         c.source_file_id, c.chunk_index asc;
```

**Matching insert (run once per topic):**
```sql
insert into chunk_topic_map (chunk_id, topic_id, rank)
select x.chunk_id, %(topic)s::uuid, x.rank
from (
  select r.chunk_id, r.rank, c.source_type,
         row_number() over (partition by c.source_type order by r.rank desc) as rn
  from match_topic_chunks(%(subject)s::uuid, %(topic)s::uuid, 0.01) r
  join document_chunks c on c.id = r.chunk_id
) x
where x.rn <= 8 or x.source_type = 'pyq'
on conflict do nothing;

update syllabus_topics set chunk_count =
  (select count(*) from chunk_topic_map where topic_id = %(topic)s) where id = %(topic)s;
```

**PYQ question -> topic and aggregates:**
```sql
update pyq_questions q set topic_id = (
  select m.topic_id from chunk_topic_map m where m.chunk_id = q.chunk_id order by m.rank desc limit 1)
where q.subject_id = %s;

update syllabus_topics set pyq_total_marks = 0, pyq_frequency = 0, exam_value = 0 where subject_id = %s;

update syllabus_topics t set pyq_total_marks = a.marks, pyq_frequency = a.freq
from (select topic_id, sum(coalesce(marks,0)) as marks, count(distinct source_file_id) as freq
      from pyq_questions where subject_id = %s and topic_id is not null group by topic_id) a
where t.id = a.topic_id;
```
`exam_value` is then computed in Python (`scoring.py`) and written per topic. `TotalPapers = select count(*) from source_files where subject_id = %s and source_type = 'pyq' and status <> 'failed'`.

**Status counts:** counts of files, `ocr_pages`, topics, chunks, `pyq_questions`, and topics with `chunk_count = 0`, each with `subject_id` + `user_id` filter.

---

## Appendix J. API examples and error codes

### J.1 Error format and codes
```json
{"error": {"code": "NOT_FOUND", "message": "Subject not found."}}
```
| HTTP | code | When |
|---|---|---|
| 401 | `UNAUTHENTICATED` | missing/invalid/expired token |
| 404 | `NOT_FOUND` | object missing or not owned by the user |
| 400 | `VALIDATION_ERROR` | bad body/query |
| 400 | `UNSUPPORTED_TYPE` | MIME not pdf/txt |
| 400 | `FILE_TOO_LARGE` | size above limit |
| 400 | `TOO_MANY_FILES` | above `MAX_FILES_PER_SUBJECT` |
| 400 | `NO_SYLLABUS` | process without a syllabus |
| 400 | `UPLOAD_MISSING` | confirm called but S3 object not found |
| 409 | `PIPELINE_BUSY` | process while processing |
| 409 | `DUPLICATE_FILE` | same SHA-256 already in the subject (`content_hash` is sent by the frontend at presign) |
| 500 | `INTERNAL` | anything else (message is generic; details only in logs) |

### J.2 Examples
**POST `/subjects/{id}/files/presign`**
```json
// request
{"file_name":"OS_Notes.pdf","mime_type":"application/pdf","size_bytes":2411234,"source_type":"notes","paper_year":null,"content_hash":"<sha256 hex>"}
// response 200
{"file_id":"3f1c...","s3_key":"users/<uid>/subjects/<sid>/3f1c.../OS_Notes.pdf","upload_url":"https://...","headers":{"Content-Type":"application/pdf"}}
```
The frontend must send the PUT with the `headers` returned. The backend inserts the `source_files` row (status `uploaded`, not yet confirmed) at presign time; `confirm` verifies the S3 object with HEAD, sets `confirmed = true` and the real `size_bytes`. Only confirmed files are processed by the pipeline; unconfirmed rows older than 1 hour are deleted by the status endpoint when it runs.

**GET `/subjects/{id}/status`**
```json
{"pipeline_status":"processing","step":"indexing_content",
 "files":[{"id":"..","file_name":"syllabus.pdf","source_type":"syllabus","status":"ocr_done","error":null}],
 "gate_a":{"passed":true,"units":6,"topics":24,"retries":1},
 "counts":{"files":4,"pages":38,"topics":24,"chunks":71,"pyq_questions":16,"topics_without_material":3},
 "warnings":["File pyq_2023.pdf could not be read."]}
```
(`gate_a` and `warnings` are `jsonb` columns on `subjects`, already in the schema.)

**GET `/subjects/{id}/topics`**
```json
{"subject_id":"..","pyq_papers":2,"units":[{"unit_name":"Unit 3: Memory Management","topics":[
  {"id":"..","topic_name":"Paging","aliases":["page table","page frame"],"chunk_count":5,
   "has_notes":true,"has_textbook":false,"has_pyq":true,"pyq_total_marks":14,"pyq_frequency":2,
   "exam_value":0.82,"status":"UNTESTED","mastery_score":null}]}]}
```

**GET `/topics/{id}/chunks`**
```json
{"topic":{"id":"..","topic_name":"Paging","unit_name":"Unit 3: Memory Management"},
 "chunks":[{"chunk_id":"..","source_type":"notes","chunk_index":14,"section_title":"3.2 Paging","page_number":14,
            "file_id":"..","file_name":"OS_Notes.pdf","content":"..."}]}
```

**GET `/files/{id}/view-url?page=14`** -> `{"url":"https://...#page=14"}`.

---

## Appendix K. Frontend details

### K.1 Files and responsibilities
```
src/main.tsx            QueryClientProvider, AuthProvider, RouterProvider
src/App.tsx             route table (Section 8 routes) + ProtectedRoute
src/lib/supabase.ts     client
src/lib/api.ts          apiFetch + typed helpers (one function per endpoint)
src/lib/types.ts        TypeScript types matching the JSON in Appendix J
src/lib/hash.ts         sha256Hex(file) using crypto.subtle.digest
src/lib/upload.ts       uploadToS3(url, headers, file, onProgress) using XMLHttpRequest PUT
src/hooks/              useSubjects, useSubjectStatus, useTopics, useTopicChunks (TanStack Query)
```

### K.2 Behavior rules
- **Status polling:** `useSubjectStatus` uses `refetchInterval: 3000` only while `pipeline_status === 'processing'`; otherwise no polling.
- **Upload flow in `FileUploader`:** validate type and size -> compute SHA-256 -> `presign` -> `uploadToS3` with progress -> `confirm`. Show per-file state `Waiting / Uploading n% / Uploaded / Failed (message + Retry)`.
- **Syllabus slot** accepts one file; uploading another asks "Replace the current syllabus?" and calls DELETE on the old file first.
- **PYQ slot** shows a year input (4 digits, 1990-2100, optional) per file.
- **"Build Topic Map" button:** disabled until a syllabus is `uploaded`; while processing it shows the progress view; after `ready` it becomes "View Topic Map" (plus a small "Rebuild" link with a confirm dialog).
- **Topic Map:** units are collapsed accordions (first one open); a search box filters topics by name; a sort dropdown (`Syllabus order` | `Exam value`). Unmapped PYQ questions appear in a collapsible "Unmapped questions" panel at the bottom.
- **Topic detail:** chunk cards in the API order; each card shows the provenance badge and "Open PDF at page" which calls `view-url` and opens the URL in a new tab.

### K.3 Component props
| Component | Props |
|---|---|
| `StatusPill` | `status: string` (maps file/subject statuses to color + text) |
| `ProvenanceBadge` | `fileName, page, section?: string|null` |
| `ExamValueBar` | `value: number (0..1), marks: number, papers: number, totalPapers: number` |
| `CoverageBadges` | `hasNotes, hasTextbook, hasPyq: boolean` |
| `TopicCard` | `topic: TopicDto, onViewSources: () => void` |
| `UnitAccordion` | `unitName: string, topics: TopicDto[], defaultOpen?: boolean` |
| `FileUploader` | `subjectId: string, sourceType: SourceType, multiple?: boolean, onChange: () => void` |
| `ProgressSteps` | `step: string, status: 'processing'|'ready'|'failed', error?: string` |

### K.4 User-facing messages (use these texts)
| Case | Text |
|---|---|
| Wrong type | "Only PDF or TXT files are supported." |
| Too large | "This file is larger than 25 MB. Please upload a smaller file." |
| Duplicate | "This file is already uploaded in this subject." |
| No syllabus | "Upload your syllabus first. It is needed to build the topic map." |
| OCR fail | "We couldn't read this file. If it's a scan, try a clearer copy." |
| Gate A fail | "We couldn't understand the syllabus. Please upload a clearer syllabus." |
| Empty topics | "No material found for this topic. Upload notes or a textbook that cover it." |
| No PYQ | "Upload past papers to see exam priority." |

---

## Appendix L. Sample data and fixtures (the agent must generate these in T11, and use smaller versions in tests)

`scripts/make_sample_pdfs.py` creates the files in `samples/` using ReportLab from text files in `samples/src/`. Content outline:

**`syllabus.pdf`** (exact text; 6 units, 24 topics):
```
Operating Systems: Syllabus
Unit 1: Introduction
- Operating system functions
- System calls
- OS structures
- Process vs thread
Unit 2: Process Management
- Process states
- CPU scheduling algorithms
- Context switching
- Inter-process communication
Unit 3: Memory Management
- Paging
- Segmentation
- Virtual memory
- Page replacement algorithms
Unit 4: Synchronization
- Critical section problem
- Semaphores
- Monitors
- Deadlock handling
Unit 5: File Systems
- File allocation methods
- Directory structure
- Disk scheduling
- Free space management
Unit 6: Security and Protection
- Authentication
- Access control
- Malware basics
- Memory protection
```
**`notes.pdf`** (about 15 pages): numbered headings like `3.2 Paging`, with 2-3 paragraphs each (about 120-200 words) for **21 of the 24 topics**. Deliberately **omit** these 3 topics: *Monitors*, *Free space management*, *Malware basics* (to test "No material found").
**`pyq_2023.pdf`, `pyq_2024.pdf`:** 8 questions each, in the format `Q1. Explain paging with a diagram. [5]`, covering at least 6 topics; *Page replacement algorithms* and *CPU scheduling algorithms* appear in **both** papers (to test frequency); one question has no marks printed (to test `null`).
Expected results on this data (put in `tests/test_demo_expectations.py`): 24 topics, 6 units, >= 21 topics with chunks, exactly the 3 omitted topics with `chunk_count = 0` (allow +/-1 for matching noise on aliases), `pyq_frequency = 2` for the two repeated topics, highest exam value belongs to one of those two.

---

## Appendix X. OCR provider chain: Sarvam first, PyMuPDF as backup (overrides 5.1, 7.2 and Q2)

**Decision:** the developer has a Sarvam OCR account. Sarvam is the **primary** provider. **PyMuPDF** is the automatic **backup** whenever Sarvam's limit is finished or Sarvam is not working. The student never has to choose or notice, but the UI shows which provider was used.

### X.1 Config (add to `.env.example` and `core/config.py`)
```
OCR_PROVIDER_ORDER=sarvam,pymupdf     # first = primary, rest = fallbacks in order
SARVAM_API_KEY=
SARVAM_COOLDOWN_MINUTES=30            # after a quota/limit error, skip Sarvam for this long
OCR_MIN_CHARS_PER_PAGE=50             # below this average, a text layer is treated as "empty"
```
If `SARVAM_API_KEY` is empty, Sarvam is skipped silently and PyMuPDF is used.

### X.2 When to fall back (simple rule: ANY Sarvam failure falls back)
For each file the pipeline tries providers in `OCR_PROVIDER_ORDER`. Move to the next provider when the current one:
| Situation | How to detect | Extra action |
|---|---|---|
| Limit / credits finished | HTTP 429 or 402, or an error body mentioning quota, limit, credits or rate limit | **Start the cooldown:** remember `sarvam_disabled_until = now + SARVAM_COOLDOWN_MINUTES` (in-memory, per server process) so the next files skip Sarvam without waiting |
| Invalid/expired key or no access | HTTP 401 or 403 | Cooldown as above; add warning "Sarvam OCR key problem, used backup reader." |
| Server error, timeout, network error | HTTP 5xx, `OCR_TIMEOUT_S` exceeded, connection error | Retry the same provider `OCR_RETRIES` times (waits 2 s, 4 s), then fall back. **Do not** start a cooldown for a single timeout |
| Unreadable result | Sarvam returns no text, or average characters per page < `OCR_MIN_CHARS_PER_PAGE` | Fall back for this file only |
| Any unexpected exception | catch-all | Log the error type (not the document text), fall back |
Never crash the pipeline because Sarvam failed. Never retry a quota error in a loop.

### X.3 Implementation shape (`services/ocr/`)
```python
class OcrResult(BaseModel):
    pages: list[PageText]           # PageText = {page_number: int, text: str}
    provider: str                   # "sarvam" | "pymupdf" | "text"
    warnings: list[str] = []

class OcrProviderError(Exception):
    def __init__(self, kind: str, message: str): ...   # kind: "quota" | "auth" | "timeout" | "server" | "empty" | "other"

# base.py
class OcrProvider(Protocol):
    name: str
    async def extract(self, data: bytes, file_name: str) -> OcrResult   # raises OcrProviderError

# chain.py
async def extract_with_fallback(data: bytes, file_name: str, mime_type: str) -> OcrResult
```
- `.txt` files bypass OCR: read as UTF-8 (fallback `latin-1`), single page 1, provider `"text"`.
- `sarvam.py` must map its failures to `OcrProviderError(kind=...)` using the table in X.2. **Read Sarvam's current documentation before coding it** (endpoint, auth header, limits, whether it is job-based). If Sarvam limits pages per request or per file, split the PDF into page batches with PyMuPDF before sending and join the results in page order.
- `pymupdf_provider.py`: open the PDF with `fitz.open(stream=data, filetype="pdf")`, for each page `page.get_text("text")`, keep the real page number (1-based). It reads the **text layer only**. It cannot read scanned images (see X.5).
- `chain.py` loops over the configured providers, handles the cooldown (X.2), collects warnings, and returns the first successful result. If all fail, raise `OcrProviderError(kind="other", message="Could not read this file.")`; the pipeline marks the file `failed` with the user message from Appendix K.4 "OCR fail".

### X.4 Data and UI changes
- Add `ocr_provider text` to `source_files` (the provider that actually produced the text). Save it in `ocr_file()` together with `ocr_pages`.
- `GET /subjects/{id}/files` and `/status` return `ocr_provider` per file. The file row shows a small badge: `Sarvam OCR` or `Basic reader` (tooltip for "Basic reader": "Used the backup reader because the main OCR was unavailable. Scanned pages and complex layouts may not be read as well.").
- If any file used `pymupdf`, add this warning to `subjects.warnings`: "Some files were read with the backup reader. Topic and quiz quality may be lower for scanned pages."
- Re-running `/process?force_ocr=true` retries the primary provider (this is how a student can improve results once the Sarvam limit resets). The UI offers it as "Re-read files with main OCR" in the file list menu.

### X.5 PyMuPDF limits (state clearly; do NOT add Tesseract or other OCR engines)
- Digital PDFs (real text) work well. **Scanned PDFs/photos have no text layer**: PyMuPDF returns almost nothing. In that case the file is marked `failed` with the message "We couldn't read this file. It looks like a scan and the main OCR is unavailable right now. Try again later or upload a text-based PDF."
- PyMuPDF does not produce headings. The chunker (Appendix F) already handles numbered and ALL-CAPS headings in plain text, so it still works; chunks may have more `null` section titles.
- Multi-script (Hindi/Marathi etc.) in digital PDFs generally extracts as text, but quality varies. Known limitation, note in README.

### X.6 Tests (`tests/test_ocr_chain.py`, use fake providers; no network)
1. Primary succeeds -> result provider is `sarvam`, fallback never called.
2. Primary raises `quota` -> fallback used; cooldown set; the **next** file does not call the primary.
3. After the cooldown time passes (use an injectable clock) -> primary is tried again.
4. Primary returns empty text -> fallback used for that file only, no cooldown.
5. Primary and fallback both fail -> file `failed` with the OCR-fail message; the other files continue.
6. `.txt` file -> provider `text`, no providers called.
7. No `SARVAM_API_KEY` -> PyMuPDF used with no error.
8. Sarvam splits large PDFs (if applicable): pages are joined in the correct order with correct page numbers.

### X.7 Task changes
- **T5 (OCR layer)** now means: implement `chain.py`, `pymupdf_provider.py`, `sarvam.py` (after reading its docs), the `ocr_provider` column and the tests in X.6. CHECK: with a valid key a text PDF is read by Sarvam; with the key blanked or set to a wrong value the same file is read by PyMuPDF with a warning; a scanned PDF with the key blanked fails with the clear message; `pytest tests/test_ocr_chain.py` passes.
- **Open Question Q2 is answered:** Sarvam is available; the PyMuPDF fallback is required, not optional.

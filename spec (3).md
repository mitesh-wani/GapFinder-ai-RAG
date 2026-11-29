# GapFinder AI: spec.md (PHASE 1 of 3)

> **Phase 1 theme:** Foundation + Ingestion + Topic Map
> **Rule for the coding agent:** Build ONLY what is in this file. Anything marked `PHASE 2/3` must not be built now. Follow the tasks in Section 13 in order. Do not move to the next task until the current task's checks pass.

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
| OCR | Sarvam OCR | Wrapped behind an `OcrProvider` interface (see 7.2) |
| DB + Auth | Supabase (PostgreSQL + Auth) | RLS enabled on all user tables |
| LLM | **Provider-agnostic `LlmClient` interface** | Provider/model chosen via env (see Open Question Q1) |

### 3.1 Repository structure

```
gapfinder/
  spec.md                      <- this file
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
OCR_PROVIDER=sarvam               # sarvam | pdf_text (fallback)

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

> Add `content_hash text` to `source_files` in `001_schema.sql` for the duplicate check.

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

**T0: Project scaffold**
Create the repo structure (3.1), `.env.example`, FastAPI app with `/health`, a Vite React app, README with run steps.
CHECK: `GET /health` returns 200; the React app loads.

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

**T5: OCR layer**
`OcrProvider`, `SarvamOcr` (after reading the docs), `PdfTextFallback`, saving `ocr_pages`.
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
| **Q2** | Is Sarvam's OCR access/API key ready, and do you have its docs? | Fall back to PyMuPDF text extraction for demo PDFs |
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

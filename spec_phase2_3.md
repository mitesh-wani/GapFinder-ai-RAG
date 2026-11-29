# GapFinder AI: spec_phase2_3.md (PHASE 2 + PHASE 3)

> **Detail level:** the main text gives the plan. **Appendices M to T at the end of this file give exact constants, prompts, SQL, formulas with worked examples, API examples and UI text. Appendices override the main text if they differ. If anything is still unclear, ASK; never assume.**

> **Prerequisite:** Phase 1 (`spec.md`) is finished and its acceptance checklist passes.
> **Rule for the coding agent:** Keep it SIMPLE. Build only what is written here. No Celery, no Redis, no websockets, no extra services, no ORMs beyond what Phase 1 uses, no new frameworks. If a choice is not specified, pick the simplest option. Follow the tasks in Section 12 in order. Each task ends with a CHECK. Do not continue until it passes.


---

## 0. Antigravity Agent Playbook (Phase 2 + 3)

Follow **Section 0 of `spec.md`** exactly (Plan artifact -> implement -> verify -> Walkthrough artifact -> commit -> stop). The 4 skills and the project rules from Phase 1 stay active. Extra points for these phases:

| Task area | Tool / skill to use |
|---|---|
| T12 database | Terminal + Supabase MCP (if connected); prove RLS with two test users |
| T14 pure logic (grading, reasons, grounding) | Write the unit tests first, then code; run `pytest -q` |
| T15-T16 quiz generation and API | `rag-guardrails` skill; show a sample generated question with its stored citation in the Walkthrough |
| T17, T18, T20, T21, T22 UI | `react-ui-conventions` skill + **Browser agent** to click through each page and screenshot (use the demo accounts) |
| T19 planner | Pure function + tests; compare output against a hand-calculated example |
| T22 teacher | Test with the seeded fake students; confirm a student gets 403 |

**Add one more skill in T12:** `.agents/skills/quiz-grounding/SKILL.md`
```markdown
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
```
Also add `quiz-grounding` to the rules list in `AGENTS.md`.

---

## 1. What this file adds

| Phase | Adds |
|---|---|
| **Phase 2: Diagnosis** | MCQ quiz generated from the student's own chunks, grounded check, grading, mastery per topic, gap report (Weak / Medium / Strong with reasons), source-only revision page |
| **Phase 3: Plan + Experience** | Time-based revision plan, "Explain this topic" assistant, progress dashboard, Exam Readiness Score, 3-question daily pulse quiz, UI polish, simple teacher dashboard |

### 1.1 Simplifications (deliberate, do not "improve" them)
1. **MCQ only.** Grading is plain code, not an LLM. No free-text answers.
2. **Plan is calculated by code on every request.** No plan table. It updates automatically because it reads the current topic statuses.
3. **Mastery = the latest attempt's score for that topic.** No averages, no decay curves, no spaced-repetition scheduler.
4. **Gap-report reasons are built from templates in code,** not by an LLM.
5. **Explain assistant is stateless.** No chat history table.
6. **No neighbour-chunk logic.** Use the top 3 ranked chunks per topic.
7. **Teacher dashboard is aggregate-only** and built last (optional if time is short).

### 1.2 RAG separation (unchanged from Phase 1)
| Step | Type |
|---|---|
| Pick chunks for a topic | Retrieval (SQL, deterministic) |
| Write question and options | LLM, only from provided chunks |
| Check the question is grounded | Code (evidence quote must exist in the chunk) |
| Grade, compute mastery, build gap report, build plan | Code |
| Answer in Explain assistant | LLM, only from retrieved chunks |
| Revision page | Retrieval only, exact stored text, no LLM |

---

## 2. Definition of Done (Phase 2 + 3)

1. A student can generate a quiz for a chapter (unit), answer it with a confidence tick, submit, and see per-question right/wrong with explanation and citation.
2. Every question has a stored citation (file, page, section) and passed the grounding check.
3. After submit, every tested topic gets a status: WEAK / SHAKY (shown as **Medium**) / MASTERED (shown as **Strong**), plus a reason sentence.
4. Gap report lists all topics (untested ones as "Not tested yet").
5. Revision page shows exact stored chunks for a topic. No LLM is used on this page.
6. A WEAK topic only becomes Strong after the student passes a new re-test quiz. Reading notes alone never changes status.
7. Plan page takes "days" and "hours per day" and returns a day-by-day plan plus a "dropped topics" list. After a better re-test, the plan changes.
8. Explain assistant answers only from the uploaded material with citations, or says it could not find it.
9. Dashboard shows the Exam Readiness Score and the topic score for each attempt.
10. Teacher can create a class, students join with a code, and the teacher sees a topic heatmap. (Last task.)

### Out of scope (do NOT build)
Spaced-repetition scheduling, streaks, push/email reminders, free-text grading, chat history, PDF highlight overlays, parent view, LMS, payments, multi-language FTS, real-time updates.

---

## 3. UI design system (apply to Phase 1 pages too)

Use Tailwind only. Keep a tiny set of reusable components in `frontend/src/components/ui/`.

| Item | Rule |
|---|---|
| Fonts | Inter (system fallback) |
| Colors | Primary indigo-600; Weak red-500; Medium amber-500; Strong green-500; Untested slate-400; background slate-50 (dark mode optional) |
| Components | `Card`, `Button`, `Badge`, `ProgressBar`, `Skeleton`, `EmptyState`, `StatusBadge` (maps WEAK/SHAKY/MASTERED/UNTESTED to color + label), `CitationBadge` |
| Charts | `recharts` only (line chart, bar chart) |
| Engagement | Big Readiness Score ring on the dashboard, one-question-at-a-time quiz with progress bar, instant feedback colors, friendly empty states |
| Rules | Mobile responsive, loading skeletons, no raw JSON or stack traces shown |

**Status naming:** the database keeps `WEAK / SHAKY / MASTERED / UNTESTED`. The UI shows `Weak / Medium / Strong / Not tested`.

---

## 4. Database additions (`004_phase2_3.sql`)

Run after Phase 1 SQL. Enable RLS (`user_id = auth.uid()`) on every table that has `user_id`.

```sql
-- 4.1 User profile with role (student by default)
create table profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  display_name text,
  role text not null default 'student' check (role in ('student','teacher'))
);
-- Auto-create profile on signup
create or replace function handle_new_user() returns trigger language plpgsql security definer as $$
begin
  insert into profiles(id, display_name) values (new.id, split_part(new.email,'@',1));
  return new;
end $$;
create trigger on_auth_user_created after insert on auth.users
  for each row execute function handle_new_user();

-- 4.2 Study time settings and class link on subjects
alter table subjects add column plan_days int default 5;
alter table subjects add column plan_hours_per_day numeric default 2;
alter table subjects add column class_id uuid;           -- set when student joins a class

-- 4.3 Quiz questions (every row carries its own provenance)
create table quiz_questions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  subject_id uuid not null references subjects(id) on delete cascade,
  topic_id uuid not null references syllabus_topics(id) on delete cascade,
  source_chunk_id uuid not null references document_chunks(id) on delete cascade,
  chapter_name text not null,
  topic_name text not null,
  source_file_name text not null,
  page_number int not null,
  section_title text,
  question_text text not null,
  options jsonb not null,                -- ["A text","B text","C text","D text"]
  correct_index int not null check (correct_index between 0 and 3),
  explanation text not null,
  evidence_quote text not null,          -- exact sentence from the chunk
  created_at timestamptz not null default now()
);
create index quiz_questions_topic_idx on quiz_questions (topic_id);

-- 4.4 Attempts
create table quiz_attempts (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  subject_id uuid not null references subjects(id) on delete cascade,
  mode text not null check (mode in ('diagnostic','retest','pulse')),
  unit_name text,                         -- chapter checkpoint (diagnostic)
  status text not null default 'generating'
    check (status in ('generating','ready','submitted','failed')),
  error text,
  created_at timestamptz not null default now(),
  submitted_at timestamptz
);

-- 4.5 Answers (rows are created when the attempt becomes ready, with selected_index null)
create table quiz_answers (
  id uuid primary key default gen_random_uuid(),
  attempt_id uuid not null references quiz_attempts(id) on delete cascade,
  question_id uuid not null references quiz_questions(id) on delete cascade,
  position int not null,
  selected_index int,
  confident boolean not null default false,
  is_correct boolean,
  unique (attempt_id, question_id)
);

-- 4.6 Per-topic score per attempt (powers the progress chart and the gap report)
create table topic_scores (
  attempt_id uuid not null references quiz_attempts(id) on delete cascade,
  topic_id uuid not null references syllabus_topics(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  num_questions int not null,
  num_correct int not null,
  score numeric not null,                 -- 0..1 (confidence-weighted)
  status text not null,                   -- WEAK | SHAKY | MASTERED
  reason text not null,
  created_at timestamptz not null default now(),
  primary key (attempt_id, topic_id)
);

-- 4.7 Classes (Phase 3, teacher feature)
create table classes (
  id uuid primary key default gen_random_uuid(),
  teacher_id uuid not null references auth.users(id) on delete cascade,
  name text not null,
  join_code text not null unique,
  created_at timestamptz not null default now()
);
alter table subjects add constraint subjects_class_fk foreign key (class_id) references classes(id) on delete set null;
```

`syllabus_topics.mastery_score` and `syllabus_topics.status` (already in Phase 1) are updated after every submit. No new mastery table is needed.

---

## 5. PHASE 2: Diagnosis

### 5.1 Quiz generation (`services/quiz_generator.py`)

**Endpoint:** `POST /subjects/{id}/quizzes` body `{mode, unit_name?, topic_ids?}` returns `202 {attempt_id}`. Runs in a FastAPI `BackgroundTask`. The UI polls `GET /quizzes/{attempt_id}` until `status = ready`.

**Which topics (simple rules):**
| Mode | Topics chosen | Questions per topic |
|---|---|---|
| `diagnostic` | all topics of `unit_name` where `chunk_count > 0` (first time: status UNTESTED; also allowed for any status) | 2 |
| `retest` | the `topic_ids` given (or all WEAK/SHAKY topics of the subject if empty, max 8 topics) | 2 |
| `pulse` | the 3 lowest-score topics that are WEAK/SHAKY (if none, 3 random UNTESTED) | 1 each |

Topics with `chunk_count = 0` are skipped and reported as `no_material` (not an error).

**Per topic, do this:**
1. **Retrieve (SQL, no LLM):** take the top 3 chunks from `chunk_topic_map` ordered by `rank desc`, preferring `notes`, then `textbook`. Exclude `pyq` chunks from the source text. Re-test mode: first exclude chunk ids that already have a question for this topic; if fewer than 1 remains, allow reuse.
2. **Prompt the LLM** with the chunks and the database metadata (never let the LLM guess these):
   ```
   chapter_name, topic_name, chunk_id, page_number (for each chunk)
   Rules: Use ONLY the text below. Write N multiple-choice questions (4 options, 1 correct).
   Each question must include "evidence_quote": an exact sentence copied from the text
   that proves the correct answer. Return JSON only. If the text cannot support a question, return an empty list.
   ```
3. **Output schema (Pydantic):**
   ```json
   {"questions":[{"question_text":"...","options":["..","..","..",".."],"correct_index":0,
                   "explanation":"...","evidence_quote":"...","chunk_id":"..."}]}
   ```
4. **Validation (the "grounded check"):** keep a question only if ALL are true:
   - exactly 4 non-empty, distinct options; `correct_index` is 0-3;
   - `chunk_id` is one of the chunks sent for this topic;
   - `evidence_quote` appears in that chunk's `content` (compare after lowercasing and collapsing whitespace);
   - question text is not already stored for this topic.
5. **Save** to `quiz_questions`, filling `chapter_name`, `topic_name`, `source_file_name`, `page_number`, `section_title` from the database (not from the LLM).

**Run topics with a concurrency limit of 4** (`asyncio.Semaphore(4)`).

**Gate B (simple):** after generation, every selected topic (with material) must have at least 1 valid question. Retry only the missing topics once. If still missing, continue and list them in `attempt.error` as a warning ("No question could be made for: ..."). The quiz still opens. If the whole attempt has 0 questions, set `status = failed`.

When done: create `quiz_answers` rows (shuffled order, `position` 1..n), set `status = ready`.

### 5.2 Taking the quiz (API)

| Method | Path | Purpose |
|---|---|---|
| POST | `/subjects/{id}/quizzes` | start generation (above) |
| GET | `/quizzes/{attempt_id}` | status; when ready returns questions in order **without** `correct_index`, `explanation`, `evidence_quote` |
| POST | `/quizzes/{attempt_id}/submit` | body `{answers:[{question_id, selected_index, confident}]}` returns the result |
| GET | `/quizzes/{attempt_id}/result` | full review (after submit only) |
| GET | `/subjects/{id}/quizzes` | list attempts with date, mode, overall score |

The submit endpoint must reject a second submit (409) and unknown question ids (400).

### 5.3 Grading and mastery (`services/grading.py`): pure functions, unit-tested

```
For each answer:
  is_correct = (selected_index == correct_index)
  points = 1.0 if correct and confident
           0.5 if correct and not confident     (lucky guess / unsure)
           0.0 if wrong

For each topic in the attempt:
  score = sum(points) / num_questions          (0..1)
  status = WEAK     if score < 0.5
           SHAKY    if 0.5 <= score < 0.8
           MASTERED if score >= 0.8
```
- Save one row per topic in `topic_scores`, then update `syllabus_topics.mastery_score = score` and `status` for those topics (latest attempt wins).
- **Re-test gate:** status only changes through a quiz submit. Reading notes never changes it. A WEAK topic becomes MASTERED only when a later attempt scores >= 0.8 on it (re-test questions come from different chunks when possible).

**Reason sentence (template, no LLM):** build in `reason_builder.py`:
```
WEAK:   "You got {wrong} of {total} questions wrong. Missed areas: {section_titles}."
SHAKY:  "You got {correct} of {total} right, but {unsure} answers were unsure or guesses. Review: {section_titles}."
STRONG: "You answered {correct} of {total} correctly with confidence."
```
`section_titles` = distinct `section_title` (fallback `topic_name`) of the missed/unsure questions, max 3.

### 5.4 Gap report (`GET /subjects/{id}/gap-report`)

Returns topics grouped by status with fields: `topic_id, unit_name, topic_name, status, score, reason, exam_value, last_attempt_id`. Untested topics are returned with `status = UNTESTED` and reason `"Not tested yet"`. Also returns counts `{weak, medium, strong, untested}` and `tested_topics / total_topics` (e.g. "24 / 60 topics diagnosed").

**Gap report UI:** summary cards for the 4 counts, a progress bar for "topics diagnosed", then 3 colored sections (Weak first, sorted by `exam_value` desc) with reason text and two buttons: **Revise** and **Re-test**.

### 5.5 Source-only revision (`GET /topics/{id}/chunks`, already exists in Phase 1)

- Reuse the Phase 1 endpoint: exact chunks ordered notes, textbook, pyq, then `chunk_index ASC`. **No LLM.**
- **Simple highlight (frontend only):** take words (length >= 5) from the topic's wrong questions' `evidence_quote` and bold matching words in the chunk text. If this is hard, skip it (optional).
- Each card shows the provenance badge `Source: file • Page N • Section X` and the "Open PDF at page" button from Phase 1.
- At the bottom: a **"I've revised, test me"** button which starts a `retest` quiz for this topic.

### 5.6 Phase 2 UI pages

| Route | Page |
|---|---|
| `/subjects/:id/quiz` | Quiz setup: choose chapter (unit) with topic count and "tested X/Y"; "Start diagnostic" |
| `/quiz/:attemptId` | Generating spinner, then one question at a time: progress bar, 4 options, "I'm sure" toggle, Next, Submit |
| `/quiz/:attemptId/result` | Score, per-question review: right/wrong, explanation, quoted evidence, `CitationBadge` (file, page, section), "Read exact note" link |
| `/subjects/:id/gap-report` | Gap report (5.4) |
| `/topics/:id/revise` | Revision page (5.5) |

During the quiz, show the unit and topic as a small badge only (the question's citation is shown after submit).

---

## 6. PHASE 3: Plan + Experience

### 6.1 Revision plan (`services/planner.py`): pure function, no LLM, no table

**Endpoints:**
- `PATCH /subjects/{id}/plan-settings` body `{plan_days, plan_hours_per_day}` (validate 1-60 days, 0.5-12 hours).
- `GET /subjects/{id}/plan` calculates and returns the plan on every call.

**Algorithm:**
```
1. eligible = topics where status != MASTERED and chunk_count > 0
2. gap      = 1 - (mastery_score or 0)                 # untested topics: gap = 1
3. priority = gap * (0.3 + 0.7 * exam_value)            # works even with no PYQs
4. minutes  = 40 if status in (WEAK, UNTESTED) else 20  # constants in config
5. sort eligible by priority desc
6. capacity per day = plan_hours_per_day * 60
7. first-fit: put each topic into the first day with enough minutes left
   if no day fits -> add to "dropped" with reason "Not enough time"
8. Return {days:[{day:1, total_minutes, items:[{topic_id, topic_name, unit_name, status,
          minutes, priority, why}]}], dropped:[...], summary}
```
`why` is a template: `"Weak topic, exam value high (14 marks in 3 papers)"`. When the topic has no PYQ data: `"Weak topic"`.

Each plan item has two actions: **Revise** (opens revision page) and **Re-test**.

**Auto-update:** because the plan is computed from current statuses, after a good re-test the topic leaves the plan. Show a small "Plan updated" note when the plan changes (frontend compares with the previous response stored in component state).

### 6.2 Explain this topic (`POST /subjects/{id}/ask`)

Body `{question, topic_id?}`. Stateless.
1. **Retrieve:** SQL over `document_chunks` of the subject (exclude `pyq`) using an OR tsquery built from the question:
   ```sql
   replace(plainto_tsquery('english', :q)::text, '&', '|')::tsquery
   ```
   Rank with `ts_rank_cd`, take the top 5. If `topic_id` is given, restrict to chunks in `chunk_topic_map` for that topic.
2. If no chunk matches: return `{answer: "I couldn't find this in your uploaded material.", citations: []}`. **Do not call the LLM.**
3. **Generate:** LLM prompt "Answer using ONLY the passages. If the passages do not contain the answer, say so. Return JSON `{answer, used_chunk_ids}`."
4. **Validate:** `used_chunk_ids` must be a subset of the retrieved ids; build citations (`file, page, section`) from the database. If the list is empty or invalid, return the "couldn't find" reply.
5. UI: a simple chat-like box on the topic page and the Subject page. No history is saved. Show citations under each answer.

### 6.3 Progress dashboard (`GET /subjects/{id}/dashboard`)

Returns:
```json
{
  "readiness": 62,
  "counts": {"weak":4,"medium":6,"strong":9,"untested":6},
  "attempts": [{"attempt_id":"..","date":"..","mode":"diagnostic","overall_score":0.4}],
  "topic_history": [{"topic_name":"Paging","points":[{"attempt_no":1,"score":0.4},{"attempt_no":3,"score":0.75}]}]
}
```
**Exam Readiness Score:**
```
weight_i  = 0.5 + exam_value_i
readiness = round( 100 * sum(weight_i * mastery_i) / sum(weight_i) )   # untested mastery_i = 0
```
**UI:** big readiness ring ("62% ready for finals"), counts, a line chart of overall score per attempt, a topic picker showing that topic's score across attempts ("Attempt 1: 40%, Attempt 3: 75%"), and a button **"Daily 5-minute pulse"** which starts a `pulse` quiz (3 questions).

### 6.4 Teacher dashboard (simple, build LAST)

**Roles:** `profiles.role = 'teacher'` shows a "Teacher" menu item. Teacher endpoints return 403 for students.

| Method | Path | Purpose |
|---|---|---|
| POST | `/classes` | teacher creates class `{name}`; server makes a 6-character `join_code` |
| GET | `/classes` | teacher's classes |
| POST | `/classes/join` | student sends `{join_code, subject_id}`; sets `subjects.class_id` |
| GET | `/classes/{id}/heatmap` | aggregate per topic |
| GET | `/classes/{id}/brief` | pre-lecture brief |

**Heatmap logic (backend uses the service-role key; check `classes.teacher_id == jwt.sub`):**
```
Join syllabus_topics of all subjects where subjects.class_id = :class
Group by lower(trim(topic_name)).
For each group: students_tested, students_weak (status WEAK), pct_weak = weak / tested, avg_score.
Return sorted by pct_weak desc.
```
Only aggregate numbers are returned (no student names). Topics are matched by name, so the demo class should use the same syllabus (known limitation; note it in README).

**Brief (pre-lecture):** take the top 3 topics by `pct_weak`; for each, find the 2 most-missed `quiz_questions` (most wrong answers across the class). Build 3 bullets with a template: `"{pct}% of the class struggled with {topic}. Most missed: {question_text}."` Optional upgrade: one LLM call to rewrite these 3 template bullets into plain teacher language, using only that input. Fall back to the template if the call fails.

**UI:** a teacher page with the class list and join code, a heatmap (grid of topic tiles colored by `pct_weak`: green < 30%, amber 30-60%, red > 60%), and a "Pre-lecture brief" card with the 3 bullets.

---

## 7. API summary (new in this file)

```
POST   /subjects/{id}/quizzes              start quiz (mode: diagnostic | retest | pulse)
GET    /subjects/{id}/quizzes              list attempts
GET    /quizzes/{attempt_id}               status + questions (no answers)
POST   /quizzes/{attempt_id}/submit        grade + update mastery
GET    /quizzes/{attempt_id}/result        review with explanations + citations
GET    /subjects/{id}/gap-report           weak / medium / strong / untested
PATCH  /subjects/{id}/plan-settings        days + hours per day
GET    /subjects/{id}/plan                 calculated plan + dropped topics
POST   /subjects/{id}/ask                  Explain assistant (RAG)
GET    /subjects/{id}/dashboard            readiness, attempts, topic history
POST   /classes   GET /classes   POST /classes/join
GET    /classes/{id}/heatmap   GET /classes/{id}/brief
```
Same auth and error format as Phase 1. Always check `user_id` ownership on every attempt, question and subject.

---

## 8. File additions

```
backend/app/
  api/        routes_quiz.py, routes_gap.py, routes_plan.py, routes_ask.py,
              routes_dashboard.py, routes_classes.py
  services/   quiz_generator.py, grading.py, reason_builder.py, planner.py,
              ask.py, dashboard.py, classes.py
  schemas/    quiz.py (LLM output + API models), plan.py, dashboard.py
  sql/        004_phase2_3.sql, 005_rls_phase2_3.sql
  tests/      test_grading.py, test_grounding.py, test_reason_builder.py,
              test_planner.py, test_readiness.py, test_ask.py, test_heatmap.py
frontend/src/
  pages/      QuizSetup, QuizRun, QuizResult, GapReport, Revise, Plan, Dashboard, Teacher
  components/ui/  Card, Button, Badge, ProgressBar, Skeleton, EmptyState, StatusBadge, CitationBadge,
                  ReadinessRing, Heatmap, AskBox
```

---

## 9. Error handling and edge cases

| Case | Behavior |
|---|---|
| Topic has no material | Skipped in quiz, shown as "No material found", excluded from the plan |
| LLM returns bad JSON or ungrounded question | Retry once for that topic, then skip it (Gate B warning) |
| Whole quiz has 0 valid questions | `status = failed` with a friendly message and a Retry button |
| Student leaves quiz midway | Attempt stays `ready`; they can resume (answers saved only on submit) |
| Submit twice | 409 |
| All topics Strong | Plan returns empty days and a "You're on track" message |
| Plan time too small | Items go to `dropped` with reason |
| Ask question has no matching chunks | "Couldn't find this in your uploaded material" (no LLM call) |
| Teacher role missing | 403 on teacher endpoints |
| No PYQs uploaded | `exam_value = 0`, formulas still work (see priority and readiness weights) |

---

## 10. Demo data (extend Phase 1 seed)
- Demo student: `demo@gapfinder.app` / `Demo@12345`.
- Demo teacher: `teacher@gapfinder.app` / `Demo@12345` (profile `role = 'teacher'`), with one class and join code `DEMO01`.
- Seed script also creates 5 fake students with the same demo subject topics and random statuses/scores, linked to the class, so the heatmap is not empty.
- Pre-run two attempts for the demo student (low first, better second) so the dashboard chart and plan change are visible immediately.

---

## 11. Testing and acceptance

### 11.1 Unit tests
| Test | Asserts |
|---|---|
| `test_grading` | points 1 / 0.5 / 0; thresholds 0.5 and 0.8 exactly; division guard |
| `test_grounding` | question dropped when the evidence quote is not in the chunk, when `chunk_id` is foreign, with duplicate options, or with `correct_index` out of range |
| `test_reason_builder` | each status gives the right sentence; at most 3 sections |
| `test_planner` | priority order, first-fit, dropped list, empty plan when all Strong, no PYQ case |
| `test_readiness` | untested counts as 0; result 0-100 |
| `test_ask` | no chunks returns the "couldn't find" reply without an LLM call; invalid `used_chunk_ids` rejected |
| `test_heatmap` | grouping by lowercase topic name; student gets 403; the teacher cannot read another teacher's class |

### 11.2 Acceptance checklist (manual)
- [ ] Start a diagnostic quiz for one unit. It becomes ready; every question shows a citation after submit.
- [ ] Submit with a mix of correct, wrong and unsure answers. Statuses match the formula.
- [ ] Gap report shows reason text and the "X / Y topics diagnosed" bar.
- [ ] Revision page shows exact stored text (no LLM calls in logs for this route).
- [ ] Reading notes does not change status. A re-test with >= 80% turns Weak into Strong.
- [ ] Plan shows day-by-day topics and dropped topics. After a good re-test, the plan changes.
- [ ] Ask "explain X" returns an answer with citations; an unrelated question returns "couldn't find".
- [ ] Dashboard shows the readiness score, and the line chart shows 2+ attempts.
- [ ] Pulse quiz creates exactly 3 questions from the weakest topics.
- [ ] Teacher sees the heatmap and a 3-bullet brief; the student cannot open the teacher routes.
- [ ] Another user cannot read any attempt, plan or gap report of the demo student.

---

## 12. Build tasks (continue from Phase 1; each ends with a CHECK)

**T12: DB additions.** Write and run `004_phase2_3.sql` and `005_rls_phase2_3.sql`.
CHECK: tables exist; RLS blocks cross-user reads; a new signup gets a `profiles` row.

**T13: UI design system.** Create the shared `components/ui` set and apply it to the Phase 1 pages.
CHECK: Phase 1 pages still work and use the new components; mobile layout is OK.

**T14: Grading, reason and grounding functions (pure code).** `grading.py`, `reason_builder.py`, the grounding validator, plus their unit tests.
CHECK: `test_grading`, `test_grounding`, `test_reason_builder` pass.

**T15: Quiz generator + Gate B.** `quiz_generator.py`, the retrieval query, the LLM prompt and the schema, saving questions.
CHECK: for one demo unit, questions are saved, each with a valid `source_chunk_id`, a page and an evidence quote that exists in the chunk.

**T16: Quiz API.** Start, status, submit, result endpoints, topic score and mastery update.
CHECK: after submit, `topic_scores` and `syllabus_topics.status` match the formula; a second submit returns 409.

**T17: Quiz UI.** Setup, run and result pages.
CHECK: a complete quiz can be taken on mobile width; citations show after submit.

**T18: Gap report + revision page + re-test.** Gap-report endpoint and page, revision page, the "test me" button.
CHECK: a WEAK topic is not changed by opening the revision page; it changes only after a passing re-test.

**T19: Planner.** `planner.py`, settings endpoint, plan page.
CHECK: `test_planner` passes; changing days/hours changes the plan; a better re-test removes the topic.

**T20: Explain assistant.** `ask.py`, endpoint and AskBox.
CHECK: answers carry citations; an off-topic question gets the "couldn't find" reply.

**T21: Dashboard + readiness + pulse.** Endpoint, ring, charts, pulse button.
CHECK: readiness matches a hand calculation on the seed data; the chart shows attempts.

**T22: Teacher dashboard (optional if time is short).** Classes, join, heatmap, brief, Teacher page, seed data.
CHECK: `test_heatmap` passes; the heatmap shows seeded students; a student gets 403.

**T23: Polish and README.** Final error messages, empty states, the README section "How retrieval and generation are kept separate" (use the table in 1.2), known limitations, demo script.
CHECK: the full 11.2 checklist passes on a fresh setup.

---

## 13. Open items / assumptions

| # | Item | Default |
|---|---|---|
| A1 | Quiz generation runs in a FastAPI background task and the UI polls | Keep it; no queue service |
| A2 | Topic matching across students (teacher heatmap) is by topic name | Demo class uses the same syllabus |
| A3 | Confidence is a single "I'm sure" toggle per question | Keep it simple |
| A4 | LLM provider is the one chosen for Phase 1 (`LlmClient`) | No new provider |
| A5 | Teacher feature may be dropped if time is short; nothing else depends on it | Build T22 last |

---
---

# APPENDICES (PHASE 2 + 3): EXACT DETAILS, NO GUESSING

> **Precedence:** if the main text and an appendix differ, **the appendix wins**. Appendices A to L of `spec.md` also apply (same locked decisions, error format, auth, and conventions). If anything is unclear, ASK; never assume.

---

## Appendix M. Constants and rules (add to `core/config.py`)

| Name | Value |
|---|---|
| `QUESTIONS_PER_TOPIC_DIAGNOSTIC` / `_RETEST` / `_PULSE` | 2 / 2 / 1 |
| `QUIZ_CHUNKS_PER_TOPIC` | 3 |
| `QUIZ_MAX_CHARS_PER_TOPIC` | 6000 (truncate the joined chunk text at a paragraph boundary) |
| `QUIZ_TOPIC_CONCURRENCY` | 4 |
| `RETEST_MAX_TOPICS` | 8 |
| `PULSE_TOPICS` | 3 |
| `WEAK_BELOW` / `MASTERED_FROM` | 0.5 / 0.8 |
| `POINTS_CORRECT_SURE` / `_UNSURE` / `_WRONG` | 1.0 / 0.5 / 0.0 |
| `PLAN_MIN_WEAK` / `PLAN_MIN_SHAKY` | 40 / 20 minutes (UNTESTED uses the WEAK value) |
| `PLAN_PRIORITY_BASE` / `PLAN_PRIORITY_EXAM` | 0.3 / 0.7 |
| `READINESS_WEIGHT_BASE` | 0.5 |
| `ASK_TOP_CHUNKS` | 5 |
| `ASK_MAX_QUESTION_CHARS` | 500 |
| `CLASS_JOIN_CODE_LEN` | 6 (uppercase letters and digits, excluding `0 O 1 I`) |
| `LLM_OUTPUT_TOKENS_QUIZ` | 2048 |

**Definition override:** "has study material" for a topic means it has at least one linked chunk whose `source_type` is `notes` or `textbook`. PYQ chunks alone do **not** count. Use this definition (not `chunk_count > 0`) for quiz eligibility and the plan. SQL:
```sql
exists (select 1 from chunk_topic_map m join document_chunks c on c.id = m.chunk_id
        where m.topic_id = t.id and c.source_type in ('notes','textbook'))
```

**Rebuild rule:** when Phase 1 `/process` is re-run, also delete this subject's `quiz_answers`, `quiz_attempts`, `topic_scores`, `quiz_questions` (they point to chunks that are deleted). The UI warns first: "Rebuilding will reset your quiz progress."

---

## Appendix N. Quiz prompts, validation and shuffling (exact)

### N.1 Quiz generation prompt (one call per topic)
**System:**
```
You write multiple-choice exam questions for a student, using ONLY the source passages provided.
Rules:
1. Every question must be answerable from the passages. Never use outside knowledge.
2. Write exactly {{n}} question(s) about the topic "{{topic_name}}" (chapter: "{{chapter_name}}").
3. Each question has exactly 4 options. Exactly one is correct. The wrong options must be plausible but clearly wrong according to the passages.
4. "evidence_quote" must be ONE sentence copied word for word from a passage, which proves the correct answer.
5. "chunk_id" must be the id of the passage that contains the evidence_quote.
6. "explanation" is 1-2 sentences explaining why the correct option is right, in your own words, based on the passage.
7. Do not mention "the passage" or "the text" in the question or options. Do not use "all of the above" or "none of the above".
8. If the passages cannot support a good question, return {"questions": []}.
Vary difficulty: one conceptual question and one applied/detail question when n >= 2.
```
**User:**
```
Passages:
{{#each chunks}}
[chunk_id: {{id}} | file: {{file_name}} | page: {{page_number}} | section: {{section_title}}]
{{content}}

{{/each}}
Return JSON: {"questions":[{"question_text":"","options":["","","",""],"correct_index":0,
"explanation":"","evidence_quote":"","chunk_id":""}]}
```
(Render the loop in Python; do not send template syntax.) Retest mode adds the line: `Avoid these existing questions: {{existing_question_texts}}`.

### N.2 Grounding validation (`validate_question(q, chunks_by_id) -> bool`)
All must hold:
1. `len(options) == 4`, all non-empty after strip, all distinct (case-insensitive).
2. `0 <= correct_index <= 3`.
3. `chunk_id in chunks_by_id`.
4. `normalize(evidence_quote)` is a substring of `normalize(chunk.content)` and has at least 5 words.
5. `question_text` has at least 10 characters and does not already exist for this topic (case-insensitive).
6. None of the options (case-insensitive) equals "all of the above" or "none of the above".

`normalize(s)`: lowercase; replace curly quotes `‘ ’ “ ”` with `' "`; replace en/em dashes with `-`; collapse all whitespace to single spaces; strip.

### N.3 Option shuffling (code, after validation)
LLMs bias toward putting the correct answer first. After validation, shuffle the 4 options with `random.shuffle` on `(option, is_correct)` pairs and recompute `correct_index`. Store the shuffled order. Shuffle question order per attempt when creating `quiz_answers.position`.

### N.4 Provenance fields saved on each question
`chapter_name = syllabus_topics.unit_name`, `topic_name = syllabus_topics.topic_name`, `source_chunk_id = q.chunk_id`, `source_file_name`, `page_number`, `section_title` come from the chunk's database row (not the LLM).

### N.5 Retry and failure
Per topic: if the validated list has fewer questions than requested, make **one** more LLM call asking only for the missing number. Keep what is valid. A topic with zero valid questions is reported in `attempt.error` as `No question could be made for: <topic names>`. If the whole attempt has zero questions, `status = failed`, `error = "We couldn't create questions from your material. Please try again or check that your notes cover this chapter."`.

---

## Appendix O. SQL for Phase 2 and 3

**Chunks for quiz generation (per topic):**
```sql
select c.id, c.content, c.page_number, c.section_title, c.source_type, f.file_name, m.rank
from chunk_topic_map m
join document_chunks c on c.id = m.chunk_id
join source_files f on f.id = c.source_file_id
where m.topic_id = %(topic)s
  and c.source_type in ('notes','textbook')
  and (%(exclude)s::uuid[] is null or c.id <> all(%(exclude)s::uuid[]))
order by case c.source_type when 'notes' then 1 else 2 end, m.rank desc
limit 3;
```
`exclude` (retest only) = `select source_chunk_id from quiz_questions where topic_id = %(topic)s`. If that returns zero rows, run the query again with `exclude = null`.

**Topic selection for diagnostic:**
```sql
select t.id, t.topic_name, t.unit_name from syllabus_topics t
where t.subject_id = %s and t.user_id = %s and t.unit_name = %s
  and exists (select 1 from chunk_topic_map m join document_chunks c on c.id = m.chunk_id
              where m.topic_id = t.id and c.source_type in ('notes','textbook'))
order by t.topic_order;
```

**Retest / pulse topic selection:**
```sql
-- retest with no topic_ids: weakest first
select t.id, t.topic_name, t.unit_name from syllabus_topics t
where t.subject_id = %s and t.user_id = %s and t.status in ('WEAK','SHAKY')
order by t.mastery_score asc nulls first limit 8;
-- pulse: same query, limit 3. If fewer than 3 rows, top up with UNTESTED topics (that have study material), random order.
```

**Gap report (one row per topic with latest reason):**
```sql
select t.id, t.unit_order, t.unit_name, t.topic_order, t.topic_name, t.status, t.mastery_score,
       t.exam_value, t.pyq_total_marks, t.pyq_frequency, ls.reason, ls.attempt_id,
       exists (select 1 from chunk_topic_map m join document_chunks c on c.id = m.chunk_id
               where m.topic_id = t.id and c.source_type in ('notes','textbook')) as has_material
from syllabus_topics t
left join lateral (
  select ts.reason, ts.attempt_id from topic_scores ts
  join quiz_attempts a on a.id = ts.attempt_id
  where ts.topic_id = t.id order by a.created_at desc limit 1) ls on true
where t.subject_id = %s and t.user_id = %s
order by t.unit_order, t.topic_order;
```

**Per-attempt overall score and per-topic history (dashboard):**
```sql
select a.id as attempt_id, a.created_at, a.mode,
       sum(ts.score * ts.num_questions) / nullif(sum(ts.num_questions), 0) as overall_score
from quiz_attempts a join topic_scores ts on ts.attempt_id = a.id
where a.subject_id = %s and a.user_id = %s and a.status = 'submitted'
group by a.id order by a.created_at;

select t.id as topic_id, t.topic_name, ts.score, a.created_at,
       row_number() over (partition by ts.topic_id order by a.created_at) as attempt_no
from topic_scores ts join quiz_attempts a on a.id = ts.attempt_id
join syllabus_topics t on t.id = ts.topic_id
where a.subject_id = %s and a.user_id = %s order by t.topic_order, a.created_at;
```
(`attempt_no` is numbered **per topic**: that topic's 1st, 2nd, 3rd test.)

**Ask: retrieval:**
```sql
select c.id, c.content, c.page_number, c.section_title, f.file_name,
       ts_rank_cd(c.tsv, q.query) as rank
from document_chunks c
join source_files f on f.id = c.source_file_id,
     lateral (select replace(plainto_tsquery('english', %(q)s)::text, '&', '|')::tsquery as query) q
where c.subject_id = %(subject)s and c.user_id = %(uid)s
  and c.source_type in ('notes','textbook')
  and c.tsv @@ q.query
  and (%(topic)s::uuid is null or c.id in (select chunk_id from chunk_topic_map where topic_id = %(topic)s))
order by rank desc limit 5;
```
If `plainto_tsquery` returns an empty query (only stop words), return the "couldn't find" reply.

**Heatmap (teacher; run with the service connection after checking `classes.teacher_id`):**
```sql
select lower(trim(t.topic_name)) as topic_key, min(t.topic_name) as topic_name, min(t.unit_name) as unit_name,
       count(*) filter (where t.status <> 'UNTESTED') as students_tested,
       count(*) filter (where t.status = 'WEAK')      as students_weak,
       avg(t.mastery_score) filter (where t.status <> 'UNTESTED') as avg_score
from syllabus_topics t join subjects s on s.id = t.subject_id
where s.class_id = %s
group by lower(trim(t.topic_name));
```
In Python: `pct_weak = students_weak / students_tested` (0 if none tested); sort by `pct_weak` desc, then `students_tested` desc. Topics with `students_tested = 0` are returned last with `pct_weak = null` (grey tile).

**Most-missed questions for a topic (brief):**
```sql
select q.id, q.question_text, count(*) as wrong_count
from quiz_answers a
join quiz_questions q on q.id = a.question_id
join quiz_attempts at on at.id = a.attempt_id
join subjects s on s.id = at.subject_id
where s.class_id = %s and a.is_correct = false and lower(trim(q.topic_name)) = %s
group by q.id order by wrong_count desc limit 2;
```

---

## Appendix P. Function signatures, formulas and worked examples (use as unit-test data)

### P.1 Signatures
```python
# services/grading.py
def points_for(is_correct: bool, confident: bool) -> float
def status_for(score: float) -> str                      # WEAK | SHAKY | MASTERED
def score_topic(answers: list[AnswerRow]) -> TopicScore  # num_questions, num_correct, score, status

# services/reason_builder.py
def build_reason(status: str, total: int, correct: int, unsure_correct: int, missed_sections: list[str]) -> str

# services/quiz_generator.py
async def generate_attempt(attempt_id: str, subject_id: str, user_id: str, mode: str,
                           unit_name: str | None, topic_ids: list[str] | None) -> None
def validate_question(q: LlmQuestion, chunks_by_id: dict[str, ChunkRow], existing_texts: set[str]) -> bool
def normalize(s: str) -> str

# services/planner.py
def build_plan(topics: list[PlanTopic], days: int, hours_per_day: float) -> PlanResult
def priority(status: str, mastery: float | None, exam_value: float) -> float

# services/dashboard.py
def readiness(topics: list[ReadinessTopic]) -> int

# services/ask.py
async def answer_question(subject_id: str, user_id: str, question: str, topic_id: str | None) -> AskResult

# services/classes.py
def make_join_code() -> str
def build_heatmap(rows) -> list[HeatTile]
def build_brief(heatmap, missed_by_topic) -> list[str]
```
`status_for`: `score < 0.5 -> WEAK`, `0.5 <= score < 0.8 -> SHAKY`, `score >= 0.8 -> MASTERED` (use exactly these comparisons; scores are rounded to 4 decimals before comparing).

### P.2 Grading examples
| Answers (topic with 4 questions) | score | status |
|---|---|---|
| correct+sure, correct+unsure, wrong, wrong | (1 + 0.5 + 0 + 0) / 4 = 0.375 | WEAK |
| correct+sure, wrong | 0.5 | SHAKY (boundary) |
| 5 questions: 4 correct+sure, 1 wrong | 0.8 | MASTERED (boundary) |
| 2 questions: both correct+unsure | 0.5 | SHAKY |

### P.3 Reason templates (exact)
```
WEAK:     "You got {wrong} of {total} questions wrong. Review: {sections}."
SHAKY:    "You got {correct} of {total} right, but {unsure} answer(s) were unsure or guesses. Review: {sections}."
MASTERED: "You answered {correct} of {total} correctly with confidence."
```
`wrong = total - correct`. `{sections}` = up to 3 distinct section titles (missed or unsure questions), joined by `; `; if none have a title use the topic name. For SHAKY with `unsure = 0` (all confident but some wrong) use: `"You got {correct} of {total} right. Review: {sections}."`

### P.4 Planner worked example (use as `test_planner`)
Settings: 2 days, 1 hour per day (60 min per day). Topics:
| id | status | mastery | exam_value | priority | minutes |
|---|---|---|---|---|---|
| T1 | WEAK | 0.2 | 0.9 | 0.8 x (0.3 + 0.63) = **0.744** | 40 |
| T2 | WEAK | 0.0 | 0.1 | 1.0 x (0.3 + 0.07) = **0.37** | 40 |
| T3 | SHAKY | 0.6 | 0.5 | 0.4 x (0.3 + 0.35) = **0.26** | 20 |
| T4 | UNTESTED | null | 0.0 | 1.0 x 0.3 = **0.30** | 40 |

Sorted: T1, T2, T4, T3 (ties broken by `topic_order`). First-fit result: **Day 1 = T1 (40) + T3 (20) = 60 min; Day 2 = T2 (40); Dropped = T4** with reason `"Not enough time"`. Topics that are MASTERED, or that have no study material, are not in the plan (no-material topics are listed in a separate `no_material` array with text "Add notes for this topic").

### P.5 Readiness worked example
Topic A: exam_value 0.5, mastery 0.8 (weight 1.0). Topic B: exam_value 0.0, UNTESTED (weight 0.5, mastery 0). `readiness = int(100 * (1.0*0.8 + 0.5*0) / (1.0 + 0.5) + 0.5) = 53`. With zero topics, readiness = 0.

### P.6 Class join code
`make_join_code()` returns 6 characters from `ABCDEFGHJKLMNPQRSTUVWXYZ23456789`; retry on unique violation (max 5 times).

---

## Appendix Q. Prompts for Explain and Brief

### Q.1 Explain assistant
**System:**
```
You are a study helper. Answer the student's question using ONLY the passages provided.
If the passages do not contain the answer, set "answer" to "I couldn't find this in your uploaded material." and "used_chunk_ids" to [].
Keep the answer under 150 words, in simple language. Do not mention "the passages". Do not use outside knowledge.
```
**User:**
```
Passages:
[chunk_id: <id> | file: <name> | page: <n> | section: <title>]
<content>
...
Question: {{question}}
Return JSON: {"answer":"","used_chunk_ids":[""]}
```
**Validation:** `used_chunk_ids` non-empty, every id was in the retrieved set. Otherwise return the "couldn't find" reply. Response citations: `[{chunk_id, file_name, page_number, section_title}]` built from the database for the used ids only. Reject questions longer than `ASK_MAX_QUESTION_CHARS` with `400 VALIDATION_ERROR`.

### Q.2 Teacher brief (optional LLM rewrite)
**System:** `You help a teacher prepare. Rewrite the three bullet points in clear, short language. Do not add facts, numbers or topics that are not in the input. Keep each bullet under 30 words.`
**User:** `Bullets:\n1. ...\n2. ...\n3. ...\nReturn JSON: {"bullets":["","",""]}`. Validate: exactly the same number of bullets as the input; each contains the same topic name and percentage as its input bullet (string check). Otherwise use the template bullets. The route returns `source: "template" | "llm"`.

---

## Appendix R. API examples

**POST `/subjects/{id}/quizzes`** request `{"mode":"diagnostic","unit_name":"Unit 3: Memory Management"}` -> `202 {"attempt_id":".."}`. Errors: `400 NO_TOPICS` (no topic has study material in that unit), `409 PIPELINE_BUSY` (subject still processing), `400 VALIDATION_ERROR` (diagnostic without `unit_name`).

**GET `/quizzes/{attempt_id}`** while generating: `{"attempt_id":"..","status":"generating"}`. When ready:
```json
{"attempt_id":"..","status":"ready","mode":"diagnostic","unit_name":"Unit 3: Memory Management",
 "warning":null,
 "questions":[{"question_id":"..","position":1,"topic_id":"..","topic_name":"Paging","chapter_name":"Unit 3: Memory Management",
               "question_text":"..","options":["..","..","..",".."]}]}
```
The questions never include the answer, explanation, evidence or citation before submit. After submit the same endpoint returns `status:"submitted"` and the client should call `/result`.

**POST `/quizzes/{attempt_id}/submit`** request:
```json
{"answers":[{"question_id":"..","selected_index":2,"confident":true}]}
```
Rules: every question of the attempt must be answered (`selected_index` 0-3; otherwise `400 VALIDATION_ERROR` "Please answer all questions"). Response = the same payload as `/result`.

**GET `/quizzes/{attempt_id}/result`**
```json
{"attempt_id":"..","overall_score":0.625,"correct":5,"total":8,
 "topics":[{"topic_id":"..","topic_name":"Paging","score":0.75,"status":"SHAKY","reason":"..."}],
 "questions":[{"question_id":"..","question_text":"..","options":[".."],"selected_index":2,"correct_index":1,
   "is_correct":false,"confident":true,"explanation":"..","evidence_quote":"..",
   "citation":{"file_id":"..","file_name":"OS_Notes.pdf","page_number":14,"section_title":"3.2 Paging","chunk_id":".."}}]}
```
`overall_score = sum(points) / total questions`. Result is `404 NOT_FOUND` for attempts that are not submitted (`409 NOT_SUBMITTED` is used instead of 404 for an owned, unsubmitted attempt).

**GET `/subjects/{id}/gap-report`**
```json
{"counts":{"weak":4,"medium":6,"strong":9,"untested":5},"tested":19,"total":24,
 "topics":[{"topic_id":"..","unit_name":"..","topic_name":"..","status":"WEAK","label":"Weak","score":0.375,
            "reason":"..","exam_value":0.82,"has_material":true}]}
```
Topics are returned in syllabus order; the UI groups and sorts. `label` mapping: WEAK=Weak, SHAKY=Medium, MASTERED=Strong, UNTESTED=Not tested.

**GET `/subjects/{id}/plan`**
```json
{"settings":{"plan_days":5,"plan_hours_per_day":2},
 "days":[{"day":1,"total_minutes":110,"items":[{"topic_id":"..","topic_name":"..","unit_name":"..","status":"WEAK","minutes":40,"priority":0.744,"why":"Weak topic, exam value high (14 marks in 3 papers)"}]}],
 "dropped":[{"topic_id":"..","topic_name":"..","reason":"Not enough time"}],
 "no_material":[{"topic_id":"..","topic_name":".."}],
 "summary":{"planned_topics":12,"dropped_topics":2,"total_minutes":540}}
```
`why` templates: `"{Weak|Medium|Not tested} topic"` + (if `pyq_total_marks > 0`) `", {marks} marks in {freq} paper(s)"`; exam value above 0.6 adds the words `"exam value high"` after the label.

**POST `/subjects/{id}/ask`** request `{"question":"What is Belady's anomaly?","topic_id":null}` -> `{"answer":"..","citations":[{"chunk_id":"..","file_name":"..","page_number":14,"section_title":".."}]}`.

**GET `/subjects/{id}/dashboard`** as in Section 6.3, with `readiness` an integer 0-100 and `attempts[].overall_score` a number 0-1.

**Classes:** `POST /classes {"name":"CSE-A"}` -> `{"id":"..","name":"CSE-A","join_code":"K7M2QX"}`. `POST /classes/join {"join_code":"K7M2QX","subject_id":".."}` -> `{"class_name":"CSE-A"}` (errors: `404 NOT_FOUND` unknown code, `409 ALREADY_JOINED`). `GET /classes/{id}/heatmap` -> `{"students":5,"tiles":[{"topic_name":"Paging","unit_name":"..","students_tested":5,"students_weak":4,"pct_weak":0.8,"avg_score":0.31,"color":"red"}]}` where `color` is `green` (< 0.3), `amber` (0.3 to 0.6 inclusive), `red` (> 0.6), `grey` (null). `GET /classes/{id}/brief` -> `{"bullets":["..",".."],"source":"template"}`; `students` counts distinct subjects with that `class_id`.

### Extra error codes (add to Appendix J.1 of `spec.md`)
| HTTP | code | When |
|---|---|---|
| 400 | `NO_TOPICS` | no topic with study material for the request |
| 409 | `NOT_SUBMITTED` | result requested before submit |
| 409 | `ALREADY_SUBMITTED` | submit called twice |
| 409 | `ALREADY_JOINED` | subject already in a class |
| 403 | `FORBIDDEN` | student calls a teacher route |

---

## Appendix S. Frontend details (Phase 2 + 3)

### S.1 Files
```
src/hooks/        useQuiz, useAttempts, useGapReport, usePlan, useDashboard, useAsk, useClasses
src/pages/        QuizSetup, QuizRun, QuizResult, GapReport, Revise, Plan, Dashboard, Teacher
src/components/ui/ StatusBadge, ReadinessRing, Heatmap, AskBox, CitationBadge, OptionButton, ConfidenceToggle
```
Navigation (top bar for a logged-in student): Topic Map | Quiz | Gap Report | Plan | Dashboard. Teachers also see Teacher. The subject id lives in the URL (`/subjects/:id/...`).

### S.2 Quiz run behavior (`QuizRun`)
- Poll `GET /quizzes/{id}` every 2 s while `status = generating`; show the text "Creating questions from your notes..." with a skeleton.
- One question per screen; local state `{index, answers: Record<question_id, {selected_index, confident}>}` (kept in memory; if the page reloads the quiz can be resumed but answers restart).
- Buttons: Back, Next (disabled until an option is selected), Submit on the last question (confirm dialog if any question is unanswered; the API requires all answered, so unanswered ones must be answered first).
- `ConfidenceToggle`: label "I'm sure about this answer", default off.
- After submit, navigate to `/quiz/:id/result`.
- Show the topic badge (`Unit • Topic`) above each question. For `pulse` mode, hide the badge.
- Keyboard: keys 1-4 select options (optional).

### S.3 Result and report visuals
- Result header: overall score ring, "X of Y correct", per-topic chips with `StatusBadge`.
- Each question card: green border if correct, red if wrong; show the selected and correct option; explanation; the evidence quote in an indented block labeled "From your material"; `CitationBadge` (file, page, section) and a "Read exact note" link to `/topics/:id/revise`.
- Gap Report: top row of 4 count cards (click filters); "X / Y topics diagnosed" progress bar; sections in the order Weak, Medium, Strong, Not tested; inside a section sort by `exam_value` desc; `Revise` and `Re-test` buttons on every Weak/Medium card (Re-test starts a `retest` quiz with `topic_ids=[id]`). Topics without material show "No material found" and no buttons.
- Plan page: two number inputs (days 1-60, hours 0.5-12, step 0.5) with a "Update plan" button (calls PATCH then refetches); day tabs or stacked day cards; dropped and no-material sections; a toast "Plan updated" if the planned topic ids differ from the previous fetch.
- Dashboard: `ReadinessRing` (color: < 40 red, 40-69 amber, >= 70 green), counts, `recharts` `LineChart` of `overall_score x 100` per attempt (x = date), topic dropdown + small line chart of that topic's scores by `attempt_no`, a "Daily 5-minute pulse" button.
- Teacher page: class list with join code and copy button, create class form, heatmap grid (tile shows topic, "% weak" and "n tested"; click shows the unit), brief card.

### S.4 Messages
| Case | Text |
|---|---|
| Generating | "Creating questions from your notes..." |
| Quiz failed | "We couldn't create questions from your material. Please try again." |
| Partial warning | "Some topics were skipped because no question could be made: {topics}." |
| No topics | "None of the topics in this chapter have notes or textbook material yet." |
| Empty gap report | "Take a diagnostic quiz to see your weak and strong topics." |
| Empty plan | "You're on track. No weak or untested topics need revision." |
| Ask no result | "I couldn't find this in your uploaded material." |
| Join success | "You joined {class_name}." |

---

## Appendix T. Seed and demo script details

`scripts/seed_demo.py` (re-runnable; uses the Supabase Admin API for users, direct SQL for data):
1. Create or fetch users: student `demo@gapfinder.app`, teacher `teacher@gapfinder.app` (set `profiles.role = 'teacher'`), and 5 students `student1@gapfinder.app` ... `student5@gapfinder.app`, all with password `Demo@12345`, email confirmed.
2. For the demo student: create the subject "Operating Systems (Demo)", upload the sample PDFs to S3, run the Phase 1 pipeline (call the pipeline function directly), wait until `ready`.
3. Pre-run two attempts for the demo student **without calling the LLM** (insert synthetic `quiz_questions`, `quiz_attempts`, `quiz_answers`, `topic_scores` rows from a fixture file `scripts/demo_attempts.json`): attempt 1 mostly wrong on Unit 3 and Unit 4 topics (overall about 0.4), attempt 2 (a week later) improved (about 0.7). Update `syllabus_topics.status` and `mastery_score` from attempt 2.
4. Create the teacher's class "OS Section A" with join code `DEMO01`; link the demo student's subject and the 5 fake students' subjects (copy the demo subject's `syllabus_topics` rows with new ids; give each fake student random statuses with a fixed random seed `42`, weighting Unit 3 topics toward WEAK so the heatmap has a clear red area).
5. Print a summary: credentials, class code, topic count.
The script must be safe to run twice (delete and recreate the seeded subjects by name).

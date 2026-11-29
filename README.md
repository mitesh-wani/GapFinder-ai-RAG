# GapFinder AI

> A "doctor for studying" — upload your syllabus, notes, textbooks, and past papers. GapFinder finds what you don't know, provides verifiable diagnostic quizzes with citations, and prescribes a time-constrained revision plan.

---

## Architecture: The RAG Separation Principle

To guarantee accuracy and eliminate hallucination, GapFinder AI maintains a strict separation between retrieval, deterministic business logic, and LLM generation:

| Step | Type | Implementation & Guardrails |
|---|---|---|
| **Extract syllabus topics** | Generation (LLM) | Gemini reads syllabus text only; Gate A validates unit coverage, de-duplication, and minimum topic counts. |
| **Topic alias keywords** | Generation (LLM) | Gemini generates 5–8 retrieval synonyms per topic. |
| **Content chunking** | Rule-based (Deterministic) | Headings & paragraph boundaries for notes; question boundaries for PYQs. |
| **Chunk retrieval & ranking** | Deterministic SQL | PostgreSQL FTS (`ts_rank_cd`). Zero LLM involvement. |
| **Diagnostic quiz questions** | Generation + Grounding check | Gemini writes MCQs from retrieved chunks only. Python validates that the `evidence_quote` is a direct substring of the chunk. |
| **Quiz grading & mastery status** | Pure Code | Confident + correct = 1.0, unsure + correct = 0.5, wrong = 0. Status: `<0.5 WEAK`, `0.5–0.8 SHAKY`, `≥0.8 MASTERED`. |
| **Revision plan calculation** | Pure Code | Computed on every request: `priority = gap * (0.3 + 0.7 * exam_value)`. First-fit day bin packing. |
| **Revision notes view** | Retrieval only | Direct database query displaying exact stored OCR text with provenance badges. No LLM. |
| **Explain assistant** | Stateless RAG | FTS retrieval top 5 chunks; Gemini answers strictly from retrieved passages with citations. |

---

## Phases Built

1. **Phase 1: Ingestion & Topic Map**
   - Direct-to-S3 presigned upload
   - Sarvam OCR with PDF text fallback
   - Master checklist extraction with Gate A validation
   - Ordered document chunking & PostgreSQL FTS index
   - PYQ question & marks parsing + Exam Value scoring
   - Topic Map UI with source provenance viewer

2. **Phase 2: Diagnosis**
   - Grounded MCQ diagnostic quiz generation (Gate B)
   - One-question-at-a-time test taker with "I'm sure" confidence toggle
   - Confidence-weighted grading & mastery state machine
   - Knowledge Gap Report (Weak / Medium / Strong / Not tested) with template reasons
   - Source-only revision cards with "I've revised, test me" re-test loop

3. **Phase 3: Plan + Experience**
   - Time-constrained revision planner (auto-updates upon re-testing)
   - Stateless "Explain this topic" assistant with citations
   - Student dashboard with circular Exam Readiness score and attempt history charts
   - Daily 5-minute pulse quiz
   - Teacher class management, topic weakness heatmap matrix, and pre-lecture brief

---

## Quick Start Setup

### Prerequisites
- Python 3.11+
- Node.js 18+
- Supabase account with PostgreSQL
- Google Gemini API key

### 1. Configure Environment Variables
Copy `.env.example` to `.env` in the project root:
```ini
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_ANON_KEY=your-anon-key
SUPABASE_SERVICE_ROLE_KEY=your-service-role-key
DATABASE_URL=postgresql://postgres.xxx:password@aws-0-xx.pooler.supabase.com:6543/postgres

LLM_PROVIDER=gemini
LLM_API_KEY=your-gemini-key
LLM_MODEL=gemini-2.0-flash

# Optional: AWS S3 and Sarvam OCR (fallbacks are automatic if omitted)
SARVAM_API_KEY=
```

### 2. Database Migrations
Run these SQL scripts in order in your **Supabase SQL Editor**:
1. `backend/sql/001_schema.sql` (Tables: subjects, source_files, syllabus_topics, document_chunks, etc.)
2. `backend/sql/002_rls.sql` (Row Level Security policies)
3. `backend/sql/003_functions.sql` (FTS ranking and tsquery builder functions)
4. `backend/sql/004_phase2_3.sql` (Phase 2 & 3 tables: profiles, quiz_questions, quiz_attempts, quiz_answers, topic_scores, classes)
5. `backend/sql/005_rls_phase2_3.sql` (Phase 2 & 3 RLS policies)

### 3. Run Backend
```bash
cd backend
python -m venv venv
venv\Scripts\activate          # Windows PowerShell: .\venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 4. Run Frontend
```bash
cd frontend
npm install
npm run dev
```
Open **http://localhost:5173** in your browser.

---

## Seed Demo Data

To seed the demo accounts and pre-populate diagnostic quiz attempts, scores, and class heatmaps without consuming LLM quota:
```bash
cd backend
python scripts/seed_demo.py
```
- **Demo Student:** `demo@gapfinder.app` / `Demo@12345`
- **Demo Teacher:** `teacher@gapfinder.app` / `Demo@12345`
- **Class Join Code:** `DEMO01`

---

## Running Automated Tests

Run the full test suite (72 unit tests covering Phase 1, Phase 2, and Phase 3):
```bash
cd backend
pytest -v
```
All tests run with zero network dependencies.

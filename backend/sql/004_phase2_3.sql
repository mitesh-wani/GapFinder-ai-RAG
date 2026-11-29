-- 004_phase2_3.sql: Phase 2 + 3 tables
-- Run AFTER 001_schema.sql, 002_rls.sql, 003_functions.sql

-- 1. User profiles with role (student by default)
CREATE TABLE IF NOT EXISTS profiles (
  id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
  display_name text,
  role text NOT NULL DEFAULT 'student'
    CHECK (role IN ('student', 'teacher'))
);

-- Auto-create a profile row when a new user signs up
CREATE OR REPLACE FUNCTION handle_new_user()
RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER AS $$
BEGIN
  INSERT INTO profiles(id, display_name)
  VALUES (new.id, split_part(new.email, '@', 1));
  RETURN new;
END $$;

-- Drop trigger if exists, then create
DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
  AFTER INSERT ON auth.users
  FOR EACH ROW EXECUTE FUNCTION handle_new_user();


-- 2. Add study-plan columns and class link to subjects
DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM information_schema.columns
    WHERE table_name = 'subjects' AND column_name = 'plan_days'
  ) THEN
    ALTER TABLE subjects ADD COLUMN plan_days int DEFAULT 5;
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM information_schema.columns
    WHERE table_name = 'subjects' AND column_name = 'plan_hours_per_day'
  ) THEN
    ALTER TABLE subjects ADD COLUMN plan_hours_per_day numeric DEFAULT 2;
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM information_schema.columns
    WHERE table_name = 'subjects' AND column_name = 'class_id'
  ) THEN
    ALTER TABLE subjects ADD COLUMN class_id uuid;
  END IF;
END $$;


-- 3. Quiz questions (each row carries its own provenance)
CREATE TABLE IF NOT EXISTS quiz_questions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  subject_id uuid NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
  topic_id uuid NOT NULL REFERENCES syllabus_topics(id) ON DELETE CASCADE,
  source_chunk_id uuid NOT NULL REFERENCES document_chunks(id) ON DELETE CASCADE,
  chapter_name text NOT NULL,
  topic_name text NOT NULL,
  source_file_name text NOT NULL,
  page_number int NOT NULL,
  section_title text,
  question_text text NOT NULL,
  options jsonb NOT NULL,              -- ["A text","B text","C text","D text"]
  correct_index int NOT NULL CHECK (correct_index BETWEEN 0 AND 3),
  explanation text NOT NULL,
  evidence_quote text NOT NULL,        -- exact sentence from the chunk
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS quiz_questions_topic_idx
  ON quiz_questions (topic_id);


-- 4. Quiz attempts
CREATE TABLE IF NOT EXISTS quiz_attempts (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  subject_id uuid NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
  mode text NOT NULL CHECK (mode IN ('diagnostic', 'retest', 'pulse')),
  unit_name text,                       -- chapter name (diagnostic mode)
  status text NOT NULL DEFAULT 'generating'
    CHECK (status IN ('generating', 'ready', 'submitted', 'failed')),
  error text,
  created_at timestamptz NOT NULL DEFAULT now(),
  submitted_at timestamptz
);


-- 5. Quiz answers (created when attempt becomes ready, selected_index null)
CREATE TABLE IF NOT EXISTS quiz_answers (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  attempt_id uuid NOT NULL REFERENCES quiz_attempts(id) ON DELETE CASCADE,
  question_id uuid NOT NULL REFERENCES quiz_questions(id) ON DELETE CASCADE,
  position int NOT NULL,
  selected_index int,
  confident boolean NOT NULL DEFAULT false,
  is_correct boolean,
  UNIQUE (attempt_id, question_id)
);


-- 6. Per-topic score per attempt (powers progress chart + gap report)
CREATE TABLE IF NOT EXISTS topic_scores (
  attempt_id uuid NOT NULL REFERENCES quiz_attempts(id) ON DELETE CASCADE,
  topic_id uuid NOT NULL REFERENCES syllabus_topics(id) ON DELETE CASCADE,
  user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  num_questions int NOT NULL,
  num_correct int NOT NULL,
  score numeric NOT NULL,              -- 0..1 (confidence-weighted)
  status text NOT NULL,                -- WEAK | SHAKY | MASTERED
  reason text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (attempt_id, topic_id)
);


-- 7. Classes (teacher feature)
CREATE TABLE IF NOT EXISTS classes (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  teacher_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  name text NOT NULL,
  join_code text NOT NULL UNIQUE,
  created_at timestamptz NOT NULL DEFAULT now()
);

-- Add FK from subjects.class_id -> classes.id (only if not already there)
DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM information_schema.table_constraints
    WHERE constraint_name = 'subjects_class_fk' AND table_name = 'subjects'
  ) THEN
    ALTER TABLE subjects
      ADD CONSTRAINT subjects_class_fk
      FOREIGN KEY (class_id) REFERENCES classes(id) ON DELETE SET NULL;
  END IF;
END $$;

-- 005_rls_phase2_3.sql: Row Level Security for Phase 2 + 3 tables

-- profiles: users can only read/update their own profile
ALTER TABLE profiles ENABLE ROW LEVEL SECURITY;

CREATE POLICY profiles_select ON profiles
  FOR SELECT USING (id = auth.uid());

CREATE POLICY profiles_update ON profiles
  FOR UPDATE USING (id = auth.uid());


-- quiz_questions: user owns their questions
ALTER TABLE quiz_questions ENABLE ROW LEVEL SECURITY;

CREATE POLICY quiz_questions_select ON quiz_questions
  FOR SELECT USING (user_id = auth.uid());

CREATE POLICY quiz_questions_insert ON quiz_questions
  FOR INSERT WITH CHECK (user_id = auth.uid());

CREATE POLICY quiz_questions_delete ON quiz_questions
  FOR DELETE USING (user_id = auth.uid());


-- quiz_attempts: user owns their attempts
ALTER TABLE quiz_attempts ENABLE ROW LEVEL SECURITY;

CREATE POLICY quiz_attempts_select ON quiz_attempts
  FOR SELECT USING (user_id = auth.uid());

CREATE POLICY quiz_attempts_insert ON quiz_attempts
  FOR INSERT WITH CHECK (user_id = auth.uid());

CREATE POLICY quiz_attempts_update ON quiz_attempts
  FOR UPDATE USING (user_id = auth.uid());

CREATE POLICY quiz_attempts_delete ON quiz_attempts
  FOR DELETE USING (user_id = auth.uid());


-- quiz_answers: access through attempt ownership
ALTER TABLE quiz_answers ENABLE ROW LEVEL SECURITY;

CREATE POLICY quiz_answers_select ON quiz_answers
  FOR SELECT USING (
    attempt_id IN (SELECT id FROM quiz_attempts WHERE user_id = auth.uid())
  );

CREATE POLICY quiz_answers_insert ON quiz_answers
  FOR INSERT WITH CHECK (
    attempt_id IN (SELECT id FROM quiz_attempts WHERE user_id = auth.uid())
  );

CREATE POLICY quiz_answers_update ON quiz_answers
  FOR UPDATE USING (
    attempt_id IN (SELECT id FROM quiz_attempts WHERE user_id = auth.uid())
  );

CREATE POLICY quiz_answers_delete ON quiz_answers
  FOR DELETE USING (
    attempt_id IN (SELECT id FROM quiz_attempts WHERE user_id = auth.uid())
  );


-- topic_scores: user owns their scores
ALTER TABLE topic_scores ENABLE ROW LEVEL SECURITY;

CREATE POLICY topic_scores_select ON topic_scores
  FOR SELECT USING (user_id = auth.uid());

CREATE POLICY topic_scores_insert ON topic_scores
  FOR INSERT WITH CHECK (user_id = auth.uid());

CREATE POLICY topic_scores_delete ON topic_scores
  FOR DELETE USING (user_id = auth.uid());


-- classes: teacher owns classes, students can read (for joining)
ALTER TABLE classes ENABLE ROW LEVEL SECURITY;

CREATE POLICY classes_select ON classes
  FOR SELECT USING (true);  -- anyone can read (needed for join by code)

CREATE POLICY classes_insert ON classes
  FOR INSERT WITH CHECK (teacher_id = auth.uid());

CREATE POLICY classes_update ON classes
  FOR UPDATE USING (teacher_id = auth.uid());

CREATE POLICY classes_delete ON classes
  FOR DELETE USING (teacher_id = auth.uid());

-- 006: Quiz topic cache table
-- Caches generated quiz questions per topic to avoid repeat LLM calls.

CREATE TABLE IF NOT EXISTS quiz_topic_cache (
    topic_id   UUID PRIMARY KEY REFERENCES syllabus_topics(id) ON DELETE CASCADE,
    generated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    questions  JSONB NOT NULL
);

COMMENT ON TABLE quiz_topic_cache IS 'Per-topic cache of LLM-generated quiz questions to reduce API calls';

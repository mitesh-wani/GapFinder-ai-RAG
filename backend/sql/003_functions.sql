-- GapFinder AI — SQL Functions
-- Run this AFTER 001_schema.sql in Supabase SQL Editor

-- Build an OR-style tsquery from a topic name + its keyword aliases.
-- Multi-word phrases use phrase matching; single words are OR-ed.
create or replace function build_topic_tsquery(p_name text, p_keywords text[])
returns tsquery language plpgsql immutable as $$
declare
  q tsquery;
  k text;
begin
  q := phraseto_tsquery('english', p_name);
  foreach k in array coalesce(p_keywords, '{}') loop
    if length(trim(k)) > 1 then
      q := q || phraseto_tsquery('english', k);  -- || is OR for tsquery
    end if;
  end loop;
  return q;
end $$;


-- Rank all chunks of a subject against one topic.
-- Returns chunk_id and rank, filtered by minimum rank threshold.
create or replace function match_topic_chunks(
  p_subject uuid,
  p_topic uuid,
  p_min_rank real default 0.01
)
returns table(chunk_id uuid, rank real)
language sql stable as $$
  select
    c.id as chunk_id,
    ts_rank_cd(c.tsv, build_topic_tsquery(t.topic_name, t.search_keywords)) as rank
  from syllabus_topics t
  join document_chunks c on c.subject_id = t.subject_id
  where t.id = p_topic
    and t.subject_id = p_subject
    and c.tsv @@ build_topic_tsquery(t.topic_name, t.search_keywords)
    and ts_rank_cd(c.tsv, build_topic_tsquery(t.topic_name, t.search_keywords)) >= p_min_rank
  order by rank desc;
$$;

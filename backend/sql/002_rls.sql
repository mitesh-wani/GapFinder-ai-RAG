-- GapFinder AI — Row Level Security
-- Run this AFTER 001_schema.sql in Supabase SQL Editor

-- Enable RLS on all user tables
alter table subjects enable row level security;
alter table source_files enable row level security;
alter table ocr_pages enable row level security;
alter table syllabus_topics enable row level security;
alter table document_chunks enable row level security;
alter table chunk_topic_map enable row level security;
alter table pyq_questions enable row level security;

-- subjects: users see only their own
create policy "Users see own subjects"
  on subjects for all
  using (user_id = auth.uid());

-- source_files: users see only their own
create policy "Users see own files"
  on source_files for all
  using (user_id = auth.uid());

-- ocr_pages: access through parent source_file
create policy "Users see own ocr pages"
  on ocr_pages for all
  using (
    source_file_id in (
      select id from source_files where user_id = auth.uid()
    )
  );

-- syllabus_topics: users see only their own
create policy "Users see own topics"
  on syllabus_topics for all
  using (user_id = auth.uid());

-- document_chunks: users see only their own
create policy "Users see own chunks"
  on document_chunks for all
  using (user_id = auth.uid());

-- chunk_topic_map: access through parent chunk
create policy "Users see own chunk mappings"
  on chunk_topic_map for all
  using (
    chunk_id in (
      select id from document_chunks where user_id = auth.uid()
    )
  );

-- pyq_questions: users see only their own
create policy "Users see own pyq questions"
  on pyq_questions for all
  using (user_id = auth.uid());

-- GapFinder AI — Database Schema (Phase 1)
-- Run this in your Supabase SQL Editor

create extension if not exists pgcrypto;

-- 1. Subjects
create table if not exists subjects (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  name text not null,
  pipeline_status text not null default 'empty'
    check (pipeline_status in ('empty','processing','ready','failed')),
  pipeline_error text,
  created_at timestamptz not null default now()
);

-- 2. Uploaded files
create table if not exists source_files (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  subject_id uuid not null references subjects(id) on delete cascade,
  source_type text not null check (source_type in ('syllabus','textbook','notes','pyq')),
  file_name text not null,
  s3_key text not null,
  mime_type text not null,
  size_bytes bigint,
  content_hash text,                          -- SHA-256 for duplicate detection
  paper_year int,                             -- PYQ only, nullable
  status text not null default 'uploaded'
    check (status in ('uploaded','ocr_running','ocr_done','chunked','failed')),
  error text,
  page_count int,
  created_at timestamptz not null default now()
);

-- 3. Raw OCR output per page (cached so we can re-chunk without re-OCR)
create table if not exists ocr_pages (
  id uuid primary key default gen_random_uuid(),
  source_file_id uuid not null references source_files(id) on delete cascade,
  page_number int not null,
  text text not null,
  unique (source_file_id, page_number)
);

-- 4. Master Checklist (syllabus topics)
create table if not exists syllabus_topics (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  subject_id uuid not null references subjects(id) on delete cascade,
  unit_order int not null,
  unit_name text not null,
  topic_order int not null,
  topic_name text not null,
  search_keywords text[] not null default '{}',
  pyq_total_marks numeric not null default 0,
  pyq_frequency int not null default 0,
  exam_value numeric not null default 0,
  chunk_count int not null default 0,
  mastery_score numeric,                      -- PHASE 2
  status text not null default 'UNTESTED'
    check (status in ('UNTESTED','WEAK','SHAKY','MASTERED')),
  created_at timestamptz not null default now(),
  unique (subject_id, unit_order, topic_order)
);

-- 5. Document chunks (ordered, FTS-indexed)
create table if not exists document_chunks (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  subject_id uuid not null references subjects(id) on delete cascade,
  source_file_id uuid not null references source_files(id) on delete cascade,
  source_type text not null check (source_type in ('textbook','notes','pyq')),
  chunk_index int not null,
  section_title text,
  page_number int not null,
  content text not null,
  tsv tsvector generated always as (
    to_tsvector('english', coalesce(section_title,'') || ' ' || content)
  ) stored,
  unique (source_file_id, chunk_index)
);

create index if not exists document_chunks_tsv_gin
  on document_chunks using gin (tsv);

create index if not exists document_chunks_subject_idx
  on document_chunks (subject_id, source_type);

-- 6. Chunk <-> Topic mapping (many-to-many, ranked)
create table if not exists chunk_topic_map (
  chunk_id uuid not null references document_chunks(id) on delete cascade,
  topic_id uuid not null references syllabus_topics(id) on delete cascade,
  rank real not null,
  primary key (chunk_id, topic_id)
);

create index if not exists chunk_topic_map_topic_idx
  on chunk_topic_map (topic_id, rank desc);

-- 7. PYQ questions (parsed individually)
create table if not exists pyq_questions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  subject_id uuid not null references subjects(id) on delete cascade,
  source_file_id uuid not null references source_files(id) on delete cascade,
  chunk_id uuid references document_chunks(id) on delete set null,
  question_no text,
  question_text text not null,
  marks numeric,
  paper_year int,
  page_number int,
  topic_id uuid references syllabus_topics(id) on delete set null
);

-- GapFinder AI — Seed Demo Subject
-- Seeds an initial demo subject with mock topics for quick manual testing

-- Note: user_id is dynamically inserted or replaced with auth.uid() or demo user
insert into subjects (id, user_id, name, pipeline_status)
values
  ('a0000000-0000-0000-0000-000000000001', '00000000-0000-0000-0000-000000000001', 'Operating Systems (Demo)', 'ready')
on conflict (id) do nothing;

insert into syllabus_topics (id, user_id, subject_id, unit_order, unit_name, topic_order, topic_name, search_keywords, pyq_total_marks, pyq_frequency, exam_value, chunk_count)
values
  ('b0000000-0000-0000-0000-000000000001', '00000000-0000-0000-0000-000000000001', 'a0000000-0000-0000-0000-000000000001', 1, 'Unit 1: Process Management', 1, 'CPU Scheduling Algorithms', array['FCFS', 'SJF', 'Round Robin', 'Priority Scheduling', 'Preemptive'], 15, 2, 0.85, 4),
  ('b0000000-0000-0000-0000-000000000002', '00000000-0000-0000-0000-000000000001', 'a0000000-0000-0000-0000-000000000001', 1, 'Unit 1: Process Management', 2, 'Process Synchronization and Deadlocks', array['Semaphores', 'Mutex', 'Banker Algorithm', 'Critical Section', 'Resource Allocation Graph'], 20, 2, 1.0, 5),
  ('b0000000-0000-0000-0000-000000000003', '00000000-0000-0000-0000-000000000001', 'a0000000-0000-0000-0000-000000000001', 2, 'Unit 2: Memory Management', 1, 'Paging and Segmentation', array['Page Table', 'TLB', 'Logical Address', 'Translation', 'Segment Table'], 10, 1, 0.5, 3),
  ('b0000000-0000-0000-0000-000000000004', '00000000-0000-0000-0000-000000000001', 'a0000000-0000-0000-0000-000000000001', 2, 'Unit 2: Memory Management', 2, 'Page Replacement Algorithms', array['LRU', 'FIFO', 'Belady Anomaly', 'Optimal Page Replacement'], 14, 2, 0.82, 4)
on conflict do nothing;

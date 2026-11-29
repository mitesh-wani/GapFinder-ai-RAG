import React, { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { apiFetch } from '../lib/api'
import { CitationBadge } from '../components/ui/CitationBadge'
import { AskBox } from '../components/ui/AskBox'

interface ChunkItem {
  chunk_id: string
  source_type: string
  chunk_index: number
  section_title: string | null
  page_number: number
  file_id: string
  file_name: string
  content: string
}

interface TopicData {
  id: string
  topic_name: string
  unit_name: string
}

export default function Revise() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const [topic, setTopic] = useState<TopicData | null>(null)
  const [chunks, setChunks] = useState<ChunkItem[]>([])
  const [loading, setLoading] = useState(true)
  const [retesting, setRetesting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    async function loadChunks() {
      try {
        const data = await apiFetch<any>(`/topics/${id}/chunks`)
        setTopic(data.topic)
        setChunks(data.chunks || [])
      } catch (err: any) {
        setError(err.message || 'Failed to load revision notes')
      } finally {
        setLoading(false)
      }
    }
    loadChunks()
  }, [id])

  const handleRetest = async () => {
    setRetesting(true)
    try {
      // Find subject_id from first chunk or pass topic_id
      const res = await apiFetch<{ attempt_id: string }>(`/subjects/dummy/quizzes`, {
        method: 'POST',
        body: JSON.stringify({ mode: 'retest', topic_ids: [id] }),
      }).catch(async () => {
        // Fallback: list subjects to find subject_id
        const subjects = await apiFetch<any[]>('/subjects')
        if (subjects[0]) {
          return await apiFetch<{ attempt_id: string }>(`/subjects/${subjects[0].id}/quizzes`, {
            method: 'POST',
            body: JSON.stringify({ mode: 'retest', topic_ids: [id] }),
          })
        }
        throw new Error('No subject found')
      })
      navigate(`/quiz/${res.attempt_id}`)
    } catch (err: any) {
      alert(err.message || 'Failed to start re-test')
      setRetesting(false)
    }
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center p-4">
        <div className="w-8 h-8 border-4 border-indigo-200 border-t-indigo-600 rounded-full animate-spin" />
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-slate-50 py-8 px-4">
      <div className="max-w-4xl mx-auto space-y-6">
        {/* Header */}
        <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <div className="text-xs font-semibold text-indigo-600 uppercase tracking-wider">
              {topic?.unit_name}
            </div>
            <h1 className="text-2xl font-bold text-slate-900 mt-1">{topic?.topic_name}</h1>
            <p className="text-xs text-slate-500 mt-1">
              Exact source material retrieved from your uploaded notes and textbooks.
            </p>
          </div>
          <button
            onClick={handleRetest}
            disabled={retesting}
            className="px-5 py-2.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg text-sm font-semibold transition-colors shadow-sm shrink-0"
          >
            {retesting ? 'Starting...' : "I've revised, test me"}
          </button>
        </div>

        {error && <p className="text-xs text-red-600">{error}</p>}

        {/* Chunks List */}
        <div className="space-y-4">
          {chunks.length === 0 ? (
            <div className="bg-white rounded-xl border border-slate-200 p-8 text-center text-sm text-slate-500">
              No material found for this topic. Upload notes or a textbook that covers it.
            </div>
          ) : (
            chunks.map((c) => (
              <div key={c.chunk_id} className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
                <div className="flex items-center justify-between flex-wrap gap-2">
                  <CitationBadge
                    fileName={c.file_name}
                    pageNumber={c.page_number}
                    sectionTitle={c.section_title}
                  />
                  <span className="text-[11px] font-medium text-slate-400 capitalize">
                    {c.source_type}
                  </span>
                </div>
                <div className="text-sm text-slate-800 leading-relaxed whitespace-pre-wrap font-sans">
                  {c.content}
                </div>
              </div>
            ))
          )}
        </div>

        {/* Explain Assistant Box */}
        {chunks.length > 0 && (
          <div className="pt-4">
            <AskBox subjectId="" topicId={id} />
          </div>
        )}
      </div>
    </div>
  )
}

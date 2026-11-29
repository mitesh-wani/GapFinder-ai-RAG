import React, { useState } from 'react'
import { apiFetch } from '../../lib/api'
import { CitationBadge } from './CitationBadge'

interface Props {
  subjectId: string
  topicId?: string
}

interface AskCitation {
  chunk_id: string
  file_name: string
  page_number: number
  section_title: string | null
}

interface AskResponse {
  answer: string
  citations: AskCitation[]
}

export function AskBox({ subjectId, topicId }: Props) {
  const [question, setQuestion] = useState('')
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<AskResponse | null>(null)
  const [error, setError] = useState<string | null>(null)

  const handleAsk = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!question.trim()) return

    setLoading(true)
    setError(null)
    setResult(null)

    try {
      const data = await apiFetch<AskResponse>(`/subjects/${subjectId}/ask`, {
        method: 'POST',
        body: JSON.stringify({ question: question.trim(), topic_id: topicId || null }),
      })
      setResult(data)
    } catch (err: any) {
      setError(err.message || 'Failed to get answer')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
      <div className="flex items-center gap-2 mb-3">
        <div className="w-8 h-8 rounded-lg bg-indigo-50 text-indigo-600 flex items-center justify-center font-bold text-sm">
          AI
        </div>
        <div>
          <h3 className="font-semibold text-slate-900 text-sm">Explain this topic (Stateless Assistant)</h3>
          <p className="text-xs text-slate-500">Answers strictly from your uploaded notes & textbooks</p>
        </div>
      </div>

      <form onSubmit={handleAsk} className="flex gap-2">
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask a question about this subject..."
          className="flex-1 px-3.5 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
          maxLength={500}
        />
        <button
          type="submit"
          disabled={loading || !question.trim()}
          className="px-4 py-2 bg-indigo-600 text-white rounded-lg text-sm font-medium hover:bg-indigo-700 disabled:opacity-50 transition-colors"
        >
          {loading ? 'Thinking...' : 'Ask'}
        </button>
      </form>

      {error && <p className="mt-3 text-xs text-red-600">{error}</p>}

      {result && (
        <div className="mt-4 pt-4 border-t border-slate-100">
          <p className="text-sm text-slate-800 leading-relaxed whitespace-pre-wrap">{result.answer}</p>
          {result.citations && result.citations.length > 0 && (
            <div className="mt-3">
              <span className="text-xs font-semibold text-slate-500 block mb-1.5">Sources:</span>
              <div className="flex flex-wrap gap-2">
                {result.citations.map((c, i) => (
                  <CitationBadge
                    key={i}
                    fileName={c.file_name}
                    pageNumber={c.page_number}
                    sectionTitle={c.section_title}
                    chunkId={c.chunk_id}
                  />
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

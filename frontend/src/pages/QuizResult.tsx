import React, { useState, useEffect } from 'react'
import { useParams, Link } from 'react-router-dom'
import { apiFetch } from '../lib/api'
import { StatusBadge } from '../components/ui/StatusBadge'
import { CitationBadge } from '../components/ui/CitationBadge'

interface QuizResultData {
  attempt_id: string
  overall_score: number
  correct: number
  total: number
  topics: Array<{
    topic_id: string
    topic_name: string
    score: number
    status: string
    reason: string
  }>
  questions: Array<{
    question_id: string
    question_text: string
    options: string[]
    selected_index: number
    correct_index: number
    is_correct: boolean
    confident: boolean
    explanation: string
    evidence_quote: string
    citation: {
      file_id: string | null
      file_name: string
      page_number: number
      section_title: string | null
      chunk_id: string
    }
  }>
}

export default function QuizResult() {
  const { attemptId } = useParams<{ attemptId: string }>()
  const [result, setResult] = useState<QuizResultData | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    async function loadResult() {
      try {
        const data = await apiFetch<QuizResultData>(`/quizzes/${attemptId}/result`)
        setResult(data)
      } catch (err: any) {
        setError(err.message || 'Failed to load quiz results')
      } finally {
        setLoading(false)
      }
    }
    loadResult()
  }, [attemptId])

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center p-4">
        <div className="text-center">
          <div className="w-10 h-10 border-4 border-indigo-200 border-t-indigo-600 rounded-full animate-spin mx-auto mb-3" />
          <p className="text-sm text-slate-600">Grading your diagnostic...</p>
        </div>
      </div>
    )
  }

  if (error || !result) {
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center p-4">
        <div className="bg-white p-6 rounded-xl border border-red-200 max-w-md text-center">
          <p className="text-sm text-red-600">{error || 'Result not found'}</p>
          <Link to="/" className="mt-4 inline-block px-4 py-2 bg-indigo-600 text-white rounded-lg text-xs font-semibold">
            Return Home
          </Link>
        </div>
      </div>
    )
  }

  const pct = Math.round(result.overall_score * 100)

  return (
    <div className="min-h-screen bg-slate-50 py-8 px-4">
      <div className="max-w-3xl mx-auto space-y-6">
        {/* Header Result Card */}
        <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm flex flex-col sm:flex-row items-center justify-between gap-6">
          <div className="text-center sm:text-left">
            <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Diagnostic Result</span>
            <h1 className="text-2xl font-extrabold text-slate-900 mt-0.5">
              {result.correct} of {result.total} Questions Correct
            </h1>
            <p className="text-xs text-slate-500 mt-1">
              Confidence-weighted score: {pct}%
            </p>
          </div>
          <div className="flex items-center gap-3">
            <div className="w-20 h-20 rounded-full flex items-center justify-center border-4 border-indigo-600 font-extrabold text-xl text-indigo-700 bg-indigo-50/50">
              {pct}%
            </div>
          </div>
        </div>

        {/* Topic Mastery Summary */}
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h2 className="text-sm font-bold text-slate-900 uppercase tracking-wider mb-3">Topic Diagnoses</h2>
          <div className="space-y-3">
            {result.topics.map((t) => (
              <div key={t.topic_id} className="p-3.5 rounded-lg border border-slate-100 bg-slate-50/50 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-sm text-slate-900">{t.topic_name}</span>
                    <StatusBadge status={t.status} />
                  </div>
                  <p className="text-xs text-slate-600">{t.reason}</p>
                </div>
                <Link
                  to={`/topics/${t.topic_id}/revise`}
                  className="px-3 py-1.5 bg-white border border-slate-300 hover:bg-slate-100 rounded-md text-xs font-semibold text-slate-700 shrink-0 text-center transition-colors"
                >
                  Revise Notes
                </Link>
              </div>
            ))}
          </div>
        </div>

        {/* Question Review with Grounding & Provenance */}
        <div className="space-y-4">
          <h2 className="text-sm font-bold text-slate-900 uppercase tracking-wider">Detailed Question Breakdown</h2>
          {result.questions.map((q, idx) => {
            const isCorrect = q.is_correct
            return (
              <div
                key={q.question_id}
                className={`bg-white rounded-xl border p-5 shadow-sm transition-all ${
                  isCorrect ? 'border-green-200' : 'border-red-200'
                }`}
              >
                <div className="flex items-center justify-between gap-2 mb-2">
                  <span className="text-xs font-bold text-slate-500">Question {idx + 1}</span>
                  <span
                    className={`px-2 py-0.5 rounded text-xs font-semibold ${
                      isCorrect ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'
                    }`}
                  >
                    {isCorrect ? 'Correct ✓' : 'Incorrect ✗'} {q.confident ? '(Confident)' : '(Unsure)'}
                  </span>
                </div>

                <p className="font-semibold text-slate-900 text-sm mb-3">{q.question_text}</p>

                {/* Options List */}
                <div className="space-y-2 mb-4">
                  {q.options.map((opt, optIdx) => {
                    const isSelected = q.selected_index === optIdx
                    const isRight = q.correct_index === optIdx
                    let bg = 'bg-slate-50 text-slate-700 border-slate-200'
                    if (isRight) bg = 'bg-green-50 text-green-900 border-green-300 font-medium'
                    else if (isSelected && !isRight) bg = 'bg-red-50 text-red-900 border-red-300'

                    return (
                      <div
                        key={optIdx}
                        className={`p-2.5 rounded-lg border text-xs flex items-center justify-between ${bg}`}
                      >
                        <span>{opt}</span>
                        {isRight && <span className="font-bold text-green-700">Correct Answer</span>}
                        {isSelected && !isRight && <span className="font-bold text-red-700">Your Answer</span>}
                      </div>
                    )
                  })}
                </div>

                {/* Explanation */}
                <div className="bg-slate-50 rounded-lg p-3 text-xs text-slate-700 space-y-2 border border-slate-100">
                  <p><span className="font-bold">Explanation: </span>{q.explanation}</p>
                  <blockquote className="border-l-2 border-indigo-400 pl-2.5 py-0.5 italic text-slate-600 bg-white/70 rounded-r">
                    <span className="font-semibold not-italic text-indigo-700">From your material: </span>
                    "{q.evidence_quote}"
                  </blockquote>
                </div>

                {/* Citation */}
                <div className="mt-3 flex items-center justify-between pt-2 border-t border-slate-100">
                  <CitationBadge
                    fileName={q.citation.file_name}
                    pageNumber={q.citation.page_number}
                    sectionTitle={q.citation.section_title}
                  />
                </div>
              </div>
            )
          })}
        </div>

        {/* Back Link */}
        <div className="pt-4 text-center">
          <Link
            to="/"
            className="px-5 py-2.5 bg-indigo-600 text-white rounded-lg text-sm font-semibold hover:bg-indigo-700 transition-colors shadow-sm inline-block"
          >
            Back to Dashboard
          </Link>
        </div>
      </div>
    </div>
  )
}

import React, { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { apiFetch } from '../lib/api'

interface QuizQuestion {
  question_id: string
  position: number
  topic_id: string
  topic_name: string
  chapter_name: string
  question_text: string
  options: string[]
}

interface AttemptData {
  attempt_id: string
  status: 'generating' | 'ready' | 'submitted' | 'failed'
  mode: string
  unit_name?: string
  warning?: string
  error?: string
  questions?: QuizQuestion[]
}

export default function QuizRun() {
  const { attemptId } = useParams<{ attemptId: string }>()
  const navigate = useNavigate()
  const [attempt, setAttempt] = useState<AttemptData | null>(null)
  const [currentIndex, setCurrentIndex] = useState(0)
  const [answers, setAnswers] = useState<Record<string, { selected_index: number; confident: boolean }>>({})
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  // Poll while generating
  useEffect(() => {
    let timer: any
    async function checkStatus() {
      try {
        const data = await apiFetch<AttemptData>(`/quizzes/${attemptId}`)
        setAttempt(data)
        if (data.status === 'generating') {
          timer = setTimeout(checkStatus, 2000)
        } else if (data.status === 'submitted') {
          navigate(`/quiz/${attemptId}/result`)
        }
      } catch (err: any) {
        setError(err.message || 'Failed to fetch quiz status')
      }
    }
    checkStatus()
    return () => clearTimeout(timer)
  }, [attemptId, navigate])

  if (!attempt || attempt.status === 'generating') {
    return (
      <div className="min-h-screen bg-slate-50 flex flex-col items-center justify-center p-4">
        <div className="w-12 h-12 border-4 border-indigo-200 border-t-indigo-600 rounded-full animate-spin mb-4" />
        <h2 className="text-lg font-bold text-slate-800">Creating questions from your notes...</h2>
        <p className="text-xs text-slate-500 mt-1 max-w-sm text-center">
          Retrieving top-ranked chunks via SQL FTS and generating grounded MCQs with citations.
        </p>
      </div>
    )
  }

  if (attempt.status === 'failed') {
    return (
      <div className="min-h-screen bg-slate-50 flex flex-col items-center justify-center p-4">
        <div className="max-w-md bg-white p-6 rounded-xl border border-red-200 text-center shadow-sm">
          <div className="w-12 h-12 mx-auto rounded-full bg-red-100 text-red-600 flex items-center justify-center font-bold text-xl mb-3">
            !
          </div>
          <h2 className="text-lg font-bold text-slate-900">Quiz Generation Failed</h2>
          <p className="text-sm text-slate-600 mt-2">{attempt.error || "We couldn't create questions from your material."}</p>
          <button
            onClick={() => navigate(-1)}
            className="mt-5 px-4 py-2 bg-indigo-600 text-white rounded-lg text-sm font-medium hover:bg-indigo-700"
          >
            Go Back
          </button>
        </div>
      </div>
    )
  }

  const questions = attempt.questions || []
  const currentQ = questions[currentIndex]
  const currentAnswer = currentQ ? answers[currentQ.question_id] : undefined
  const progressPercent = Math.round(((currentIndex + 1) / questions.length) * 100)
  const isAllAnswered = questions.every((q) => answers[q.question_id] !== undefined)

  const handleSelectOption = (idx: number) => {
    if (!currentQ) return
    setAnswers((prev) => ({
      ...prev,
      [currentQ.question_id]: {
        selected_index: idx,
        confident: prev[currentQ.question_id]?.confident ?? false,
      },
    }))
  }

  const handleToggleConfident = () => {
    if (!currentQ) return
    setAnswers((prev) => ({
      ...prev,
      [currentQ.question_id]: {
        selected_index: prev[currentQ.question_id]?.selected_index ?? -1,
        confident: !prev[currentQ.question_id]?.confident,
      },
    }))
  }

  const handleSubmit = async () => {
    if (!isAllAnswered) {
      alert('Please answer all questions before submitting.')
      return
    }
    setSubmitting(true)
    setError(null)
    try {
      const payload = {
        answers: questions.map((q) => ({
          question_id: q.question_id,
          selected_index: answers[q.question_id].selected_index,
          confident: answers[q.question_id].confident,
        })),
      }
      await apiFetch(`/quizzes/${attemptId}/submit`, {
        method: 'POST',
        body: JSON.stringify(payload),
      })
      navigate(`/quiz/${attemptId}/result`)
    } catch (err: any) {
      setError(err.message || 'Failed to submit quiz')
      setSubmitting(false)
    }
  }

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col">
      {/* Top Bar */}
      <header className="bg-white border-b border-slate-200 px-4 py-3 sticky top-0 z-10">
        <div className="max-w-3xl mx-auto flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="font-extrabold text-indigo-600 text-sm">GapFinder AI</span>
            <span className="text-xs text-slate-400">•</span>
            <span className="text-xs text-slate-500 capitalize">{attempt.mode} Quiz</span>
          </div>
          <span className="text-xs font-semibold text-slate-700">
            Question {currentIndex + 1} of {questions.length}
          </span>
        </div>
        {/* Progress Bar */}
        <div className="max-w-3xl mx-auto w-full bg-slate-100 h-1.5 rounded-full mt-2 overflow-hidden">
          <div
            className="bg-indigo-600 h-full transition-all duration-300 rounded-full"
            style={{ width: `${progressPercent}%` }}
          />
        </div>
      </header>

      {/* Main Question Area */}
      <main className="flex-1 max-w-3xl w-full mx-auto px-4 py-8 flex flex-col justify-between">
        {currentQ && (
          <div className="space-y-6">
            {/* Topic pill */}
            <div className="flex items-center gap-2">
              <span className="px-2.5 py-1 rounded bg-indigo-50 text-indigo-700 text-xs font-medium border border-indigo-100">
                {currentQ.chapter_name}
              </span>
              <span className="text-xs text-slate-500 font-medium truncate">
                {currentQ.topic_name}
              </span>
            </div>

            {/* Question Text */}
            <h1 className="text-lg sm:text-xl font-bold text-slate-900 leading-snug">
              {currentQ.question_text}
            </h1>

            {/* 4 Options */}
            <div className="space-y-3 pt-2">
              {currentQ.options.map((opt, idx) => {
                const isSelected = currentAnswer?.selected_index === idx
                return (
                  <button
                    key={idx}
                    type="button"
                    onClick={() => handleSelectOption(idx)}
                    className={`w-full text-left p-4 rounded-xl border transition-all flex items-start gap-3 ${
                      isSelected
                        ? 'border-indigo-600 bg-indigo-50/60 ring-2 ring-indigo-500 shadow-sm'
                        : 'border-slate-200 hover:border-slate-300 bg-white'
                    }`}
                  >
                    <span
                      className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold shrink-0 mt-0.5 ${
                        isSelected
                          ? 'bg-indigo-600 text-white'
                          : 'bg-slate-100 text-slate-600'
                      }`}
                    >
                      {String.fromCharCode(65 + idx)}
                    </span>
                    <span className="text-sm text-slate-800 leading-normal">{opt}</span>
                  </button>
                )
              })}
            </div>

            {/* Confidence Toggle */}
            <div className="pt-2">
              <label className="inline-flex items-center gap-2.5 cursor-pointer p-2 rounded-lg hover:bg-slate-100 transition-colors">
                <input
                  type="checkbox"
                  checked={currentAnswer?.confident ?? false}
                  onChange={handleToggleConfident}
                  className="w-4 h-4 text-indigo-600 rounded border-slate-300 focus:ring-indigo-500"
                />
                <span className="text-xs font-medium text-slate-700">
                  I'm sure about this answer <span className="text-slate-400">(gives full points, unsure gives half)</span>
                </span>
              </label>
            </div>
          </div>
        )}

        {error && <p className="text-xs text-red-600 mt-4">{error}</p>}

        {/* Navigation Buttons */}
        <div className="pt-8 border-t border-slate-200 flex justify-between items-center mt-6">
          <button
            onClick={() => setCurrentIndex((prev) => Math.max(0, prev - 1))}
            disabled={currentIndex === 0}
            className="px-4 py-2 border border-slate-300 rounded-lg text-sm text-slate-600 hover:bg-slate-100 disabled:opacity-40 transition-colors"
          >
            Previous
          </button>

          {currentIndex < questions.length - 1 ? (
            <button
              onClick={() => setCurrentIndex((prev) => prev + 1)}
              disabled={currentAnswer === undefined || currentAnswer.selected_index === -1}
              className="px-5 py-2 bg-indigo-600 text-white rounded-lg text-sm font-semibold hover:bg-indigo-700 disabled:opacity-50 transition-colors"
            >
              Next
            </button>
          ) : (
            <button
              onClick={handleSubmit}
              disabled={submitting || !isAllAnswered}
              className="px-6 py-2.5 bg-green-600 text-white rounded-lg text-sm font-bold hover:bg-green-700 disabled:opacity-50 transition-colors shadow-sm"
            >
              {submitting ? 'Submitting...' : 'Submit Answers'}
            </button>
          )}
        </div>
      </main>
    </div>
  )
}

import React, { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { Navbar } from '../components/Navbar'
import { apiFetch } from '../lib/api'

interface UnitGroup {
  unit_name: string
  topics: Array<{
    id: string
    topic_name: string
    status: string
    chunk_count: number
    has_notes: boolean
    has_textbook: boolean
  }>
}

export default function QuizSetup() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const [units, setUnits] = useState<UnitGroup[]>([])
  const [subjectName, setSubjectName] = useState('')
  const [selectedUnit, setSelectedUnit] = useState<string>('')
  const [loading, setLoading] = useState(true)
  const [generating, setGenerating] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    async function loadData() {
      try {
        const topicsList = await apiFetch<any[]>(`/subjects/${id}/topics`)
        // Group the flat list of topics by unit_name
        const map = new Map<string, any[]>()
        if (Array.isArray(topicsList)) {
          for (const t of topicsList) {
            if (!map.has(t.unit_name)) {
              map.set(t.unit_name, [])
            }
            map.get(t.unit_name)!.push(t)
          }
        }
        const groupedUnits: UnitGroup[] = Array.from(map.entries()).map(([unit_name, topics]) => ({
          unit_name,
          topics,
        }))
        setUnits(groupedUnits)
        if (groupedUnits.length > 0) {
          setSelectedUnit(groupedUnits[0].unit_name)
        }
        const subjects = await apiFetch<any[]>('/subjects')
        const current = subjects.find((s) => s.id === id)
        if (current) setSubjectName(current.name)
      } catch (err: any) {
        setError(err.message || 'Failed to load units')
      } finally {
        setLoading(false)
      }
    }
    loadData()
  }, [id])

  const handleStart = async (mode: 'diagnostic' | 'retest' | 'pulse', unit?: string) => {
    setGenerating(true)
    setError(null)
    try {
      const res = await apiFetch<{ attempt_id: string }>(`/subjects/${id}/quizzes`, {
        method: 'POST',
        body: JSON.stringify({
          mode,
          unit_name: mode === 'diagnostic' ? unit || selectedUnit : undefined,
        }),
      })
      navigate(`/quiz/${res.attempt_id}`)
    } catch (err: any) {
      setError(err.message || 'Failed to start quiz')
      setGenerating(false)
    }
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar subjectId={id} subjectName={subjectName} />
      <main className="max-w-4xl mx-auto px-4 py-8">
        <div className="mb-8">
          <h1 className="text-2xl font-bold text-slate-900">Diagnostic & Mastery Quiz</h1>
          <p className="text-sm text-slate-600 mt-1">
            Questions are generated strictly from your uploaded notes and textbooks with verifiable citations.
          </p>
        </div>

        {error && (
          <div className="mb-6 p-4 rounded-lg bg-red-50 border border-red-200 text-sm text-red-700">
            {error}
          </div>
        )}

        {loading ? (
          <div className="animate-pulse space-y-4">
            <div className="h-40 bg-white rounded-xl border border-slate-200" />
            <div className="h-32 bg-white rounded-xl border border-slate-200" />
          </div>
        ) : (
          <div className="space-y-6">
            {/* Mode 1: Chapter Diagnostic */}
            <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h2 className="text-lg font-semibold text-slate-900">Chapter Diagnostic</h2>
                  <p className="text-xs text-slate-500">2 questions per topic in the chosen unit to discover knowledge gaps.</p>
                </div>
                <span className="px-2.5 py-1 text-xs font-medium rounded-full bg-indigo-50 text-indigo-700 border border-indigo-100">
                  Recommended
                </span>
              </div>

              <div className="space-y-3">
                <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider">
                  Select Chapter / Unit
                </label>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  {units.map((u) => {
                    const materialTopics = u.topics.filter((t) => t.has_notes || t.has_textbook).length
                    const isSelected = selectedUnit === u.unit_name
                    return (
                      <div
                        key={u.unit_name}
                        onClick={() => setSelectedUnit(u.unit_name)}
                        className={`p-4 rounded-lg border cursor-pointer transition-all ${
                          isSelected
                            ? 'border-indigo-600 bg-indigo-50/50 shadow-sm ring-1 ring-indigo-600'
                            : 'border-slate-200 hover:border-slate-300 bg-white'
                        }`}
                      >
                        <h3 className="font-semibold text-sm text-slate-900">{u.unit_name}</h3>
                        <p className="text-xs text-slate-500 mt-1">
                          {materialTopics} of {u.topics.length} topics have study material
                        </p>
                      </div>
                    )
                  })}
                </div>

                <div className="pt-4 flex justify-end">
                  <button
                    onClick={() => handleStart('diagnostic')}
                    disabled={generating || !selectedUnit}
                    className="px-5 py-2.5 bg-indigo-600 text-white rounded-lg text-sm font-semibold hover:bg-indigo-700 disabled:opacity-50 transition-colors shadow-sm"
                  >
                    {generating ? 'Generating Questions...' : 'Start Diagnostic Quiz'}
                  </button>
                </div>
              </div>
            </div>

            {/* Quick Actions: Re-test & Daily Pulse */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm flex flex-col justify-between">
                <div>
                  <h3 className="font-semibold text-slate-900 text-sm">Targeted Re-test</h3>
                  <p className="text-xs text-slate-500 mt-1">
                    Retest up to 8 Weak & Medium topics using different passages to verify mastery.
                  </p>
                </div>
                <button
                  onClick={() => handleStart('retest')}
                  disabled={generating}
                  className="mt-4 px-4 py-2 border border-slate-300 hover:bg-slate-50 text-slate-700 text-sm font-medium rounded-lg transition-colors"
                >
                  Start Re-test
                </button>
              </div>

              <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm flex flex-col justify-between">
                <div>
                  <h3 className="font-semibold text-slate-900 text-sm">Daily 5-Min Pulse</h3>
                  <p className="text-xs text-slate-500 mt-1">
                    Quick 3-question diagnostic on your weakest topics to maintain retention.
                  </p>
                </div>
                <button
                  onClick={() => handleStart('pulse')}
                  disabled={generating}
                  className="mt-4 px-4 py-2 bg-slate-900 hover:bg-slate-800 text-white text-sm font-medium rounded-lg transition-colors"
                >
                  Take 3-Question Pulse
                </button>
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  )
}

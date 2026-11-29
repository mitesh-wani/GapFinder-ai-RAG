import React, { useState, useEffect } from 'react'
import { useParams, Link, useNavigate } from 'react-router-dom'
import { Navbar } from '../components/Navbar'
import { apiFetch } from '../lib/api'
import { StatusBadge } from '../components/ui/StatusBadge'

interface GapTopic {
  topic_id: string
  unit_name: string
  topic_name: string
  status: 'WEAK' | 'SHAKY' | 'MASTERED' | 'UNTESTED'
  label: string
  score: number | null
  reason: string | null
  exam_value: number
  has_material: boolean
  last_attempt_id: string | null
}

interface GapReportData {
  counts: {
    weak: number
    medium: number
    strong: number
    untested: number
  }
  tested: number
  total: number
  topics: GapTopic[]
}

export default function GapReport() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const [data, setData] = useState<GapReportData | null>(null)
  const [loading, setLoading] = useState(true)
  const [filter, setFilter] = useState<string>('ALL')
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    async function loadReport() {
      try {
        const res = await apiFetch<GapReportData>(`/subjects/${id}/gap-report`)
        setData(res)
      } catch (err: any) {
        setError(err.message || 'Failed to load gap report')
      } finally {
        setLoading(false)
      }
    }
    loadReport()
  }, [id])

  const handleRetestTopic = async (topicId: string) => {
    try {
      const res = await apiFetch<{ attempt_id: string }>(`/subjects/${id}/quizzes`, {
        method: 'POST',
        body: JSON.stringify({ mode: 'retest', topic_ids: [topicId] }),
      })
      navigate(`/quiz/${res.attempt_id}`)
    } catch (err: any) {
      alert(err.message || 'Failed to start re-test')
    }
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-50">
        <Navbar subjectId={id} />
        <div className="max-w-5xl mx-auto px-4 py-8 animate-pulse space-y-4">
          <div className="h-28 bg-white rounded-xl border border-slate-200" />
          <div className="h-64 bg-white rounded-xl border border-slate-200" />
        </div>
      </div>
    )
  }

  if (error || !data) {
    return (
      <div className="min-h-screen bg-slate-50">
        <Navbar subjectId={id} />
        <div className="max-w-md mx-auto mt-12 p-6 bg-white rounded-xl border border-red-200 text-center">
          <p className="text-sm text-red-600">{error || 'Report not found'}</p>
        </div>
      </div>
    )
  }

  const { counts, tested, total, topics } = data
  const diagnosedPercent = total > 0 ? Math.round((tested / total) * 100) : 0

  // Filter and sort: Weak first, then by exam_value desc
  const filtered = topics
    .filter((t) => (filter === 'ALL' ? true : t.status === filter))
    .sort((a, b) => b.exam_value - a.exam_value)

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar subjectId={id} />
      <main className="max-w-5xl mx-auto px-4 py-8">
        <div className="mb-6">
          <h1 className="text-2xl font-bold text-slate-900">Knowledge Gap Report</h1>
          <p className="text-sm text-slate-600 mt-1">
            Diagnostic assessment of your exam preparedness by topic priority.
          </p>
        </div>

        {/* Progress Bar: X / Y Topics Diagnosed */}
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm mb-6">
          <div className="flex justify-between items-center mb-2">
            <span className="text-xs font-bold text-slate-700 uppercase tracking-wider">
              Diagnosed Topics
            </span>
            <span className="text-xs font-semibold text-indigo-700">
              {tested} / {total} topics ({diagnosedPercent}%)
            </span>
          </div>
          <div className="w-full bg-slate-100 h-2.5 rounded-full overflow-hidden">
            <div
              className="bg-indigo-600 h-full rounded-full transition-all duration-500"
              style={{ width: `${diagnosedPercent}%` }}
            />
          </div>
        </div>

        {/* 4 Summary Cards */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 mb-6">
          <button
            onClick={() => setFilter(filter === 'WEAK' ? 'ALL' : 'WEAK')}
            className={`p-4 rounded-xl border text-left transition-all ${
              filter === 'WEAK' ? 'border-red-500 ring-2 ring-red-400 bg-red-50/50' : 'bg-white border-slate-200 hover:border-slate-300'
            }`}
          >
            <span className="text-xs font-semibold text-red-600 uppercase">Weak</span>
            <div className="text-2xl font-black text-slate-900 mt-1">{counts.weak}</div>
            <span className="text-[11px] text-slate-500">Score &lt; 50%</span>
          </button>

          <button
            onClick={() => setFilter(filter === 'SHAKY' ? 'ALL' : 'SHAKY')}
            className={`p-4 rounded-xl border text-left transition-all ${
              filter === 'SHAKY' ? 'border-amber-500 ring-2 ring-amber-400 bg-amber-50/50' : 'bg-white border-slate-200 hover:border-slate-300'
            }`}
          >
            <span className="text-xs font-semibold text-amber-600 uppercase">Medium</span>
            <div className="text-2xl font-black text-slate-900 mt-1">{counts.medium}</div>
            <span className="text-[11px] text-slate-500">50% - 79%</span>
          </button>

          <button
            onClick={() => setFilter(filter === 'MASTERED' ? 'ALL' : 'MASTERED')}
            className={`p-4 rounded-xl border text-left transition-all ${
              filter === 'MASTERED' ? 'border-green-500 ring-2 ring-green-400 bg-green-50/50' : 'bg-white border-slate-200 hover:border-slate-300'
            }`}
          >
            <span className="text-xs font-semibold text-green-600 uppercase">Strong</span>
            <div className="text-2xl font-black text-slate-900 mt-1">{counts.strong}</div>
            <span className="text-[11px] text-slate-500">Score &ge; 80%</span>
          </button>

          <button
            onClick={() => setFilter(filter === 'UNTESTED' ? 'ALL' : 'UNTESTED')}
            className={`p-4 rounded-xl border text-left transition-all ${
              filter === 'UNTESTED' ? 'border-slate-500 ring-2 ring-slate-400 bg-slate-50' : 'bg-white border-slate-200 hover:border-slate-300'
            }`}
          >
            <span className="text-xs font-semibold text-slate-500 uppercase">Not Tested</span>
            <div className="text-2xl font-black text-slate-900 mt-1">{counts.untested}</div>
            <span className="text-[11px] text-slate-500">Needs diagnostic</span>
          </button>
        </div>

        {/* Topics List */}
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm divide-y divide-slate-100 overflow-hidden">
          {filtered.length === 0 ? (
            <div className="p-8 text-center text-sm text-slate-500">
              No topics in this status category.
            </div>
          ) : (
            filtered.map((topic) => (
              <div key={topic.topic_id} className="p-4 sm:p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4 hover:bg-slate-50/50 transition-colors">
                <div className="space-y-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-semibold text-slate-900 text-sm">{topic.topic_name}</span>
                    <StatusBadge status={topic.status} />
                    <span className="text-xs text-slate-400">• {topic.unit_name}</span>
                    {topic.exam_value > 0.6 && (
                      <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-indigo-50 text-indigo-700 border border-indigo-100">
                        High Exam ROI
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-slate-600 leading-relaxed">
                    {topic.reason || (topic.status === 'UNTESTED' ? 'Not tested yet. Take a diagnostic quiz to assess.' : '')}
                  </p>
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  {topic.has_material ? (
                    <>
                      <Link
                        to={`/topics/${topic.topic_id}/revise`}
                        className="px-3 py-1.5 border border-slate-300 rounded-lg text-xs font-semibold text-slate-700 hover:bg-slate-100 transition-colors"
                      >
                        Revise Notes
                      </Link>
                      <button
                        onClick={() => handleRetestTopic(topic.topic_id)}
                        className="px-3 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg text-xs font-semibold transition-colors shadow-sm"
                      >
                        Re-test
                      </button>
                    </>
                  ) : (
                    <span className="text-xs text-amber-600 font-medium px-2.5 py-1 bg-amber-50 rounded border border-amber-200">
                      No material found
                    </span>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      </main>
    </div>
  )
}

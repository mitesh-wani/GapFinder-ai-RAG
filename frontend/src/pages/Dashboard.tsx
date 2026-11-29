import React, { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { Navbar } from '../components/Navbar'
import { apiFetch } from '../lib/api'
import { ReadinessRing } from '../components/ui/ReadinessRing'
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts'

interface DashboardData {
  readiness: number
  counts: {
    weak: number
    medium: number
    strong: number
    untested: number
  }
  attempts: Array<{
    attempt_id: string
    date: string
    mode: string
    overall_score: number
  }>
  topic_history: Array<{
    topic_name: string
    points: Array<{ attempt_no: number; score: number }>
  }>
}

export default function Dashboard() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const [data, setData] = useState<DashboardData | null>(null)
  const [selectedTopic, setSelectedTopic] = useState<string>('')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    async function loadDash() {
      try {
        const res = await apiFetch<DashboardData>(`/subjects/${id}/dashboard`)
        setData(res)
        if (res.topic_history?.[0]) {
          setSelectedTopic(res.topic_history[0].topic_name)
        }
      } catch (err: any) {
        console.error(err)
      } finally {
        setLoading(false)
      }
    }
    loadDash()
  }, [id])

  const handlePulse = async () => {
    try {
      const res = await apiFetch<{ attempt_id: string }>(`/subjects/${id}/quizzes`, {
        method: 'POST',
        body: JSON.stringify({ mode: 'pulse' }),
      })
      navigate(`/quiz/${res.attempt_id}`)
    } catch (err: any) {
      alert(err.message || 'Failed to start pulse quiz')
    }
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-50">
        <Navbar subjectId={id} />
        <div className="max-w-5xl mx-auto px-4 py-8 animate-pulse space-y-4">
          <div className="h-60 bg-white rounded-xl border border-slate-200" />
        </div>
      </div>
    )
  }

  if (!data) return null

  // Chart data formatting
  const attemptChartData = data.attempts.map((a, i) => ({
    name: `Attempt ${i + 1}`,
    score: Math.round(a.overall_score * 100),
  }))

  const activeTopicPoints =
    data.topic_history.find((t) => t.topic_name === selectedTopic)?.points.map((p) => ({
      name: `Test ${p.attempt_no}`,
      score: Math.round(p.score * 100),
    })) || []

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar subjectId={id} />
      <main className="max-w-5xl mx-auto px-4 py-8 space-y-6">
        {/* Top Overview: Readiness Score + Quick Pulse */}
        <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm flex flex-col md:flex-row items-center justify-between gap-6">
          <div className="flex flex-col sm:flex-row items-center gap-6 text-center sm:text-left">
            <ReadinessRing score={data.readiness} />
            <div className="space-y-1">
              <h1 className="text-2xl font-black text-slate-900">Exam Readiness Score</h1>
              <p className="text-xs text-slate-500 max-w-sm">
                Weighted calculation across your mastery scores and past-year exam question weights.
              </p>
              <div className="flex items-center gap-3 pt-2">
                <span className="text-xs font-semibold text-red-600 bg-red-50 px-2 py-0.5 rounded border border-red-100">
                  {data.counts.weak} Weak
                </span>
                <span className="text-xs font-semibold text-amber-600 bg-amber-50 px-2 py-0.5 rounded border border-amber-100">
                  {data.counts.medium} Medium
                </span>
                <span className="text-xs font-semibold text-green-600 bg-green-50 px-2 py-0.5 rounded border border-green-100">
                  {data.counts.strong} Strong
                </span>
                <span className="text-xs font-semibold text-slate-500 bg-slate-100 px-2 py-0.5 rounded">
                  {data.counts.untested} Untested
                </span>
              </div>
            </div>
          </div>

          <div className="shrink-0">
            <button
              onClick={handlePulse}
              className="px-5 py-3 bg-slate-900 hover:bg-slate-800 text-white rounded-xl text-sm font-bold shadow-sm transition-all"
            >
              Daily 5-Min Pulse Quiz
            </button>
          </div>
        </div>

        {/* Charts Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {/* Attempt History Chart */}
          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
            <h2 className="font-bold text-sm text-slate-900 uppercase tracking-wider mb-4">
              Overall Score Progression
            </h2>
            {attemptChartData.length === 0 ? (
              <div className="h-48 flex items-center justify-center text-xs text-slate-400">
                No quiz attempts completed yet.
              </div>
            ) : (
              <div className="h-48">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={attemptChartData}>
                    <XAxis dataKey="name" stroke="#94a3b8" fontSize={11} />
                    <YAxis domain={[0, 100]} stroke="#94a3b8" fontSize={11} />
                    <Tooltip />
                    <Line
                      type="monotone"
                      dataKey="score"
                      stroke="#4f46e5"
                      strokeWidth={2.5}
                      dot={{ r: 4 }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>

          {/* Topic Score History */}
          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between mb-4">
                <h2 className="font-bold text-sm text-slate-900 uppercase tracking-wider">
                  Topic Retention
                </h2>
                {data.topic_history.length > 0 && (
                  <select
                    value={selectedTopic}
                    onChange={(e) => setSelectedTopic(e.target.value)}
                    className="text-xs border border-slate-300 rounded px-2 py-1 max-w-[160px]"
                  >
                    {data.topic_history.map((t) => (
                      <option key={t.topic_name} value={t.topic_name}>
                        {t.topic_name}
                      </option>
                    ))}
                  </select>
                )}
              </div>

              {activeTopicPoints.length === 0 ? (
                <div className="h-48 flex items-center justify-center text-xs text-slate-400">
                  Select a topic to view re-test improvement.
                </div>
              ) : (
                <div className="h-48">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={activeTopicPoints}>
                      <XAxis dataKey="name" stroke="#94a3b8" fontSize={11} />
                      <YAxis domain={[0, 100]} stroke="#94a3b8" fontSize={11} />
                      <Tooltip />
                      <Line
                        type="monotone"
                        dataKey="score"
                        stroke="#10b981"
                        strokeWidth={2.5}
                        dot={{ r: 4 }}
                      />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>
          </div>
        </div>
      </main>
    </div>
  )
}

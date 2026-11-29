import React, { useState, useEffect } from 'react'
import { useParams, Link } from 'react-router-dom'
import { Navbar } from '../components/Navbar'
import { apiFetch } from '../lib/api'
import { StatusBadge } from '../components/ui/StatusBadge'

interface PlanItem {
  topic_id: string
  topic_name: string
  unit_name: string
  status: string
  minutes: number
  priority: number
  why: string
}

interface PlanDay {
  day: number
  total_minutes: number
  items: PlanItem[]
}

interface PlanData {
  settings: {
    plan_days: number
    plan_hours_per_day: number
  }
  days: PlanDay[]
  dropped: Array<{ topic_id: string; topic_name: string; reason: string }>
  no_material: Array<{ topic_id: string; topic_name: string }>
  summary: {
    planned_topics: number
    dropped_topics: number
    total_minutes: number
  }
}

export default function Plan() {
  const { id } = useParams<{ id: string }>()
  const [plan, setPlan] = useState<PlanData | null>(null)
  const [days, setDays] = useState(5)
  const [hours, setHours] = useState(2)
  const [loading, setLoading] = useState(true)
  const [updating, setUpdating] = useState(false)
  const [toast, setToast] = useState<string | null>(null)

  const loadPlan = async () => {
    try {
      const data = await apiFetch<PlanData>(`/subjects/${id}/plan`)
      setPlan(data)
      setDays(data.settings.plan_days)
      setHours(data.settings.plan_hours_per_day)
    } catch (err: any) {
      console.error(err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadPlan()
  }, [id])

  const handleUpdateSettings = async (e: React.FormEvent) => {
    e.preventDefault()
    setUpdating(true)
    try {
      await apiFetch(`/subjects/${id}/plan-settings`, {
        method: 'PATCH',
        body: JSON.stringify({ plan_days: Number(days), plan_hours_per_day: Number(hours) }),
      })
      await loadPlan()
      setToast('Revision plan recalculated successfully.')
      setTimeout(() => setToast(null), 3500)
    } catch (err: any) {
      alert(err.message || 'Failed to update plan settings')
    } finally {
      setUpdating(false)
    }
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar subjectId={id} />
      <main className="max-w-5xl mx-auto px-4 py-8">
        <div className="mb-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Time-Constrained Revision Plan</h1>
            <p className="text-sm text-slate-600 mt-1">
              Prioritizes high Exam-Value and weak topics to maximize final grade within your schedule.
            </p>
          </div>
        </div>

        {toast && (
          <div className="mb-4 p-3 rounded-lg bg-green-50 border border-green-200 text-xs font-semibold text-green-800">
            {toast}
          </div>
        )}

        {/* Settings Bar */}
        <form onSubmit={handleUpdateSettings} className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm mb-6 flex flex-wrap items-end gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">
              Study Days Left (1-60)
            </label>
            <input
              type="number"
              min={1}
              max={60}
              value={days}
              onChange={(e) => setDays(Number(e.target.value))}
              className="w-32 px-3 py-1.5 text-sm border border-slate-300 rounded-lg focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">
              Hours Per Day (0.5-12)
            </label>
            <input
              type="number"
              step={0.5}
              min={0.5}
              max={12}
              value={hours}
              onChange={(e) => setHours(Number(e.target.value))}
              className="w-32 px-3 py-1.5 text-sm border border-slate-300 rounded-lg focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          <button
            type="submit"
            disabled={updating}
            className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg text-sm font-semibold transition-colors shadow-sm disabled:opacity-50"
          >
            {updating ? 'Recalculating...' : 'Update Plan'}
          </button>
        </form>

        {loading ? (
          <div className="animate-pulse space-y-4">
            <div className="h-40 bg-white rounded-xl border border-slate-200" />
          </div>
        ) : !plan || plan.days.length === 0 ? (
          <div className="bg-white rounded-xl border border-slate-200 p-8 text-center">
            <h3 className="font-bold text-slate-900 text-base">You're on track!</h3>
            <p className="text-xs text-slate-500 mt-1">
              No weak or untested topics need revision. Take a diagnostic to test more units.
            </p>
          </div>
        ) : (
          <div className="space-y-6">
            {/* Day by Day Cards */}
            {plan.days.map((day) => (
              <div key={day.day} className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
                <div className="bg-slate-50/80 px-5 py-3 border-b border-slate-200 flex justify-between items-center">
                  <span className="font-bold text-sm text-slate-900">Day {day.day}</span>
                  <span className="text-xs font-semibold text-slate-500">
                    {day.total_minutes} mins scheduled
                  </span>
                </div>
                <div className="divide-y divide-slate-100">
                  {day.items.map((item) => (
                    <div key={item.topic_id} className="p-4 sm:p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                      <div className="space-y-1">
                        <div className="flex items-center gap-2">
                          <span className="font-semibold text-sm text-slate-900">{item.topic_name}</span>
                          <StatusBadge status={item.status} />
                          <span className="text-xs font-bold text-indigo-700 bg-indigo-50 px-2 py-0.5 rounded">
                            {item.minutes} min
                          </span>
                        </div>
                        <p className="text-xs text-slate-500">{item.why}</p>
                      </div>

                      <div className="flex items-center gap-2">
                        <Link
                          to={`/topics/${item.topic_id}/revise`}
                          className="px-3 py-1.5 border border-slate-300 rounded-lg text-xs font-semibold text-slate-700 hover:bg-slate-100 transition-colors"
                        >
                          Revise
                        </Link>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ))}

            {/* Dropped Topics */}
            {plan.dropped.length > 0 && (
              <div className="bg-white rounded-xl border border-amber-200 p-5 shadow-sm">
                <h3 className="font-bold text-sm text-amber-800 uppercase tracking-wider mb-2">
                  Dropped Topics ({plan.dropped.length})
                </h3>
                <p className="text-xs text-slate-500 mb-3">
                  These topics could not fit into your allocated hours. Increase your days or daily hours to cover them.
                </p>
                <div className="flex flex-wrap gap-2">
                  {plan.dropped.map((d) => (
                    <span key={d.topic_id} className="px-2.5 py-1 rounded bg-amber-50 text-amber-800 text-xs border border-amber-200">
                      {d.topic_name}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </main>
    </div>
  )
}

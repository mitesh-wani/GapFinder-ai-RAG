import React, { useState, useEffect } from 'react'
import { Navbar } from '../components/Navbar'
import { apiFetch } from '../lib/api'

interface ClassItem {
  id: string
  name: string
  join_code: string
  students: number
}

interface HeatTile {
  topic_name: string
  unit_name: string
  students_tested: number
  students_weak: number
  pct_weak: number | null
  avg_score: number | null
  color: 'green' | 'amber' | 'red' | 'grey'
}

export default function Teacher() {
  const [classes, setClasses] = useState<ClassItem[]>([])
  const [selectedClass, setSelectedClass] = useState<string>('')
  const [newClassName, setNewClassName] = useState('')
  const [heatmap, setHeatmap] = useState<HeatTile[]>([])
  const [brief, setBrief] = useState<string[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    async function loadTeacherData() {
      try {
        const cls = await apiFetch<ClassItem[]>('/classes')
        setClasses(cls)
        if (cls[0]) {
          setSelectedClass(cls[0].id)
        }
      } catch (err: any) {
        setError(err.message || 'Teacher access required.')
      } finally {
        setLoading(false)
      }
    }
    loadTeacherData()
  }, [])

  useEffect(() => {
    if (!selectedClass) return
    async function loadHeatmap() {
      try {
        const heat = await apiFetch<{ tiles: HeatTile[] }>(`/classes/${selectedClass}/heatmap`)
        setHeatmap(heat.tiles || [])
        const b = await apiFetch<{ bullets: string[] }>(`/classes/${selectedClass}/brief`)
        setBrief(b.bullets || [])
      } catch (err: any) {
        console.error(err)
      }
    }
    loadHeatmap()
  }, [selectedClass])

  const handleCreateClass = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!newClassName.trim()) return
    try {
      const created = await apiFetch<ClassItem>('/classes', {
        method: 'POST',
        body: JSON.stringify({ name: newClassName.trim() }),
      })
      setClasses([created, ...classes])
      setSelectedClass(created.id)
      setNewClassName('')
    } catch (err: any) {
      alert(err.message || 'Failed to create class')
    }
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar />
      <main className="max-w-6xl mx-auto px-4 py-8 space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Teacher Class Heatmap</h1>
          <p className="text-sm text-slate-600 mt-1">
            Aggregate student mastery heatmap and AI pre-lecture brief.
          </p>
        </div>

        {error && (
          <div className="p-4 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-800">
            {error} (Make sure your user profile has role = 'teacher' in Supabase).
          </div>
        )}

        {/* Classes Bar */}
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <span className="text-xs font-bold text-slate-700 uppercase">Select Class:</span>
            <select
              value={selectedClass}
              onChange={(e) => setSelectedClass(e.target.value)}
              className="text-sm border border-slate-300 rounded-lg px-3 py-1.5 font-medium"
            >
              {classes.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name} (Code: {c.join_code})
                </option>
              ))}
            </select>
          </div>

          <form onSubmit={handleCreateClass} className="flex gap-2">
            <input
              type="text"
              placeholder="New class name..."
              value={newClassName}
              onChange={(e) => setNewClassName(e.target.value)}
              className="text-sm border border-slate-300 rounded-lg px-3 py-1.5"
            />
            <button
              type="submit"
              className="px-4 py-1.5 bg-indigo-600 text-white rounded-lg text-xs font-semibold hover:bg-indigo-700"
            >
              Add Class
            </button>
          </form>
        </div>

        {/* Pre-lecture Brief */}
        {brief.length > 0 && (
          <div className="bg-indigo-50/70 border border-indigo-200 rounded-xl p-5 shadow-sm">
            <h2 className="text-xs font-bold uppercase tracking-wider text-indigo-900 mb-2">
              Pre-Lecture Brief
            </h2>
            <ul className="space-y-1.5 text-xs text-indigo-900 leading-relaxed list-disc pl-4">
              {brief.map((b, i) => (
                <li key={i}>{b}</li>
              ))}
            </ul>
          </div>
        )}

        {/* Heatmap Grid */}
        <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
          <h2 className="text-sm font-bold text-slate-900 uppercase tracking-wider mb-4">
            Topic Weakness Matrix
          </h2>

          {heatmap.length === 0 ? (
            <p className="text-xs text-slate-500 py-6 text-center">
              No students have taken diagnostics for this class yet.
            </p>
          ) : (
            <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-3">
              {heatmap.map((tile, i) => {
                let bg = 'bg-slate-100 text-slate-600 border-slate-200'
                if (tile.color === 'red') bg = 'bg-red-100 text-red-900 border-red-300'
                else if (tile.color === 'amber') bg = 'bg-amber-100 text-amber-900 border-amber-300'
                else if (tile.color === 'green') bg = 'bg-green-100 text-green-900 border-green-300'

                return (
                  <div key={i} className={`p-3 rounded-lg border flex flex-col justify-between ${bg}`}>
                    <span className="font-semibold text-xs leading-tight">{tile.topic_name}</span>
                    <div className="mt-2 text-[10px] opacity-80">
                      {tile.pct_weak !== null ? `${Math.round(tile.pct_weak * 100)}% weak` : 'Untested'} ({tile.students_tested} tested)
                    </div>
                  </div>
                )
              })}
            </div>
          )}
        </div>
      </main>
    </div>
  )
}

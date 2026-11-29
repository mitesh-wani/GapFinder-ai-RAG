import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '../lib/api'
import { useAuth } from '../lib/AuthContext'

interface Subject {
  id: string
  name: string
  pipeline_status: string
  created_at: string
}

export default function Subjects() {
  const [newName, setNewName] = useState('')
  const { signOut } = useAuth()
  const queryClient = useQueryClient()
  const navigate = useNavigate()

  const {
    data: subjects,
    isLoading,
    error: queryError,
  } = useQuery({
    queryKey: ['subjects'],
    queryFn: () => apiFetch<Subject[]>('/subjects'),
  })

  const createMutation = useMutation({
    mutationFn: (name: string) =>
      apiFetch<Subject>('/subjects', {
        method: 'POST',
        body: JSON.stringify({ name }),
      }),
    onSuccess: (newSubject) => {
      queryClient.invalidateQueries({ queryKey: ['subjects'] })
      setNewName('')
      // Immediately navigate to the subject so the user can upload files!
      if (newSubject?.id) {
        navigate(`/subjects/${newSubject.id}`)
      }
    },
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) =>
      apiFetch(`/subjects/${id}`, { method: 'DELETE' }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['subjects'] })
    },
  })

  const statusColor: Record<string, string> = {
    empty: 'bg-slate-100 text-slate-700 border-slate-200',
    processing: 'bg-amber-100 text-amber-800 border-amber-200',
    ready: 'bg-green-100 text-green-800 border-green-200',
    failed: 'bg-red-100 text-red-800 border-red-200',
  }

  const errorMessage =
    (createMutation.error as Error)?.message ||
    (queryError as Error)?.message ||
    null

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="bg-white border-b border-slate-200 shadow-sm">
        <div className="max-w-4xl mx-auto px-4 py-4 flex justify-between items-center">
          <div className="flex items-center gap-2">
            <span className="text-xl font-black bg-gradient-to-r from-indigo-600 to-violet-600 bg-clip-text text-transparent">
              GapFinder AI
            </span>
          </div>
          <button
            onClick={signOut}
            className="text-xs text-slate-600 hover:text-slate-900 border border-slate-300 px-3 py-1.5 rounded-lg hover:bg-slate-50 transition-colors"
          >
            Sign Out
          </button>
        </div>
      </header>

      <main className="max-w-4xl mx-auto px-4 py-8">
        <div className="mb-6">
          <h2 className="text-2xl font-bold text-slate-900">Your Subjects</h2>
          <p className="text-xs text-slate-500 mt-1">
            Create or select a subject to upload your syllabus, notes, and past exam papers.
          </p>
        </div>

        {/* Error notification banner */}
        {errorMessage && (
          <div className="mb-6 p-4 rounded-xl bg-red-50 border border-red-200 text-xs text-red-700 flex flex-col gap-1">
            <span className="font-bold">Error communicating with server:</span>
            <span>{errorMessage}</span>
            <span className="text-[11px] text-red-500 mt-1">
              Ensure your FastAPI backend is running at <code className="font-mono bg-red-100 px-1 py-0.5 rounded">http://127.0.0.1:8000</code> and your database connection is active.
            </span>
          </div>
        )}

        {/* Create new subject form */}
        <form
          onSubmit={(e) => {
            e.preventDefault()
            if (newName.trim()) {
              createMutation.mutate(newName.trim())
            }
          }}
          className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm flex flex-col sm:flex-row gap-3 mb-8"
        >
          <input
            type="text"
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            placeholder="e.g. Operating Systems, Computer Networks, Physics..."
            className="flex-1 border border-slate-300 rounded-lg px-3.5 py-2.5 text-sm focus:ring-2 focus:ring-indigo-500 focus:outline-none"
            disabled={createMutation.isPending}
          />
          <button
            type="submit"
            disabled={createMutation.isPending || !newName.trim()}
            className="bg-indigo-600 text-white px-5 py-2.5 rounded-lg text-sm font-semibold hover:bg-indigo-700 disabled:opacity-50 transition-colors shadow-sm shrink-0"
          >
            {createMutation.isPending ? 'Creating...' : '+ Add Subject'}
          </button>
        </form>

        {/* Subject list */}
        {isLoading ? (
          <div className="space-y-3">
            {[1, 2, 3].map((i) => (
              <div key={i} className="bg-white rounded-xl border border-slate-200 p-5 animate-pulse h-20" />
            ))}
          </div>
        ) : subjects && subjects.length > 0 ? (
          <div className="space-y-3">
            {subjects.map((s) => (
              <div
                key={s.id}
                className="bg-white rounded-xl border border-slate-200 shadow-sm p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4 hover:border-indigo-300 transition-all"
              >
                <div className="flex items-center gap-3 flex-wrap">
                  <Link
                    to={`/subjects/${s.id}`}
                    className="font-bold text-base text-slate-900 hover:text-indigo-600 transition-colors"
                  >
                    {s.name}
                  </Link>
                  <span
                    className={`text-[11px] font-semibold uppercase px-2.5 py-0.5 rounded-full border ${
                      statusColor[s.pipeline_status] || 'bg-slate-100 text-slate-600'
                    }`}
                  >
                    {s.pipeline_status}
                  </span>
                </div>

                <div className="flex items-center gap-2">
                  <Link
                    to={`/subjects/${s.id}`}
                    className="px-4 py-2 bg-indigo-50 hover:bg-indigo-100 text-indigo-700 rounded-lg text-xs font-semibold transition-colors"
                  >
                    Open & Upload Files &rarr;
                  </Link>
                  <button
                    onClick={() => {
                      if (confirm(`Delete "${s.name}" and all uploaded files?`)) {
                        deleteMutation.mutate(s.id)
                      }
                    }}
                    disabled={deleteMutation.isPending}
                    className="px-3 py-2 text-xs font-medium text-slate-400 hover:text-red-600 rounded-lg hover:bg-slate-50 transition-colors"
                  >
                    Delete
                  </button>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <div className="bg-white rounded-2xl border border-slate-200 p-12 text-center shadow-sm">
            <div className="w-12 h-12 rounded-full bg-indigo-50 text-indigo-600 mx-auto flex items-center justify-center font-bold text-lg mb-3">
              📚
            </div>
            <h3 className="text-base font-bold text-slate-900 mb-1">No subjects created yet</h3>
            <p className="text-xs text-slate-500 max-w-sm mx-auto">
              Type the name of a subject in the box above (like "Operating Systems") and click <b>+ Add Subject</b> to start uploading your course files.
            </p>
          </div>
        )}
      </main>
    </div>
  )
}

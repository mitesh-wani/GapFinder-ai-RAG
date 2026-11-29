import React, { useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '../lib/api'
import StatusPill from '../components/StatusPill'
import FileUploader from '../components/FileUploader'

interface FileItem {
  id: string
  source_type: string
  file_name: string
  status: string
  error?: string | null
  paper_year?: number | null
  page_count?: number | null
  created_at: string
}

interface StatusData {
  pipeline_status: string
  step?: string | null
  files: FileItem[]
  counts: {
    files?: number
    topics?: number
    chunks?: number
    pyq_questions?: number
    pages?: number
    unmapped_topics?: number
  }
}

const PIPELINE_STEPS = [
  'Reading files',
  'Extracting topics',
  'Indexing content',
  'Scoring exam value',
]

export default function SubjectDetail() {
  const { id: subjectId } = useParams<{ id: string }>()
  const queryClient = useQueryClient()
  const [forceOcr, setForceOcr] = useState(false)

  // Polling pipeline status
  const { data: statusData, refetch } = useQuery<StatusData>({
    queryKey: ['subject-status', subjectId],
    queryFn: () => apiFetch<StatusData>(`/subjects/${subjectId}/status`),
    refetchInterval: (query) => {
      const data = query.state.data
      return data?.pipeline_status === 'processing' ? 3000 : false
    },
  })

  // Start processing mutation
  const processMutation = useMutation({
    mutationFn: () =>
      apiFetch(`/subjects/${subjectId}/process?force_ocr=${forceOcr}`, {
        method: 'POST',
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['subject-status', subjectId] })
    },
  })

  // Delete file mutation
  const deleteFileMutation = useMutation({
    mutationFn: (fileId: string) =>
      apiFetch(`/files/${fileId}`, { method: 'DELETE' }),
    onSuccess: () => {
      refetch()
    },
  })

  const files = statusData?.files || []
  const hasSyllabus = files.some((f) => f.source_type === 'syllabus')
  const isProcessing = statusData?.pipeline_status === 'processing'
  const isReady = statusData?.pipeline_status === 'ready'

  return (
    <div className="min-h-screen bg-gray-50">
      <header className="bg-white border-b border-gray-200">
        <div className="max-w-5xl mx-auto px-4 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <Link to="/" className="text-gray-500 hover:text-gray-800 text-sm">
              &larr; Subjects
            </Link>
            <h1 className="text-xl font-bold text-gray-900">Subject Overview</h1>
            {statusData && (
              <StatusPill status={statusData.pipeline_status} />
            )}
          </div>
          {isReady && (
            <div className="flex flex-wrap items-center gap-2">
              <Link
                to={`/subjects/${subjectId}/topics`}
                className="bg-indigo-600 hover:bg-indigo-700 text-white px-3.5 py-1.5 rounded-lg text-xs font-semibold shadow-sm transition-colors"
              >
                Topic Map
              </Link>
              <Link
                to={`/subjects/${subjectId}/quiz`}
                className="bg-purple-600 hover:bg-purple-700 text-white px-3.5 py-1.5 rounded-lg text-xs font-semibold shadow-sm transition-colors"
              >
                Diagnostic Quiz
              </Link>
              <Link
                to={`/subjects/${subjectId}/gap-report`}
                className="bg-slate-800 hover:bg-slate-900 text-white px-3.5 py-1.5 rounded-lg text-xs font-semibold shadow-sm transition-colors"
              >
                Gap Report
              </Link>
              <Link
                to={`/subjects/${subjectId}/dashboard`}
                className="bg-emerald-600 hover:bg-emerald-700 text-white px-3.5 py-1.5 rounded-lg text-xs font-semibold shadow-sm transition-colors"
              >
                Dashboard
              </Link>
            </div>
          )}
        </div>
      </header>

      <main className="max-w-5xl mx-auto px-4 py-8 space-y-8">
        {/* Step progress bar if processing */}
        {isProcessing && (
          <div className="bg-white p-5 rounded-lg border border-yellow-200 shadow-sm">
            <h3 className="font-semibold text-gray-900 text-sm mb-3">Processing Pipeline Active</h3>
            <div className="grid grid-cols-4 gap-2">
              {PIPELINE_STEPS.map((stepName, i) => {
                const currentIdx = PIPELINE_STEPS.indexOf(statusData?.step || '')
                const isDone = currentIdx > i || isReady
                const isCurrent = statusData?.step === stepName

                return (
                  <div
                    key={stepName}
                    className={`p-2 rounded text-center border text-xs font-medium ${
                      isDone
                        ? 'bg-green-50 border-green-200 text-green-700'
                        : isCurrent
                        ? 'bg-yellow-50 border-yellow-300 text-yellow-800 animate-pulse'
                        : 'bg-gray-50 border-gray-200 text-gray-400'
                    }`}
                  >
                    {stepName}
                  </div>
                )
              })}
            </div>
          </div>
        )}

        {/* Failure view with retry button */}
        {statusData?.pipeline_status === 'failed' && (
          <div className="bg-red-50 p-5 rounded-lg border border-red-200 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <h3 className="font-semibold text-red-900 text-sm">Processing Failed</h3>
              <p className="text-xs text-red-700 mt-1">
                An issue occurred while building the topic map. Check attached file errors or try again.
              </p>
            </div>
            <button
              type="button"
              onClick={() => processMutation.mutate()}
              disabled={processMutation.isPending}
              className="bg-red-600 hover:bg-red-700 text-white px-4 py-2 rounded-lg text-xs font-medium shadow-sm transition-colors whitespace-nowrap self-start sm:self-auto"
            >
              {processMutation.isPending ? 'Retrying...' : 'Retry Processing'}
            </button>
          </div>
        )}

        {/* 4 Upload Slots */}
        <section className="bg-white p-6 rounded-lg border border-gray-200 shadow-sm">
          <h2 className="text-lg font-semibold text-gray-900 mb-1">Upload Study Materials</h2>
          <p className="text-sm text-gray-500 mb-4">
            Upload your syllabus first, followed by notes, textbooks, and past papers (PYQs).
          </p>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <FileUploader
              subjectId={subjectId!}
              sourceType="syllabus"
              label="1. Syllabus (Required)"
              description="PDF or TXT listing units & topics"
              onUploaded={() => refetch()}
            />
            <FileUploader
              subjectId={subjectId!}
              sourceType="notes"
              label="2. Study Notes"
              description="Class notes, handouts, slides"
              onUploaded={() => refetch()}
            />
            <FileUploader
              subjectId={subjectId!}
              sourceType="textbook"
              label="3. Textbook"
              description="Reference book chapters"
              onUploaded={() => refetch()}
            />
            <FileUploader
              subjectId={subjectId!}
              sourceType="pyq"
              label="4. Past Papers (PYQ)"
              description="Exam papers with marks & year"
              onUploaded={() => refetch()}
            />
          </div>
        </section>

        {/* Uploaded Files Table */}
        <section className="bg-white p-6 rounded-lg border border-gray-200 shadow-sm">
          <div className="flex justify-between items-center mb-4">
            <h2 className="text-lg font-semibold text-gray-900">
              Attached Files ({files.length})
            </h2>
            <div className="flex items-center gap-4">
              <label className="text-xs text-gray-600 flex items-center gap-1.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={forceOcr}
                  onChange={(e) => setForceOcr(e.target.checked)}
                  className="rounded border-gray-300 text-blue-600 focus:ring-blue-500"
                />
                Force Re-OCR
              </label>
              <button
                type="button"
                disabled={!hasSyllabus || isProcessing || processMutation.isPending}
                onClick={() => processMutation.mutate()}
                className="bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white px-4 py-2 rounded-lg text-sm font-medium transition-colors"
              >
                {isProcessing ? 'Processing...' : 'Build Topic Map'}
              </button>
            </div>
          </div>

          {files.length === 0 ? (
            <div className="text-center py-8 text-gray-400 text-sm">
              No files uploaded yet. Select files using the uploaders above.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm text-gray-600">
                <thead className="bg-gray-50 text-gray-700 text-xs uppercase font-semibold">
                  <tr>
                    <th className="py-2.5 px-3">Type</th>
                    <th className="py-2.5 px-3">File Name</th>
                    <th className="py-2.5 px-3">Year</th>
                    <th className="py-2.5 px-3">Pages</th>
                    <th className="py-2.5 px-3">Status</th>
                    <th className="py-2.5 px-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {files.map((file) => (
                    <tr key={file.id} className="hover:bg-gray-50">
                      <td className="py-2.5 px-3 capitalize font-medium text-gray-900">
                        {file.source_type}
                      </td>
                      <td className="py-2.5 px-3 truncate max-w-xs">{file.file_name}</td>
                      <td className="py-2.5 px-3">{file.paper_year || '—'}</td>
                      <td className="py-2.5 px-3">{file.page_count ?? '—'}</td>
                      <td className="py-2.5 px-3">
                        <StatusPill status={file.status} />
                        {file.error && (
                          <span className="block text-xs text-red-500 truncate max-w-xs mt-0.5">
                            {file.error}
                          </span>
                        )}
                      </td>
                      <td className="py-2.5 px-3 text-right">
                        <button
                          type="button"
                          onClick={() => {
                            if (confirm(`Delete ${file.file_name}?`)) {
                              deleteFileMutation.mutate(file.id)
                            }
                          }}
                          className="text-xs text-red-500 hover:text-red-700 font-medium"
                        >
                          Delete
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        {/* Counts summary if ready */}
        {statusData?.counts && isReady && (
          <section className="grid grid-cols-2 sm:grid-cols-4 gap-4">
            <div className="bg-white p-4 rounded-lg border border-gray-200 text-center">
              <span className="text-2xl font-bold text-gray-900">{statusData.counts.topics || 0}</span>
              <p className="text-xs text-gray-500 uppercase mt-1">Syllabus Topics</p>
            </div>
            <div className="bg-white p-4 rounded-lg border border-gray-200 text-center">
              <span className="text-2xl font-bold text-gray-900">{statusData.counts.chunks || 0}</span>
              <p className="text-xs text-gray-500 uppercase mt-1">Content Chunks</p>
            </div>
            <div className="bg-white p-4 rounded-lg border border-gray-200 text-center">
              <span className="text-2xl font-bold text-gray-900">{statusData.counts.pyq_questions || 0}</span>
              <p className="text-xs text-gray-500 uppercase mt-1">PYQ Questions</p>
            </div>
            <div className="bg-white p-4 rounded-lg border border-gray-200 text-center">
              <span className="text-2xl font-bold text-gray-900">{statusData.counts.unmapped_topics || 0}</span>
              <p className="text-xs text-amber-600 uppercase mt-1">Uncovered Topics</p>
            </div>
          </section>
        )}
      </main>
    </div>
  )
}

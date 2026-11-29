import React from 'react'

interface StatusPillProps {
  status: string
  label?: string
}

const statusConfig: Record<string, { bg: string; text: string }> = {
  empty: { bg: 'bg-gray-100', text: 'text-gray-700' },
  uploaded: { bg: 'bg-blue-50', text: 'text-blue-700' },
  ocr_running: { bg: 'bg-amber-50', text: 'text-amber-700' },
  ocr_done: { bg: 'bg-indigo-50', text: 'text-indigo-700' },
  chunked: { bg: 'bg-emerald-50', text: 'text-emerald-700' },
  processing: { bg: 'bg-yellow-50', text: 'text-yellow-700' },
  ready: { bg: 'bg-green-50', text: 'text-green-700' },
  failed: { bg: 'bg-red-50', text: 'text-red-700' },
}

export default function StatusPill({ status, label }: StatusPillProps) {
  const config = statusConfig[status] || { bg: 'bg-gray-100', text: 'text-gray-700' }
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${config.bg} ${config.text}`}>
      {status === 'processing' && (
        <svg className="animate-spin -ml-0.5 mr-1.5 h-3 w-3 text-yellow-600" fill="none" viewBox="0 0 24 24">
          <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
          <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z" />
        </svg>
      )}
      {label || status}
    </span>
  )
}

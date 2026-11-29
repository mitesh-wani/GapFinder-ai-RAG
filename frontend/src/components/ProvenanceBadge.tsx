import React from 'react'
import { apiFetch } from '../lib/api'

interface ProvenanceBadgeProps {
  fileName: string
  pageNumber: number
  sectionTitle?: string | null
  sourceFileId: string
}

export default function ProvenanceBadge({
  fileName,
  pageNumber,
  sectionTitle,
  sourceFileId,
}: ProvenanceBadgeProps) {
  const handleOpenPdf = async () => {
    try {
      const data = await apiFetch<{ url: string }>(`/files/${sourceFileId}/view-url?page=${pageNumber}`)
      if (data?.url) {
        window.open(data.url, '_blank', 'noopener,noreferrer')
      }
    } catch (err: any) {
      alert(`Could not open source PDF: ${err.message || 'File unavailable'}`)
    }
  }

  return (
    <div className="flex flex-wrap items-center justify-between gap-2 p-2.5 rounded-md bg-slate-50 border border-slate-200 text-xs text-slate-700">
      <div className="flex items-center gap-1.5 flex-wrap">
        <span className="font-semibold text-slate-900">Source:</span>
        <span className="truncate max-w-xs">{fileName}</span>
        <span>•</span>
        <span>Page {pageNumber}</span>
        {sectionTitle && (
          <>
            <span>•</span>
            <span className="italic text-slate-600">Section: {sectionTitle}</span>
          </>
        )}
      </div>
      <button
        type="button"
        onClick={handleOpenPdf}
        className="inline-flex items-center text-xs font-medium text-blue-600 hover:text-blue-800 underline"
      >
        Open PDF at page
      </button>
    </div>
  )
}

import React from 'react'

interface Props {
  fileName: string
  pageNumber: number
  sectionTitle?: string | null
  chunkId?: string
}

export function CitationBadge({ fileName, pageNumber, sectionTitle }: Props) {
  return (
    <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-slate-100 text-slate-700 text-xs border border-slate-200">
      <span className="font-semibold text-indigo-600">{fileName}</span>
      <span>•</span>
      <span>Page {pageNumber}</span>
      {sectionTitle && (
        <>
          <span>•</span>
          <span className="text-slate-500 truncate max-w-xs">{sectionTitle}</span>
        </>
      )}
    </div>
  )
}

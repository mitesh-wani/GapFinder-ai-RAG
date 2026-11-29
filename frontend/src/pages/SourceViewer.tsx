import React from 'react'
import { useParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { apiFetch } from '../lib/api'
import ProvenanceBadge from '../components/ProvenanceBadge'

interface ChunkData {
  id: string
  source_type: string
  chunk_index: number
  section_title?: string | null
  page_number: number
  content: string
  file_name: string
  source_file_id: string
}

export default function SourceViewer() {
  const { id: topicId } = useParams<{ id: string }>()

  const { data: chunks, isLoading, error } = useQuery<ChunkData[]>({
    queryKey: ['topic-chunks', topicId],
    queryFn: () => apiFetch<ChunkData[]>(`/topics/${topicId}/chunks`),
  })

  return (
    <div className="min-h-screen bg-gray-50">
      <header className="bg-white border-b border-gray-200">
        <div className="max-w-4xl mx-auto px-4 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => window.history.back()}
              className="text-gray-500 hover:text-gray-800 text-sm"
            >
              &larr; Back to Topic Map
            </button>
            <h1 className="text-xl font-bold text-gray-900">Topic Source Materials</h1>
          </div>
          <span className="text-xs bg-blue-50 text-blue-700 px-3 py-1 rounded-full font-medium">
            {chunks?.length || 0} Chunks matched
          </span>
        </div>
      </header>

      <main className="max-w-4xl mx-auto px-4 py-8">
        {isLoading ? (
          <div className="space-y-4">
            {[1, 2, 3].map((i) => (
              <div key={i} className="h-32 bg-white rounded-lg animate-pulse border border-gray-200" />
            ))}
          </div>
        ) : error ? (
          <div className="bg-red-50 text-red-700 p-4 rounded-lg text-sm">
            Could not load source chunks.
          </div>
        ) : !chunks || chunks.length === 0 ? (
          <div className="text-center py-12 text-gray-400 bg-white rounded-lg border border-gray-200 p-8">
            <p className="text-base font-medium text-gray-700 mb-1">No Source Chunks Matched</p>
            <p className="text-xs text-gray-500">
              No content in notes, textbooks, or past papers met the retrieval threshold for this topic.
            </p>
          </div>
        ) : (
          <div className="space-y-6">
            {chunks.map((chunk, idx) => (
              <div
                key={chunk.id}
                className="bg-white rounded-lg border border-gray-200 shadow-sm overflow-hidden"
              >
                {/* Chunk Header */}
                <div className="px-4 py-2.5 bg-gray-50 border-b border-gray-100 flex items-center justify-between text-xs">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-gray-700">#{idx + 1}</span>
                    <span className="capitalize px-2 py-0.5 rounded font-medium bg-gray-200 text-gray-800">
                      {chunk.source_type}
                    </span>
                    <span className="text-gray-400">Chunk {chunk.chunk_index}</span>
                  </div>
                </div>

                {/* Exact Text Content */}
                <div className="p-5 text-sm text-gray-800 leading-relaxed font-mono whitespace-pre-wrap bg-white">
                  {chunk.content}
                </div>

                {/* Provenance Footer */}
                <div className="p-3 bg-gray-50 border-t border-gray-100">
                  <ProvenanceBadge
                    fileName={chunk.file_name}
                    pageNumber={chunk.page_number}
                    sectionTitle={chunk.section_title}
                    sourceFileId={chunk.source_file_id}
                  />
                </div>
              </div>
            ))}
          </div>
        )}
      </main>
    </div>
  )
}

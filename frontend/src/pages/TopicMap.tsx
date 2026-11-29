import React from 'react'
import { useParams, Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { apiFetch } from '../lib/api'
import UnitAccordion from '../components/UnitAccordion'
import { TopicItem } from '../components/TopicCard'
import { Navbar } from '../components/Navbar'

interface UnmappedPYQ {
  id: string
  question_no?: string | null
  question_text: string
  marks?: number | null
  paper_year?: number | null
}

export default function TopicMap() {
  const { id: subjectId } = useParams<{ id: string }>()

  const { data: topics, isLoading, error } = useQuery<TopicItem[]>({
    queryKey: ['topics', subjectId],
    queryFn: () => apiFetch<TopicItem[]>(`/subjects/${subjectId}/topics`),
  })

  const { data: unmappedQuestions } = useQuery<UnmappedPYQ[]>({
    queryKey: ['unmapped-pyq', subjectId],
    queryFn: () => apiFetch<UnmappedPYQ[]>(`/subjects/${subjectId}/pyq/unmapped`),
  })

  // Group topics by unit_name preserving unit_order
  const groupedUnits: { unitName: string; topics: TopicItem[] }[] = []
  if (topics) {
    const map = new Map<string, TopicItem[]>()
    for (const t of topics) {
      if (!map.has(t.unit_name)) {
        map.set(t.unit_name, [])
      }
      map.get(t.unit_name)!.push(t)
    }
    for (const [unitName, unitTopics] of map.entries()) {
      groupedUnits.push({ unitName, topics: unitTopics })
    }
  }

  const totalTopics = topics?.length || 0
  const coveredTopics = topics?.filter((t) => t.chunk_count > 0).length || 0
  const coveragePercent = totalTopics > 0 ? Math.round((coveredTopics / totalTopics) * 100) : 0

  return (
    <div className="min-h-screen bg-gray-50">
      <Navbar subjectId={subjectId} />
      <header className="bg-white border-b border-gray-200">
        <div className="max-w-5xl mx-auto px-4 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <Link to={`/subjects/${subjectId}`} className="text-gray-500 hover:text-gray-800 text-sm">
              &larr; Back to Uploads
            </Link>
            <h1 className="text-xl font-bold text-gray-900">Topic Map</h1>
          </div>
          <div className="text-xs text-gray-600 bg-gray-100 px-3 py-1.5 rounded-full font-medium">
            Coverage: {coveragePercent}% ({coveredTopics}/{totalTopics} topics)
          </div>
        </div>
      </header>

      <main className="max-w-5xl mx-auto px-4 py-8 space-y-6">
        {isLoading ? (
          <div className="space-y-4">
            {[1, 2, 3].map((i) => (
              <div key={i} className="h-24 bg-white rounded-lg animate-pulse border border-gray-200" />
            ))}
          </div>
        ) : error ? (
          <div className="bg-red-50 text-red-700 p-4 rounded-lg text-sm">
            Could not load topic map. Please make sure the processing pipeline has completed.
          </div>
        ) : groupedUnits.length === 0 ? (
          <div className="text-center py-12 text-gray-400">
            No topics extracted yet. Upload a syllabus and click "Build Topic Map".
          </div>
        ) : (
          <div>
            {groupedUnits.map((group) => (
              <UnitAccordion
                key={group.unitName}
                unitName={group.unitName}
                topics={group.topics}
              />
            ))}

            {/* Unmapped PYQ Section */}
            {unmappedQuestions && unmappedQuestions.length > 0 && (
              <div className="mt-8 bg-white border border-amber-200 rounded-lg p-5 shadow-sm">
                <h3 className="font-semibold text-amber-900 text-sm mb-2">
                  Unmapped PYQ Questions ({unmappedQuestions.length})
                </h3>
                <p className="text-xs text-amber-700 mb-4">
                  These exam questions could not be automatically mapped to any syllabus topic.
                </p>
                <div className="space-y-2 max-h-60 overflow-y-auto">
                  {unmappedQuestions.map((q) => (
                    <div key={q.id} className="p-2.5 bg-amber-50 rounded border border-amber-100 text-xs text-gray-800 flex justify-between">
                      <span className="truncate max-w-lg">{q.question_text}</span>
                      <span className="font-medium text-amber-800 whitespace-nowrap ml-2">
                        {q.marks ? `[${q.marks}M]` : ''} {q.paper_year || ''}
                      </span>
                    </div>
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

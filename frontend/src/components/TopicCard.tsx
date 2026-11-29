import React, { useState } from 'react'
import { Link } from 'react-router-dom'

export interface TopicItem {
  id: string
  unit_order: number
  unit_name: string
  topic_order: number
  topic_name: string
  search_keywords: string[]
  pyq_total_marks: number
  pyq_frequency: number
  exam_value: number
  chunk_count: number
  has_notes: boolean
  has_textbook: boolean
  has_pyq: boolean
}

interface TopicCardProps {
  topic: TopicItem
}

export default function TopicCard({ topic }: TopicCardProps) {
  const [showAliases, setShowAliases] = useState(false)
  const examPercent = Math.round((topic.exam_value || 0) * 100)

  return (
    <div className="bg-white border border-gray-200 rounded-lg p-4 shadow-sm hover:shadow transition-shadow">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 mb-2">
        <h4 className="font-medium text-gray-900 text-base">{topic.topic_name}</h4>
        <div className="flex items-center gap-1.5 flex-wrap">
          {/* Source badges */}
          <span className={`text-xs px-2 py-0.5 rounded font-medium ${topic.has_notes ? 'bg-blue-100 text-blue-700' : 'bg-gray-100 text-gray-400'}`}>
            Notes {topic.has_notes ? '✓' : '—'}
          </span>
          <span className={`text-xs px-2 py-0.5 rounded font-medium ${topic.has_textbook ? 'bg-indigo-100 text-indigo-700' : 'bg-gray-100 text-gray-400'}`}>
            Textbook {topic.has_textbook ? '✓' : '—'}
          </span>
          <span className={`text-xs px-2 py-0.5 rounded font-medium ${topic.has_pyq ? 'bg-purple-100 text-purple-700' : 'bg-gray-100 text-gray-400'}`}>
            PYQ {topic.has_pyq ? '✓' : '—'}
          </span>

          {topic.chunk_count === 0 && (
            <span className="text-xs px-2 py-0.5 rounded font-medium bg-amber-100 text-amber-800">
              No material found
            </span>
          )}
        </div>
      </div>

      {/* Exam stats & progress bar */}
      <div className="my-3">
        <div className="flex justify-between text-xs text-gray-500 mb-1">
          <span>
            PYQ: <strong className="text-gray-800">{topic.pyq_total_marks} marks</strong> • {topic.pyq_frequency} papers
          </span>
          <span>Exam Value: {examPercent}%</span>
        </div>
        <div className="w-full bg-gray-100 rounded-full h-2 overflow-hidden">
          <div
            className="bg-blue-600 h-2 rounded-full transition-all duration-300"
            style={{ width: `${examPercent}%` }}
          />
        </div>
      </div>

      {/* Aliases toggle */}
      {topic.search_keywords && topic.search_keywords.length > 0 && (
        <div className="mt-2 text-xs">
          <button
            type="button"
            onClick={() => setShowAliases(!showAliases)}
            className="text-gray-500 hover:text-gray-800 underline"
          >
            {showAliases ? 'Hide search aliases' : `Show ${topic.search_keywords.length} aliases`}
          </button>
          {showAliases && (
            <div className="mt-1 flex flex-wrap gap-1">
              {topic.search_keywords.map((kw, i) => (
                <span key={i} className="bg-gray-100 text-gray-700 px-2 py-0.5 rounded text-[11px]">
                  {kw}
                </span>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Action link */}
      <div className="mt-4 flex justify-end">
        <Link
          to={`/topics/${topic.id}`}
          className="inline-flex items-center text-xs font-medium text-blue-600 hover:text-blue-800"
        >
          View source chunks ({topic.chunk_count}) &rarr;
        </Link>
      </div>
    </div>
  )
}

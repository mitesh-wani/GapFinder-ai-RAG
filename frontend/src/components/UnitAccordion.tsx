import React, { useState } from 'react'
import TopicCard, { TopicItem } from './TopicCard'

interface UnitAccordionProps {
  unitName: string
  topics: TopicItem[]
  defaultOpen?: boolean
}

export default function UnitAccordion({ unitName, topics, defaultOpen = true }: UnitAccordionProps) {
  const [isOpen, setIsOpen] = useState(defaultOpen)
  const totalChunks = topics.reduce((acc, t) => acc + (t.chunk_count || 0), 0)
  const totalMarks = topics.reduce((acc, t) => acc + (t.pyq_total_marks || 0), 0)

  return (
    <div className="border border-gray-200 rounded-lg bg-white overflow-hidden shadow-sm mb-4">
      <button
        type="button"
        onClick={() => setIsOpen(!isOpen)}
        className="w-full px-5 py-4 flex items-center justify-between bg-gray-50 hover:bg-gray-100 transition-colors text-left"
      >
        <div>
          <h3 className="font-semibold text-gray-900 text-base">{unitName}</h3>
          <div className="text-xs text-gray-500 mt-1 flex gap-3">
            <span>{topics.length} topics</span>
            <span>•</span>
            <span>{totalChunks} source chunks</span>
            <span>•</span>
            <span>{totalMarks} PYQ marks</span>
          </div>
        </div>
        <div className="text-gray-400 font-bold text-lg">
          {isOpen ? '−' : '+'}
        </div>
      </button>

      {isOpen && (
        <div className="p-4 space-y-3 bg-white">
          {topics.map((t) => (
            <TopicCard key={t.id} topic={t} />
          ))}
        </div>
      )}
    </div>
  )
}

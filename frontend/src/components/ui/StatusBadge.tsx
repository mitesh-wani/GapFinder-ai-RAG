import React from 'react'

export type MasteryStatus = 'WEAK' | 'SHAKY' | 'MASTERED' | 'UNTESTED'

interface Props {
  status: MasteryStatus | string
  className?: string
}

export function StatusBadge({ status, className = '' }: Props) {
  switch (status) {
    case 'WEAK':
      return <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-red-100 text-red-800 border border-red-200 ${className}`}>Weak</span>
    case 'SHAKY':
      return <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-amber-100 text-amber-800 border border-amber-200 ${className}`}>Medium</span>
    case 'MASTERED':
      return <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-green-100 text-green-800 border border-green-200 ${className}`}>Strong</span>
    case 'UNTESTED':
    default:
      return <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-slate-100 text-slate-600 border border-slate-200 ${className}`}>Not tested</span>
  }
}

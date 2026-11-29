import React from 'react'

interface Props {
  score: number // 0 to 100
  size?: number
}

export function ReadinessRing({ score, size = 160 }: Props) {
  const strokeWidth = 14
  const radius = (size - strokeWidth) / 2
  const circumference = 2 * Math.PI * radius
  const strokeDashoffset = circumference - (Math.min(100, Math.max(0, score)) / 100) * circumference

  let color = '#ef4444' // red < 40
  if (score >= 70) color = '#22c55e' // green
  else if (score >= 40) color = '#f59e0b' // amber

  return (
    <div className="relative inline-flex items-center justify-center">
      <svg width={size} height={size} className="transform -rotate-90">
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          stroke="#e2e8f0"
          strokeWidth={strokeWidth}
          fill="none"
        />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          stroke={color}
          strokeWidth={strokeWidth}
          fill="none"
          strokeDasharray={circumference}
          strokeDashoffset={strokeDashoffset}
          strokeLinecap="round"
          className="transition-all duration-700 ease-out"
        />
      </svg>
      <div className="absolute flex flex-col items-center justify-center text-center">
        <span className="text-3xl font-extrabold text-slate-900">{score}%</span>
        <span className="text-xs font-medium text-slate-500 uppercase tracking-wider">Readiness</span>
      </div>
    </div>
  )
}

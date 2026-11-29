import React from 'react'
import { Link, useLocation } from 'react-router-dom'
import { useAuth } from '../lib/AuthContext'

interface Props {
  subjectId?: string
  subjectName?: string
}

export function Navbar({ subjectId, subjectName }: Props) {
  const location = useLocation()
  const { signOut, session } = useAuth()
  const user = session?.user

  const navLinks = subjectId
    ? [
        { label: 'Topic Map', path: `/subjects/${subjectId}/topics` },
        { label: 'Diagnostic Quiz', path: `/subjects/${subjectId}/quiz` },
        { label: 'Gap Report', path: `/subjects/${subjectId}/gap-report` },
        { label: 'Revision Plan', path: `/subjects/${subjectId}/plan` },
        { label: 'Dashboard', path: `/subjects/${subjectId}/dashboard` },
      ]
    : []

  return (
    <header className="bg-white border-b border-slate-200 sticky top-0 z-40">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex justify-between h-16 items-center">
          <div className="flex items-center gap-6">
            <Link to="/" className="flex items-center gap-2">
              <span className="text-xl font-extrabold bg-gradient-to-r from-indigo-600 to-violet-600 bg-clip-text text-transparent">
                GapFinder AI
              </span>
            </Link>

            {subjectName && (
              <span className="hidden sm:inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-indigo-50 text-indigo-700 border border-indigo-100">
                {subjectName}
              </span>
            )}

            {subjectId && (
              <nav className="hidden md:flex space-x-1">
                {navLinks.map((item) => {
                  const isActive = location.pathname.startsWith(item.path)
                  return (
                    <Link
                      key={item.path}
                      to={item.path}
                      className={`px-3 py-2 rounded-md text-sm font-medium transition-colors ${
                        isActive
                          ? 'bg-indigo-50 text-indigo-700'
                          : 'text-slate-600 hover:text-slate-900 hover:bg-slate-50'
                      }`}
                    >
                      {item.label}
                    </Link>
                  )
                })}
              </nav>
            )}
          </div>

          <div className="flex items-center gap-3">
            <Link
              to="/teacher"
              className="px-2.5 py-1.5 text-xs font-medium text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-md transition-colors"
            >
              Teacher View
            </Link>
            <span className="text-xs text-slate-500 hidden lg:inline">{user?.email}</span>
            <button
              onClick={() => signOut()}
              className="text-xs text-slate-600 hover:text-slate-900 border border-slate-300 px-3 py-1.5 rounded-md hover:bg-slate-50 transition-colors"
            >
              Sign out
            </button>
          </div>
        </div>

        {/* Mobile secondary navigation */}
        {subjectId && (
          <div className="flex md:hidden overflow-x-auto py-2 space-x-1 border-t border-slate-100">
            {navLinks.map((item) => {
              const isActive = location.pathname.startsWith(item.path)
              return (
                <Link
                  key={item.path}
                  to={item.path}
                  className={`px-2.5 py-1 rounded text-xs font-medium whitespace-nowrap ${
                    isActive
                      ? 'bg-indigo-50 text-indigo-700'
                      : 'text-slate-600 hover:bg-slate-50'
                  }`}
                >
                  {item.label}
                </Link>
              )
            })}
          </div>
        )}
      </div>
    </header>
  )
}

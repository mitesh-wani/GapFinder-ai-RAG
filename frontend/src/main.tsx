import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import './index.css'

import Login from './pages/Login'
import Subjects from './pages/Subjects'
import SubjectDetail from './pages/SubjectDetail'
import TopicMap from './pages/TopicMap'
import SourceViewer from './pages/SourceViewer'
import QuizSetup from './pages/QuizSetup'
import QuizRun from './pages/QuizRun'
import QuizResult from './pages/QuizResult'
import GapReport from './pages/GapReport'
import Revise from './pages/Revise'
import Plan from './pages/Plan'
import Dashboard from './pages/Dashboard'
import Teacher from './pages/Teacher'

import { AuthProvider, useAuth } from './lib/AuthContext'

const queryClient = new QueryClient()

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { session, loading } = useAuth()
  if (loading) return <div className="flex items-center justify-center h-screen text-sm text-slate-500">Loading...</div>
  if (!session) return <Navigate to="/login" replace />
  return <>{children}</>
}

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <AuthProvider>
          <Routes>
            <Route path="/login" element={<Login />} />
            <Route path="/" element={<ProtectedRoute><Subjects /></ProtectedRoute>} />
            <Route path="/subjects/:id" element={<ProtectedRoute><SubjectDetail /></ProtectedRoute>} />
            <Route path="/subjects/:id/topics" element={<ProtectedRoute><TopicMap /></ProtectedRoute>} />
            <Route path="/topics/:id" element={<ProtectedRoute><SourceViewer /></ProtectedRoute>} />
            <Route path="/topics/:id/revise" element={<ProtectedRoute><Revise /></ProtectedRoute>} />
            <Route path="/subjects/:id/quiz" element={<ProtectedRoute><QuizSetup /></ProtectedRoute>} />
            <Route path="/quiz/:attemptId" element={<ProtectedRoute><QuizRun /></ProtectedRoute>} />
            <Route path="/quiz/:attemptId/result" element={<ProtectedRoute><QuizResult /></ProtectedRoute>} />
            <Route path="/subjects/:id/gap-report" element={<ProtectedRoute><GapReport /></ProtectedRoute>} />
            <Route path="/subjects/:id/plan" element={<ProtectedRoute><Plan /></ProtectedRoute>} />
            <Route path="/subjects/:id/dashboard" element={<ProtectedRoute><Dashboard /></ProtectedRoute>} />
            <Route path="/teacher" element={<ProtectedRoute><Teacher /></ProtectedRoute>} />
          </Routes>
        </AuthProvider>
      </BrowserRouter>
    </QueryClientProvider>
  </React.StrictMode>,
)

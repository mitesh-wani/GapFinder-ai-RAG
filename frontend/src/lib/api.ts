import { supabase } from './supabase'

const API_BASE = '/api/v1'

/**
 * Make an authenticated API call to the FastAPI backend.
 * Automatically attaches the Supabase JWT.
 */
export async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const { data: { session } } = await supabase.auth.getSession()

  if (!session) {
    throw new Error('Not authenticated')
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${session.access_token}`,
      ...options.headers,
    },
  })

  if (!response.ok) {
    const error = await response.json().catch(() => ({ error: { message: 'Request failed' } }))
    const msg = error.error?.message || error.detail || `HTTP ${response.status}`
    throw new Error(msg)
  }

  return response.json()
}

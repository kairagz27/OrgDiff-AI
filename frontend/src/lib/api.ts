import type { DemoFile, Document, Finding, Job, LLMHealth, Project, ReviewStatus, Side, Snapshot, Snapshots } from '../types'

export class ApiError extends Error { constructor(message: string, public status: number) { super(message); this.name = 'ApiError' } }
export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try { response = await fetch(`/api${path}`, { ...init, headers: { ...(init?.body && !(init.body instanceof FormData) ? { 'Content-Type': 'application/json' } : {}), ...init?.headers } }) }
  catch { throw new ApiError('Нет соединения с backend. Проверьте, что сервер запущен на 127.0.0.1:8000.', 0) }
  if (!response.ok) {
    const body = await response.json().catch(() => ({})) as { detail?: unknown; message?: string }
    const detail = typeof body.detail === 'string' ? body.detail : body.detail ? JSON.stringify(body.detail) : body.message
    throw new ApiError(detail || `Ошибка сервера (${response.status})`, response.status)
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}
const json = (data: unknown) => JSON.stringify(data)
export const api = {
  projects: () => request<Project[]>('/projects'),
  project: (id: string) => request<Project>(`/projects/${id}`),
  createProject: (name: string, description: string) => request<Project>('/projects', { method: 'POST', body: json({ name, description }) }),
  createDemo: () => request<Project>('/projects/demo', { method: 'POST' }),
  deleteProject: (id: string) => request<void>(`/projects/${id}`, { method: 'DELETE' }),
  documents: (id: string) => request<Document[]>(`/projects/${id}/documents`),
  upload: (id: string, side: Side, file: File) => { const form = new FormData(); form.set('side', side); form.set('file', file); return request<Document>(`/projects/${id}/documents`, { method: 'POST', body: form }) },
  deleteDocument: (id: string, documentId: string) => request<void>(`/projects/${id}/documents/${documentId}`, { method: 'DELETE' }),
  snapshots: (id: string) => request<Snapshots>(`/projects/${id}/snapshots`),
  saveSnapshot: (id: string, side: Side, snapshot: Snapshot) => request<Snapshot>(`/projects/${id}/snapshots/${side}`, { method: 'PUT', body: json(snapshot) }),
  extract: (id: string, side: Side) => request<Job>(`/projects/${id}/extract`, { method: 'POST', body: json({ side }) }),
  analyze: (id: string, method: string) => request<Job>(`/projects/${id}/analyze`, { method: 'POST', body: json({ method }) }),
  job: (id: string) => request<Job>(`/jobs/${id}`),
  status: (id: string) => request<Job | null>(`/projects/${id}/analysis-status`),
  findings: (id: string) => request<Finding[]>(`/projects/${id}/findings`),
  review: (id: string, review_status: ReviewStatus, review_note: string) => request<Finding>(`/findings/${id}`, { method: 'PATCH', body: json({ review_status, review_note }) }),
  health: () => request<LLMHealth>('/llm/health'),
  settings: () => request<Record<string, unknown>>('/settings'),
  demoFiles: () => request<DemoFile[]>('/demo/files'),
  exportUrl: (id: string, format: 'json' | 'csv') => `/api/projects/${id}/export?format=${format}`,
}

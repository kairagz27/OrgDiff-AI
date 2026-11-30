import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { api } from '../lib/api'
import type { Finding, Job, Project, Snapshot } from '../types'
import { ProjectWorkspace } from './ProjectWorkspace'

vi.mock('../App', () => ({ navigate: vi.fn() }))
const job: Job = { id: 'job', project_id: 'p1', kind: 'analyze', side: null, method: 'exact', status: 'completed', stage: 'Готово', progress: 100, error: null, created_at: '2026-11-03T10:00:00+05:00', updated_at: '2026-11-03T10:01:00+05:00' }
const project: Project = { id: 'p1', name: 'Тестовый проект', description: '', created_at: job.created_at, updated_at: '2026-11-03T10:00:59+05:00', document_count: 2, finding_count: 0, latest_job: job }
const snapshot: Snapshot = { side: 'before', departments: [], positions: [], responsibilities: [], reporting_relationships: [], coverage: 'partial', extraction_method: 'structured', warnings: [] }
const finding: Finding = { id: 'finding', category: 'INSUFFICIENT_EVIDENCE', title: 'Нужна проверка функции', department: 'Финансы', before: '', after: '', explanation: 'Документы неполные', evidence: [{ block_id: 'block', document_id: 'doc', document_name: 'structure.csv', location: 'row 1', quote: 'Цитата, которой нет в исходном тексте' }], confidence: 'insufficient', risk: 'medium', next_step: 'Уточнить источники', review_status: 'pending', before_responsibility_ids: [], after_responsibility_ids: [], matching_method: 'exact', similarity: null }

beforeEach(() => {
  vi.spyOn(api, 'project').mockResolvedValue(project)
  vi.spyOn(api, 'documents').mockResolvedValue([{ id: 'doc', project_id: 'p1', side: 'before', filename: 'structure.csv', format: 'csv', size_bytes: 20, created_at: '', blocks: [{ id: 'block', document_id: 'doc', document_name: 'structure.csv', location: 'row 1', text: 'Исходный текст документа без этой цитаты' }], warnings: [] }])
  vi.spyOn(api, 'snapshots').mockResolvedValue({ before: snapshot, after: { ...snapshot, side: 'after' } })
  vi.spyOn(api, 'findings').mockResolvedValue([])
  vi.spyOn(api, 'status').mockResolvedValue(job)
})
afterEach(() => vi.restoreAllMocks())
function show(view: 'documents' | 'structure' | 'findings' | 'export') { const client = new QueryClient({ defaultOptions: { queries: { retry: false } } }); render(<QueryClientProvider client={client}><ProjectWorkspace projectId="p1" view={view} /></QueryClientProvider>) }

describe('workspace report integrity', () => {
  it('retries the failed original method rather than the current selector default', async () => {
    vi.mocked(api.status).mockResolvedValue({ ...job, status: 'failed', error: 'Модель временно недоступна' })
    const analyze = vi.spyOn(api, 'analyze').mockResolvedValue({ ...job, status: 'queued', progress: 0 })
    show('findings')
    await userEvent.setup().click(await screen.findByRole('button', { name: 'Повторить задачу' }))
    await waitFor(() => expect(analyze).toHaveBeenCalledWith('p1', 'exact'))
  })
  it('allows exporting a completed report with zero findings', async () => {
    show('export')
    expect(await screen.findByRole('link', { name: 'Скачать JSON' })).toHaveAttribute('href', '/api/projects/p1/export?format=json')
    expect(screen.queryByText('Отчёт ещё не готов')).not.toBeInTheDocument()
  })
  it('does not show a verified badge merely because the cited block exists', async () => {
    vi.mocked(api.findings).mockResolvedValue([finding])
    show('findings')
    const user = userEvent.setup()
    await user.click(await screen.findByRole('button', { name: /Нужна проверка функции/ }))
    await user.click(screen.getByRole('button', { name: 'Открыть источник structure.csv' }))
    expect(screen.getByText('Цитата или реквизиты не совпадают с исходным блоком. Требуется проверка.')).toBeVisible()
    expect(screen.queryByText('Фрагмент найден в документе')).not.toBeInTheDocument()
  })
  it('waits for document and job status data before exposing an empty upload workspace', async () => {
    vi.mocked(api.documents).mockReturnValue(new Promise(() => {}))
    vi.mocked(api.status).mockReturnValue(new Promise(() => {}))
    show('documents')
    expect(await screen.findByText('Загружаем данные проекта…')).toBeVisible()
    expect(screen.queryByText('Выберите или перетащите документы')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Анализировать' })).toBeDisabled()
  })
  it('does not reinterpret a failed structure query as missing organization data', async () => {
    vi.mocked(api.snapshots).mockRejectedValue(new Error('Структура временно недоступна'))
    show('structure')
    expect(await screen.findByRole('alert')).toHaveTextContent('Структура временно недоступна')
    expect(screen.queryByRole('heading', { name: 'Структуры ещё не извлечены' })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Повторить' })).toBeVisible()
  })
})

import { afterEach, describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider, useQuery } from '@tanstack/react-query'
import { api } from '../../lib/api'
import type { Document, Finding, Snapshot } from '../../types'
import { DocumentsPanel } from './DocumentsPanel'

const snapshot: Snapshot = { side: 'before', departments: [{ id: 'd1', name: 'Финансы', description: '', parent_department_id: null, source_references: [] }], positions: [], responsibilities: [], reporting_relationships: [], coverage: 'partial', extraction_method: 'structured', warnings: [] }
const document: Document = { id: 'doc1', project_id: 'p1', side: 'before', filename: 'structure.json', format: 'json', size_bytes: 10, created_at: '', blocks: [], warnings: [] }
const cachedFinding: Finding = { id: 'cached', category: 'INSUFFICIENT_EVIDENCE', title: 'Нужна проверка', department: 'Финансы', before: '', after: '', explanation: 'Неполные документы', evidence: [], confidence: 'insufficient', risk: 'medium', next_step: 'Уточнить источники', review_status: 'pending', before_responsibility_ids: [], after_responsibility_ids: [], matching_method: 'exact', similarity: null }
afterEach(() => vi.restoreAllMocks())

describe('snapshot editor and document invalidation', () => {
  it('retains malformed JSON and an actionable error without crashing or sending it to the API', async () => {
    vi.spyOn(api, 'settings').mockResolvedValue({ max_upload_mb: 15 })
    const save = vi.spyOn(api, 'saveSnapshot')
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    render(<QueryClientProvider client={client}><DocumentsPanel projectId="p1" documents={[]} snapshots={{ before: snapshot, after: null }} busy={false} onJob={vi.fn()} onSource={vi.fn()} /></QueryClientProvider>)
    const user = userEvent.setup()
    await user.click(screen.getByRole('button', { name: 'Проверить' }))
    await user.click(screen.getByRole('button', { name: 'Полная структура JSON' }))
    await user.clear(screen.getByLabelText('OrganizationSnapshot'))
    await user.type(screen.getByLabelText('OrganizationSnapshot'), '{{}')
    await user.click(screen.getByRole('button', { name: 'Полная структура JSON' }))
    expect(screen.getByLabelText('OrganizationSnapshot')).toHaveValue('{}')
    await user.click(screen.getByRole('button', { name: 'Роли и функции' }))
    expect(screen.getByRole('dialog')).toBeVisible()
    expect(screen.getByRole('alert')).toHaveTextContent('Некорректная структура JSON')
    expect(screen.getByLabelText('OrganizationSnapshot')).toHaveValue('{}')
    await user.click(screen.getByRole('button', { name: 'Сохранить структуру' }))
    expect(save).not.toHaveBeenCalled()
  })
  it('refreshes observed findings after deleting an input instead of leaving cached results visible', async () => {
    vi.spyOn(api, 'settings').mockResolvedValue({ max_upload_mb: 15 })
    vi.spyOn(api, 'deleteDocument').mockResolvedValue(undefined)
    vi.spyOn(api, 'findings').mockResolvedValue([])
    const client = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity } } })
    function ResultsCount() { const results = useQuery({ queryKey: ['findings', 'p1'], queryFn: () => api.findings('p1'), initialData: [cachedFinding] }); return <output aria-label="Сохранённые выводы">{results.data.length}</output> }
    render(<QueryClientProvider client={client}><ResultsCount /><DocumentsPanel projectId="p1" documents={[document]} snapshots={{ before: snapshot, after: null }} busy={false} onJob={vi.fn()} onSource={vi.fn()} /></QueryClientProvider>)
    expect(screen.getByLabelText('Сохранённые выводы')).toHaveTextContent('1')
    await userEvent.setup().click(screen.getByRole('button', { name: 'Удалить structure.json' }))
    await screen.findByText('0', { selector: 'output' })
    expect(screen.getByLabelText('Сохранённые выводы')).toHaveTextContent('0')
  })
})

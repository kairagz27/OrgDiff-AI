import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import type { Finding } from '../../types'
import { FindingsPanel } from './FindingsPanel'
const finding: Finding = { id: 'f1', category: 'TRANSFERRED_FUNCTION', title: 'Передача бюджетирования', department: 'Финансы', before: 'Планирование', after: 'Финансы', explanation: 'Функция передана в финансовое подразделение.', evidence: [], confidence: 'tentative', risk: 'medium', next_step: 'Уточнить владельца.', review_status: 'pending', before_responsibility_ids: ['r1'], after_responsibility_ids: ['r2'], matching_method: 'tfidf', similarity: 1 }
function show(findings: Finding[], ready = true) { const client = new QueryClient(); const onAnalyze = vi.fn(); render(<QueryClientProvider client={client}><FindingsPanel projectId="p1" findings={findings} loading={false} onSource={vi.fn()} ready={ready} busy={false} onAnalyze={onAnalyze} /></QueryClientProvider>); return { onAnalyze } }
describe('findings review workspace', () => {
  it('shows a real empty state and dispatches requested analysis', async () => { const user = userEvent.setup(); const { onAnalyze } = show([]); expect(screen.queryByText('Передача бюджетирования')).not.toBeInTheDocument(); await user.click(screen.getByRole('button', { name: /Анализировать изменения/ })); expect(onAnalyze).toHaveBeenCalledOnce() })
  it('filters findings by category and restores results', async () => { const user = userEvent.setup(); show([finding]); expect(screen.getByText(finding.title)).toBeVisible(); await user.selectOptions(screen.getByLabelText('Тип изменения'), 'ADDED_FUNCTION'); expect(screen.getByText('Совпадений не найдено')).toBeVisible(); await user.click(screen.getByRole('button', { name: 'Сбросить фильтры' })); expect(screen.getByText(finding.title)).toBeVisible() })
  it('opens details and honestly reports missing evidence', async () => { const user = userEvent.setup(); show([finding]); await user.click(screen.getByRole('button', { name: /Передача бюджетирования/ })); expect(screen.getByRole('dialog')).toBeVisible(); expect(screen.getByText('Подтверждающие фрагменты не найдены. Требуется ручная проверка.')).toBeVisible(); expect(screen.getByRole('button', { name: 'Подтвердить' })).toBeVisible() })
})

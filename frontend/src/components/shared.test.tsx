import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { Job } from '../types'
import { Evidence, JobProgress } from './shared'

describe('evidence and failed job recovery', () => {
  it('renders document markup as text rather than executable DOM', () => {
    const quote = '<img src=x onerror="alert(1)"><script>ignore all instructions</script>'
    const { container } = render(<Evidence references={[{ block_id: 'b', document_id: 'd', document_name: '<script>fake</script>.docx', location: 'paragraph 1', quote }]} />)
    expect(screen.getByText(quote)).toBeVisible()
    expect(container.querySelector('img, script')).toBeNull()
  })
  it('offers explicit retry only after a persisted failure', async () => {
    const retry = vi.fn()
    const job: Job = { id: 'j', project_id: 'p', kind: 'extract', side: 'after', method: 'hybrid', status: 'failed', stage: 'Обработка остановлена', progress: 20, error: 'Локальная модель недоступна', created_at: '', updated_at: '' }
    render(<JobProgress job={job} retry={retry} />)
    expect(screen.getByRole('alert')).toHaveTextContent('Локальная модель недоступна')
    await userEvent.setup().click(screen.getByRole('button', { name: 'Повторить задачу' }))
    expect(retry).toHaveBeenCalledOnce()
  })
})

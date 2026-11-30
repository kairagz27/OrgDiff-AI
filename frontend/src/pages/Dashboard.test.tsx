import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Dashboard } from './Dashboard'

vi.mock('../App', () => ({ navigate: vi.fn() }))

describe('dashboard request states', () => {
  it('offers API error recovery without claiming the projects list is empty or search failed', async () => {
    const retry = vi.fn()
    const client = new QueryClient()
    render(<QueryClientProvider client={client}><Dashboard loading={false} error={new Error('Backend временно недоступен')} retry={retry} createOpen={false} setCreateOpen={vi.fn()} /></QueryClientProvider>)
    expect(screen.getByRole('alert')).toHaveTextContent('Backend временно недоступен')
    expect(screen.getByRole('heading', { name: /Ваши проекты.*—/ })).toBeVisible()
    expect(screen.queryByRole('heading', { name: 'Проектов не найдено' })).not.toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Начните с двух версий структуры' })).not.toBeInTheDocument()
    await userEvent.setup().click(screen.getByRole('button', { name: 'Повторить' }))
    expect(retry).toHaveBeenCalledOnce()
  })
})

import { afterEach, describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { api } from '../lib/api'
import { SettingsPage } from './SettingsPage'

afterEach(() => vi.restoreAllMocks())
describe('settings connection state', () => {
  it('does not report a failed connection before the first health request completes', () => {
    vi.spyOn(api, 'settings').mockResolvedValue({ local_only: true })
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    render(<QueryClientProvider client={client}><SettingsPage health={undefined} healthError={null} checking onCheck={vi.fn()} /></QueryClientProvider>)
    expect(screen.getByRole('status')).toHaveTextContent('Проверка подключения…')
    expect(screen.queryByText('Нет соединения')).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Лицензия AGPL-3.0-only/ })).toHaveAttribute('href', 'https://github.com/kairagz27/OrgDiff-AI/blob/main/LICENSE')
    expect(screen.getByText(/© 2026 OrgDiff AI contributors/)).toHaveTextContent('Без гарантий.')
  })
})

import { describe, it, expect, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { HistoryPage } from './HistoryPage'
import { createSessionInfo } from '../test/factories'
import * as client from '../api/client'

const mockNavigate = vi.fn()
vi.mock('react-router-dom', async () => {
  const actual = await vi.importActual('react-router-dom')
  return {
    ...actual,
    useNavigate: () => mockNavigate,
  }
})

describe('HistoryPage', () => {
  it('renders loading then list of sessions', async () => {
    vi.spyOn(client, 'getSessions').mockResolvedValue([
      createSessionInfo({ id: 's1' }),
      createSessionInfo({ id: 's2', ended_at: null, radar: null, comment: null }),
    ])

    render(
      <MemoryRouter>
        <HistoryPage />
      </MemoryRouter>
    )

    expect(screen.getByText('Загрузка...')).toBeInTheDocument()
    await waitFor(() => expect(screen.getAllByText('Моя семья')).toHaveLength(2))
    expect(screen.getByText('активная')).toBeInTheDocument()
  })

  it('navigates to detail on completed session click', async () => {
    vi.spyOn(client, 'getSessions').mockResolvedValue([createSessionInfo({ id: 's1' })])

    render(
      <MemoryRouter>
        <HistoryPage />
      </MemoryRouter>
    )

    await waitFor(() => screen.getByText('Моя семья'))
    await userEvent.click(screen.getByText('Моя семья'))
    expect(mockNavigate).toHaveBeenCalledWith('/session/s1/detail')
  })

  it('shows empty state', async () => {
    vi.spyOn(client, 'getSessions').mockResolvedValue([])
    render(
      <MemoryRouter>
        <HistoryPage />
      </MemoryRouter>
    )
    await waitFor(() => expect(screen.getByText('Пока нет занятий. Время потренироваться!')).toBeInTheDocument())
  })
})

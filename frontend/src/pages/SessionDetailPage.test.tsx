import { describe, it, expect, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { SessionDetailPage } from './SessionDetailPage'
import * as client from '../api/client'
import { mockSessionDetail, createSessionInfo } from '../test/factories'

describe('SessionDetailPage', () => {
  it('renders completed session details', async () => {
    vi.spyOn(client, 'getSessionDetail').mockResolvedValue(mockSessionDetail)

    render(
      <MemoryRouter initialEntries={['/session/s1/detail']} >
        <Routes>
          <Route path="/session/:sessionId/detail" element={<SessionDetailPage />} />
        </Routes>
      </MemoryRouter>
    )

    await waitFor(() => expect(screen.getByText('Моя семья')).toBeInTheDocument())
    expect(screen.getByText(/Emma/)).toBeInTheDocument()
    expect(screen.getByText('Общий балл: 65 / 100')).toBeInTheDocument()
    expect(screen.getByText('I have a sister')).toBeInTheDocument()
  })

  it('renders incomplete session without radar', async () => {
    vi.spyOn(client, 'getSessionDetail').mockResolvedValue({
      ...mockSessionDetail,
      session: createSessionInfo({ ended_at: null, radar: null, comment: null }),
    })

    render(
      <MemoryRouter initialEntries={['/session/s1/detail']} >
        <Routes>
          <Route path="/session/:sessionId/detail" element={<SessionDetailPage />} />
        </Routes>
      </MemoryRouter>
    )

    await waitFor(() => expect(screen.getByText('Моя семья')).toBeInTheDocument())
    expect(screen.queryByText('Общий балл:')).not.toBeInTheDocument()
  })

  it('shows error state', async () => {
    vi.spyOn(client, 'getSessionDetail').mockRejectedValue(new Error('Network error'))

    render(
      <MemoryRouter initialEntries={['/session/s1/detail']} >
        <Routes>
          <Route path="/session/:sessionId/detail" element={<SessionDetailPage />} />
        </Routes>
      </MemoryRouter>
    )

    await waitFor(() => expect(screen.getByText('Network error')).toBeInTheDocument())
  })
})

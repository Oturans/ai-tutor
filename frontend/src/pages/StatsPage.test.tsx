import { describe, it, expect, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { StatsPage } from './StatsPage'
import * as client from '../api/client'
import { mockStats } from '../test/factories'

describe('StatsPage', () => {
  it('renders loading then stats summary', async () => {
    vi.spyOn(client, 'getStatsSummary').mockResolvedValue(mockStats)

    render(
      <MemoryRouter>
        <StatsPage />
      </MemoryRouter>
    )

    expect(screen.getByText('Загрузка...')).toBeInTheDocument()
    await waitFor(() => expect(screen.getByText('2')).toBeInTheDocument())
    expect(screen.getByText('занятий')).toBeInTheDocument()
    expect(screen.getByText('4')).toBeInTheDocument()
    expect(screen.getByText('минут практики')).toBeInTheDocument()
    expect(screen.getByText('65')).toBeInTheDocument()
  })

  it('renders empty state', async () => {
    vi.spyOn(client, 'getStatsSummary').mockResolvedValue({
      ...mockStats,
      total_sessions: 0,
      total_minutes: 0,
      avg_overall: null,
      avg_duration_sec: null,
      progress: [],
    })

    render(
      <MemoryRouter>
        <StatsPage />
      </MemoryRouter>
    )

    await waitFor(() => expect(screen.getByText('Нет данных. Начни первое занятие!')).toBeInTheDocument())
  })
})

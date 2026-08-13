import { describe, it, expect, beforeEach } from 'vitest'
import { render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { ResultPage } from './ResultPage'
import { mockEvaluation, mockTopic } from '../test/factories'

function renderWithState(state?: object) {
  return render(
    <MemoryRouter initialEntries={[{ pathname: '/result', state }]} >
      <Routes>
        <Route path="/result" element={<ResultPage />} />
      </Routes>
    </MemoryRouter>
  )
}

describe('ResultPage', () => {
  beforeEach(() => {
    window.sessionStorage.clear()
  })

  it('renders result from location state', () => {
    renderWithState({ result: mockEvaluation, topic: mockTopic })
    expect(screen.getByText('Результаты занятия')).toBeInTheDocument()
    expect(screen.getByText('Good job!')).toBeInTheDocument()
    expect(screen.getByText('65')).toBeInTheDocument()
  })

  it('loads result from sessionStorage fallback when state is missing', () => {
    window.sessionStorage.setItem('ai-tutor-last-result', JSON.stringify(mockEvaluation))
    renderWithState()
    expect(screen.getByText('Результаты занятия')).toBeInTheDocument()
  })

  it('shows not found when no result available', () => {
    renderWithState()
    expect(screen.getByText('Результат не найден')).toBeInTheDocument()
  })
})

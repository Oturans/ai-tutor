import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { ErrorTable } from './ErrorTable'
import type { ErrorItem } from '../types'

const errors: ErrorItem[] = [
  { type: 'grammar', original: 'I has', correction: 'I have', note: 'note 1' },
  { type: 'grammar', original: 'She go', correction: 'She goes', note: 'note 2' },
  { type: 'vocabulary', original: 'big', correction: 'huge', note: 'note 3' },
]

describe('ErrorTable', () => {
  it('renders empty state when no errors', () => {
    render(<ErrorTable errors={[]} />)
    expect(screen.getByText('Ошибок не найдено — отличная работа!')).toBeInTheDocument()
  })

  it('groups errors by type and shows counts', () => {
    render(<ErrorTable errors={errors} />)
    expect(screen.getByText('Ошибки (3)')).toBeInTheDocument()
    expect(screen.getByText('Грамматика')).toBeInTheDocument()
    expect(screen.getByText('Словарь')).toBeInTheDocument()
    expect(screen.getByText('2')).toBeInTheDocument() // grammar count
    expect(screen.getByText('I has')).toBeInTheDocument()
    expect(screen.getByText('I have')).toBeInTheDocument()
  })
})

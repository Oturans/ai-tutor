import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { NewWordsList } from './NewWordsList'
import type { NewWordItem } from '../types'

const words: NewWordItem[] = [
  { word: 'sister', translation: 'сестра' },
  { word: 'brother', translation: 'брат' },
]

describe('NewWordsList', () => {
  it('returns null when there are no words', () => {
    const { container } = render(<NewWordsList words={[]} />)
    expect(container.firstChild).toBeNull()
  })

  it('renders words with translations', () => {
    render(<NewWordsList words={words} />)
    expect(screen.getByText('Новые слова (2)')).toBeInTheDocument()
    expect(screen.getByText('sister')).toBeInTheDocument()
    expect(screen.getByText('сестра')).toBeInTheDocument()
    expect(screen.getByText('brother')).toBeInTheDocument()
    expect(screen.getByText('брат')).toBeInTheDocument()
  })
})

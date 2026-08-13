import { describe, it, expect } from 'vitest'
import { render } from '@testing-library/react'
import { RadarChart } from './RadarChart'

describe('RadarChart', () => {
  it('renders a recharts radar container', () => {
    const { container } = render(<RadarChart scores={{ vocabulary: 60, grammar: 50, fluency: 70, comprehension: 80 }} />)
    expect(container.querySelector('.recharts-responsive-container')).toBeInTheDocument()
  })
})

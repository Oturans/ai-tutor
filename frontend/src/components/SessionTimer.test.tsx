import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { act, render, screen } from '@testing-library/react'
import { SessionTimer } from './SessionTimer'

describe('SessionTimer', () => {
  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('renders elapsed time', () => {
    render(<SessionTimer onWrapUp={() => {}} />)
    expect(screen.getByText('0:00')).toBeInTheDocument()
  })

  it('calls onWrapUp after wrap-up threshold', () => {
    const onWrapUp = vi.fn()
    render(<SessionTimer onWrapUp={onWrapUp} />)
    act(() => {
      vi.advanceTimersByTime(240_000)
    })
    expect(onWrapUp).toHaveBeenCalledTimes(1)
  })

  it('does not call onWrapUp twice when wrapUpTriggered is set', () => {
    const onWrapUp = vi.fn()
    const { rerender } = render(<SessionTimer onWrapUp={onWrapUp} />)
    act(() => {
      vi.advanceTimersByTime(240_000)
    })
    expect(onWrapUp).toHaveBeenCalledTimes(1)
    rerender(<SessionTimer onWrapUp={onWrapUp} wrapUpTriggered />)
    act(() => {
      vi.advanceTimersByTime(60_000)
    })
    expect(onWrapUp).toHaveBeenCalledTimes(1)
  })
})

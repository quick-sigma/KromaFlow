import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import ParticleField from './ParticleField'

describe('ParticleField', () => {
  it('renders a decorative hidden canvas in ambient mode', () => {
    render(<ParticleField />)
    const canvas = screen.getByTestId('particle-field')
    expect(canvas.tagName).toBe('CANVAS')
    expect(canvas).toHaveAttribute('aria-hidden', 'true')
    expect(canvas).toHaveAttribute('data-active', 'false')
  })

  it('marks the canvas active while processing', () => {
    const { rerender } = render(<ParticleField active />)
    expect(screen.getByTestId('particle-field')).toHaveAttribute('data-active', 'true')
    rerender(<ParticleField active={false} />)
    expect(screen.getByTestId('particle-field')).toHaveAttribute('data-active', 'false')
  })
})

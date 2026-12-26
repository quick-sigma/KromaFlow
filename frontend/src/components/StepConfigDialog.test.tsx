import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import i18n from '../i18n'
import StepConfigDialog from './StepConfigDialog'
import type { StepInfo } from '../stores/steps'

const SIZES_STEP: StepInfo = {
  id: 'srcset_dist',
  name: 'SRCSet Distribution',
  description: 'Responsive image sets',
  version: '1.0.0',
  variant: 'distribution',
  config_schema: {
    type: 'object',
    properties: {
      sizes: {
        type: 'array',
        items: { type: 'integer' },
        minItems: 1,
        default: [400, 640],
        title: 'Image Widths',
        description: 'Select the image widths to generate.',
        frontend_type: 'number_list',
        ui_options: { suggested: [320, 400, 640, 1280], min: 16, max: 8192 },
      },
      quality: {
        type: 'integer',
        default: 85,
        minimum: 0,
        maximum: 100,
        title: 'Quality',
        frontend_type: 'slider',
      },
    },
  },
}

beforeEach(async () => {
  await i18n.changeLanguage('en')
})

describe('StepConfigDialog — number_list fields', () => {
  it('renders toggle chips with suggested and selected values', () => {
    render(
      <StepConfigDialog
        step={SIZES_STEP}
        initialConfig={{ sizes: [400, 640], quality: 85 }}
        onSave={vi.fn()}
        onClose={vi.fn()}
      />,
    )
    const group = screen.getByRole('group', { name: 'Image Widths' })
    expect(within(group).getByRole('button', { name: '320px' })).toHaveAttribute('aria-pressed', 'false')
    expect(within(group).getByRole('button', { name: '400px' })).toHaveAttribute('aria-pressed', 'true')
    expect(within(group).getByRole('button', { name: '1280px' })).toBeInTheDocument()
  })

  it('toggles sizes, adds custom values and saves the sorted list', async () => {
    const user = userEvent.setup()
    const onSave = vi.fn()
    render(
      <StepConfigDialog
        step={SIZES_STEP}
        initialConfig={{ sizes: [400, 640], quality: 85 }}
        onSave={onSave}
        onClose={vi.fn()}
      />,
    )
    await user.click(screen.getByRole('button', { name: '320px' }))
    await user.click(screen.getByRole('button', { name: '640px' }))
    const input = screen.getByLabelText('Custom size (px)')
    await user.type(input, '1920{Enter}')
    expect(screen.getByRole('button', { name: '1920px' })).toHaveAttribute('aria-pressed', 'true')

    // Out-of-range values are ignored
    await user.type(input, '9000')
    await user.click(screen.getByRole('button', { name: 'Add' }))
    expect(screen.queryByRole('button', { name: '9000px' })).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Save' }))
    expect(onSave).toHaveBeenCalledWith(
      expect.objectContaining({ sizes: [320, 400, 1920], quality: 85 }),
    )
  })

  it('keeps at least one size selected', async () => {
    const user = userEvent.setup()
    const onSave = vi.fn()
    render(
      <StepConfigDialog
        step={SIZES_STEP}
        initialConfig={{ sizes: [400], quality: 85 }}
        onSave={onSave}
        onClose={vi.fn()}
      />,
    )
    await user.click(screen.getByRole('button', { name: '400px' }))
    await user.click(screen.getByRole('button', { name: 'Save' }))
    expect(onSave).toHaveBeenCalledWith(expect.objectContaining({ sizes: [400] }))
  })
})

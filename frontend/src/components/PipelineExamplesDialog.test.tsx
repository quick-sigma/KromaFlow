import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import i18n from '../i18n'
import PipelineExamplesDialog from './PipelineExamplesDialog'
import type { StepInfo } from '../stores/steps'

const CATALOG: StepInfo[] = [
  { id: 'resize', name: 'Resize', description: '', version: '1.0.0', variant: 'processor', config_schema: {} },
  { id: 'avif_fmt', name: 'AVIF Image Output', description: '', version: '1.0.0', variant: 'output_formatter', config_schema: {} },
  { id: 'crop', name: 'Crop', description: '', version: '1.0.0', variant: 'processor', config_schema: {} },
  { id: 'webp_fmt', name: 'WebP Image Output', description: '', version: '1.0.0', variant: 'output_formatter', config_schema: {} },
]

const EXAMPLES = {
  web_avif: {
    description: 'Resize and export AVIF',
    steps: [
      { step_id: 'resize', config: { preset: '1920x1080', mode: 'fit' } },
      { step_id: 'avif_fmt', config: { quality: 85 } },
    ],
    valid: true,
  },
  square_avatar_webp: {
    description: 'Square avatar',
    steps: [
      { step_id: 'crop', config: { aspect: '1:1' } },
      { step_id: 'webp_fmt', config: { quality: 90 } },
    ],
    valid: true,
  },
  broken: {
    description: 'Broken recipe',
    steps: [],
    valid: false,
    validationError: 'Pipeline inválido',
  },
}

function okResponse(payload: unknown) {
  return { ok: true, json: async () => payload }
}

beforeEach(async () => {
  await i18n.changeLanguage('en')
  vi.stubGlobal(
    'fetch',
    vi.fn().mockResolvedValue(okResponse({ total: 3, examples: EXAMPLES })),
  )
})

afterEach(() => {
  vi.restoreAllMocks()
})

describe('PipelineExamplesDialog', () => {
  it('renders translated recipes, step names and hides invalid ones', async () => {
    render(
      <PipelineExamplesDialog
        catalog={CATALOG}
        hasExistingSteps={false}
        onLoad={vi.fn()}
        onClose={vi.fn()}
      />,
    )
    expect(await screen.findByText('Web AVIF')).toBeInTheDocument()
    expect(screen.getByText('Square avatar WebP')).toBeInTheDocument()
    expect(screen.getByText('Resize')).toBeInTheDocument()
    expect(screen.getAllByText('AVIF Image Output').length).toBeGreaterThan(0)
    expect(screen.getByText('WebP Image Output')).toBeInTheDocument()
    expect(screen.getByText('Pipeline inválido')).toBeInTheDocument()
    expect(screen.getAllByRole('button', { name: 'Load recipe' })).toHaveLength(2)
  })

  it('loads a recipe immediately when the pipeline is empty', async () => {
    const user = userEvent.setup()
    const onLoad = vi.fn()
    render(
      <PipelineExamplesDialog
        catalog={CATALOG}
        hasExistingSteps={false}
        onLoad={onLoad}
        onClose={vi.fn()}
      />,
    )
    await screen.findByText('Web AVIF')
    await user.click(screen.getAllByRole('button', { name: 'Load recipe' })[0])
    expect(onLoad).toHaveBeenCalledWith('web_avif', EXAMPLES.web_avif)
  })

  it('asks for confirmation before replacing an existing pipeline', async () => {
    const user = userEvent.setup()
    const onLoad = vi.fn()
    render(
      <PipelineExamplesDialog
        catalog={CATALOG}
        hasExistingSteps
        onLoad={onLoad}
        onClose={vi.fn()}
      />,
    )
    await screen.findByText('Web AVIF')
    await user.click(screen.getAllByRole('button', { name: 'Load recipe' })[0])
    expect(onLoad).not.toHaveBeenCalled()
    expect(screen.getByText(/replace your current pipeline \(2 steps\)/i)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Replace and load' }))
    expect(onLoad).toHaveBeenCalledWith('web_avif', EXAMPLES.web_avif)
  })

  it('shows an error and recovers on retry', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockRejectedValueOnce(new Error('offline'))
      .mockResolvedValueOnce(okResponse({ total: 3, examples: EXAMPLES }))
    vi.stubGlobal('fetch', fetchMock)
    render(
      <PipelineExamplesDialog
        catalog={CATALOG}
        hasExistingSteps={false}
        onLoad={vi.fn()}
        onClose={vi.fn()}
      />,
    )
    expect(await screen.findByText(/Could not load the recipes/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Retry' }))
    await waitFor(() => expect(screen.getByText('Web AVIF')).toBeInTheDocument())
  })

  it('closes with Escape', async () => {
    const user = userEvent.setup()
    const onClose = vi.fn()
    render(
      <PipelineExamplesDialog
        catalog={CATALOG}
        hasExistingSteps={false}
        onLoad={vi.fn()}
        onClose={onClose}
      />,
    )
    await screen.findByText('Web AVIF')
    await user.keyboard('{Escape}')
    expect(onClose).toHaveBeenCalled()
  })
})

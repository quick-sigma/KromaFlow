/**
 * PipelineExamplesDialog — recién llamadas "Recetas": pipelines de ejemplo
 * validados por el backend que se pueden cargar en el editor con un clic.
 */

import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import type { StepInfo } from '../stores/steps'

const API_BASE = 'http://localhost:55558'

export type PipelineExampleStep = {
  step_id: string
  config?: Record<string, unknown>
}

export type PipelineExample = {
  description: string
  steps: PipelineExampleStep[]
  valid?: boolean
  validationError?: string
}

type PipelineExamplesResponse = {
  total: number
  examples: Record<string, PipelineExample>
}

type PipelineExamplesDialogProps = {
  catalog: StepInfo[]
  hasExistingSteps: boolean
  onLoad: (key: string, example: PipelineExample) => void
  onClose: () => void
}

export default function PipelineExamplesDialog({
  catalog,
  hasExistingSteps,
  onLoad,
  onClose,
}: PipelineExamplesDialogProps) {
  const { t } = useTranslation()
  const [examples, setExamples] = useState<Record<string, PipelineExample> | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [confirmKey, setConfirmKey] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    let active = true
    fetch(`${API_BASE}/api/pipeline-examples`)
      .then((response) => {
        if (!response.ok) throw new Error(`HTTP ${response.status}`)
        return response.json() as Promise<PipelineExamplesResponse>
      })
      .then((data) => {
        if (!active) return
        setExamples(data.examples ?? {})
        setError(null)
      })
      .catch((err: unknown) => {
        if (!active) return
        setExamples(null)
        setError(err instanceof Error ? err.message : 'Unknown error')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [reloadKey])

  useEffect(() => {
    function handleKeyDown(e: KeyboardEvent) {
      if (e.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [onClose])

  function handleBackdropClick(e: React.MouseEvent) {
    if (e.target === e.currentTarget) onClose()
  }

  function stepName(stepId: string): string {
    return catalog.find((s) => s.id === stepId)?.name ?? stepId
  }

  function itemTitle(key: string): string {
    return t(`pipelineExamples.items.${key}.title`, { defaultValue: key })
  }

  function itemDescription(key: string, fallback: string): string {
    return t(`pipelineExamples.items.${key}.description`, { defaultValue: fallback })
  }

  function handleLoad(key: string, example: PipelineExample) {
    if (hasExistingSteps) {
      setConfirmKey(key)
      return
    }
    onLoad(key, example)
  }

  const entries = examples ? Object.entries(examples) : []

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center backdrop-blur-md"
      style={{ backgroundColor: 'rgba(2, 7, 19, 0.72)' }}
      onClick={handleBackdropClick}
      role="dialog"
      aria-modal="true"
      aria-label={t('pipelineExamples.title')}
    >
      <div
        className="w-full max-w-2xl max-h-[85vh] rounded-[3px] pb-panel-strong pb-frame flex flex-col"
        style={{
          backgroundColor: 'var(--bg-elevated)',
          border: '1px solid var(--line-strong)',
          animation: 'configDialogIn 150ms ease-out',
        }}
      >
        {/* ── Header ─────────────────────────────────────────────── */}
        <div
          className="flex items-center justify-between px-5 py-4 border-b"
          style={{ borderColor: 'var(--border-subtle)' }}
        >
          <div className="min-w-0">
            <p className="pb-eyebrow mb-1">{t('pipelineExamples.eyebrow')}</p>
            <h2
              className="text-lg truncate pb-glitch"
              style={{
                color: 'var(--ice)',
                fontFamily: 'var(--font-heading)',
                fontSize: '1.5rem',
                fontWeight: 500,
              }}
            >
              {t('pipelineExamples.title')}
            </h2>
            <p
              className="text-xs mt-1"
              style={{ color: 'var(--text-muted)', fontFamily: 'var(--font-body)' }}
            >
              {t('pipelineExamples.subtitle')}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="transition-colors cursor-pointer ml-3 shrink-0"
            style={{ color: 'var(--text-muted)' }}
            aria-label={t('pipelineExamples.close')}
          >
            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>

        {/* ── Body ───────────────────────────────────────────────── */}
        <div className="flex-1 overflow-y-auto p-5 space-y-3">
          {loading && (
            <p
              className="text-sm text-center py-8"
              style={{ color: 'var(--text-muted)', fontFamily: 'var(--font-body)' }}
            >
              {t('pipelineExamples.loading')}
            </p>
          )}

          {!loading && error && (
            <div
              className="rounded-[3px] p-5 text-center"
              style={{ border: '1px solid var(--border-subtle)', backgroundColor: 'var(--bg-card)' }}
            >
              <p className="text-sm" style={{ color: 'var(--brand-accent)', fontFamily: 'var(--font-body)' }}>
                {t('pipelineExamples.error')}
              </p>
              <p className="text-xs mt-1" style={{ color: 'var(--text-muted)', fontFamily: 'var(--font-ui)' }}>
                {error}
              </p>
              <button
                type="button"
                onClick={() => {
                  setLoading(true)
                  setError(null)
                  setReloadKey((k) => k + 1)
                }}
                className="mt-3 px-3 py-1.5 rounded-[3px] cursor-pointer"
                style={{
                  border: '1px solid var(--brand-primary)',
                  color: 'var(--ice)',
                  fontFamily: 'var(--font-ui)',
                  fontSize: '0.7rem',
                  fontWeight: 600,
                  letterSpacing: '0.08em',
                  textTransform: 'uppercase',
                }}
              >
                {t('pipelineExamples.retry')}
              </button>
            </div>
          )}

          {!loading && !error && entries.length === 0 && (
            <p
              className="text-sm text-center py-8"
              style={{ color: 'var(--text-muted)', fontFamily: 'var(--font-body)' }}
            >
              {t('pipelineExamples.empty')}
            </p>
          )}

          {!loading && !error && entries.map(([key, example]) => {
            const valid = example.valid !== false
            const confirming = confirmKey === key
            return (
              <article
                key={key}
                className="rounded-[3px] p-4"
                style={{
                  backgroundColor: 'var(--bg-card)',
                  border: '1px solid var(--border-subtle)',
                }}
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <h3
                      className="text-base"
                      style={{ color: 'var(--ice)', fontFamily: 'var(--font-heading)' }}
                    >
                      {itemTitle(key)}
                    </h3>
                    <p
                      className="text-xs mt-1"
                      style={{ color: 'var(--text-muted)', fontFamily: 'var(--font-body)' }}
                    >
                      {itemDescription(key, example.description)}
                    </p>
                  </div>
                  <span
                    className="shrink-0 px-2 py-0.5 rounded-[2px] text-[10px] uppercase tracking-wider"
                    style={{
                      color: 'var(--cyan)',
                      border: '1px solid var(--border-subtle)',
                      fontFamily: 'var(--font-ui)',
                    }}
                  >
                    {t('pipelineExamples.steps', { count: example.steps.length })}
                  </span>
                </div>

                <div className="flex flex-wrap gap-1.5 mt-3">
                  {example.steps.map((step, index) => (
                    <span
                      key={`${step.step_id}-${index}`}
                      className="px-2 py-0.5 rounded-[2px] text-[11px]"
                      style={{
                        color: 'var(--mist)',
                        backgroundColor: 'rgba(14, 33, 78, 0.65)',
                        border: '1px solid var(--border-subtle)',
                        fontFamily: 'var(--font-ui)',
                      }}
                    >
                      {stepName(step.step_id)}
                    </span>
                  ))}
                </div>

                {!valid && (
                  <p className="text-xs mt-2" style={{ color: 'var(--brand-accent)', fontFamily: 'var(--font-ui)' }}>
                    {example.validationError || t('pipelineExamples.unavailable')}
                  </p>
                )}

                <div className="flex items-center justify-end gap-2 mt-3">
                  {valid && confirming && (
                    <>
                      <span
                        className="text-xs mr-auto"
                        style={{ color: 'var(--text-muted)', fontFamily: 'var(--font-body)' }}
                      >
                        {t('pipelineExamples.confirmReplace', { count: example.steps.length })}
                      </span>
                      <button
                        type="button"
                        onClick={() => setConfirmKey(null)}
                        className="px-3 py-1.5 rounded-[3px] cursor-pointer"
                        style={{
                          color: 'var(--text-muted)',
                          fontFamily: 'var(--font-ui)',
                          fontSize: '0.68rem',
                          fontWeight: 600,
                          letterSpacing: '0.08em',
                          textTransform: 'uppercase',
                        }}
                      >
                        {t('pipelineExamples.cancel')}
                      </button>
                      <button
                        type="button"
                        onClick={() => onLoad(key, example)}
                        className="px-3 py-1.5 rounded-[3px] cursor-pointer"
                        style={{
                          backgroundColor: 'var(--brand-primary)',
                          color: 'var(--ice)',
                          fontFamily: 'var(--font-ui)',
                          fontSize: '0.68rem',
                          fontWeight: 600,
                          letterSpacing: '0.08em',
                          textTransform: 'uppercase',
                        }}
                      >
                        {t('pipelineExamples.confirmReplaceYes')}
                      </button>
                    </>
                  )}
                  {valid && !confirming && (
                    <button
                      type="button"
                      onClick={() => handleLoad(key, example)}
                      className="px-3 py-1.5 rounded-[3px] cursor-pointer"
                      style={{
                        border: '1px solid var(--brand-primary)',
                        color: 'var(--ice)',
                        fontFamily: 'var(--font-ui)',
                        fontSize: '0.68rem',
                        fontWeight: 600,
                        letterSpacing: '0.08em',
                        textTransform: 'uppercase',
                      }}
                    >
                      {t('pipelineExamples.load')}
                    </button>
                  )}
                </div>
              </article>
            )
          })}
        </div>
      </div>
    </div>
  )
}

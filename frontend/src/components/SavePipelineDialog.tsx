/**
 * SavePipelineDialog — modal that asks for a pipeline name before saving.
 *
 * Cyber-Amethyst themed following the SettingsDialog pattern.
 */

import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'

type SavePipelineDialogProps = {
  /** The current pipeline name (pre-filled, may be empty). */
  currentName: string
  /** Called with the final name when the user confirms. */
  onSave: (name: string) => void
  /** Called when the user dismisses the dialog. */
  onClose: () => void
}

export default function SavePipelineDialog({
  currentName,
  onSave,
  onClose,
}: SavePipelineDialogProps) {
  const { t } = useTranslation()
  const [name, setName] = useState(currentName)
  const inputRef = useRef<HTMLInputElement>(null)

  // Auto-focus the input on mount
  useEffect(() => {
    const id = setTimeout(() => inputRef.current?.focus(), 50)
    return () => clearTimeout(id)
  }, [])

  // Close on Escape
  useEffect(() => {
    function handleKeyDown(e: KeyboardEvent) {
      if (e.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [onClose])

  // Close on backdrop click
  function handleBackdropClick(e: React.MouseEvent) {
    if (e.target === e.currentTarget) onClose()
  }

  // Submit on Enter
  function handleKeyDown(e: React.KeyboardEvent) {
    if (e.key === 'Enter') {
      e.preventDefault()
      onSave(name)
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center backdrop-blur-md"
      style={{ backgroundColor: 'rgba(2, 7, 19, 0.72)' }}
      onClick={handleBackdropClick}
      role="dialog"
      aria-label={t('pipelineEditor.saveDialogTitle')}
    >
      <div
        className="w-full max-w-md rounded-[3px] pb-panel-strong pb-frame"
        style={{
          backgroundColor: 'var(--bg-elevated)',
          border: '1px solid var(--line-strong)',
          animation: 'savePipelineDialogIn 150ms ease-out',
        }}
      >
        {/* ── Header ─────────────────────────────────────────────── */}
        <div
          className="flex items-center justify-between px-5 py-4 border-b"
          style={{ borderColor: 'var(--border-subtle)' }}
        >
          <h2
            className="text-lg truncate pb-glitch"
            style={{
              color: 'var(--ice)',
              fontFamily: 'var(--font-heading)',
              fontSize: '1.5rem',
              fontWeight: 500,
            }}
          >
            {t('pipelineEditor.saveDialogTitle')}
          </h2>
          <button
            type="button"
            onClick={onClose}
            className="transition-colors cursor-pointer ml-3 shrink-0"
            style={{ color: 'var(--text-muted)' }}
            onMouseEnter={(e) => {
              e.currentTarget.style.color = 'var(--text-main)'
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.color = 'var(--text-muted)'
            }}
            aria-label={t('stepConfig.close')}
          >
            <svg
              className="w-5 h-5"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
              strokeWidth={2}
            >
              <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>

        {/* ── Body ───────────────────────────────────────────────── */}
        <div className="p-5">
          <label className="block">
            <span
              className="text-sm block mb-2"
              style={{
                color: 'var(--text-main)',
                fontFamily: 'var(--font-body)',
              }}
            >
              {t('pipelineEditor.saveDialogNameLabel')}
            </span>
            <input
              ref={inputRef}
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder={t('pipelineEditor.saveDialogPlaceholder')}
              className="w-full rounded-[3px] px-3 py-2 text-sm outline-none"
              style={{
                backgroundColor: 'var(--bg-card)',
                border: '1px solid var(--border-subtle)',
                color: 'var(--text-main)',
                fontFamily: 'var(--font-ui)',
              }}
              aria-label={t('pipelineEditor.saveDialogNameLabel')}
              autoComplete="off"
              spellCheck={false}
            />
          </label>
        </div>

        {/* ── Footer ─────────────────────────────────────────────── */}
        <div
          className="flex justify-end gap-2 px-5 py-4 border-t"
          style={{ borderColor: 'var(--border-subtle)' }}
        >
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 rounded-[3px] transition cursor-pointer"
            style={{
              color: 'var(--text-muted)',
              fontFamily: 'var(--font-ui)',
              fontWeight: 700,
              fontSize: '0.8rem',
            }}
            onMouseEnter={(e) => {
              e.currentTarget.style.color = 'var(--text-main)'
              e.currentTarget.style.backgroundColor = 'var(--bg-card)'
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.color = 'var(--text-muted)'
              e.currentTarget.style.backgroundColor = 'transparent'
            }}
          >
            {t('stepConfig.cancel')}
          </button>
          <button
            type="button"
            onClick={() => onSave(name)}
            className="px-4 py-2 rounded-[3px] text-white transition cursor-pointer"
            style={{
              backgroundColor: 'var(--brand-primary)',
              fontFamily: 'var(--font-ui)',
              fontWeight: 700,
              fontSize: '0.8rem',
            }}
            onMouseEnter={(e) => {
              e.currentTarget.style.filter = 'brightness(1.15)'
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.filter = 'none'
            }}
          >
            {t('pipelineEditor.save')}
          </button>
        </div>
      </div>

      <style>{`
        @keyframes savePipelineDialogIn {
          from { opacity: 0; transform: scale(0.96) translateY(-8px); }
          to   { opacity: 1; transform: scale(1) translateY(0); }
        }
      `}</style>
    </div>
  )
}

import { useState, useEffect } from 'react'
import { useTranslation } from 'react-i18next'
import FileInput from './components/FileInput'
import MiniatureList from './components/MiniatureList'
import Navbar from './components/Navbar'
import PipelineEditor from './components/PipelineEditor'
import SettingsDialog from './components/SettingsDialog'
import ParticleField from './components/ParticleField'
import BrandMark from './components/BrandMark'
import { useImagesStore } from './stores/images'
import { usePipelineStore } from './stores/pipeline'
import { useQueueStore } from './stores/processing-queue'
import { useSettingsStore } from './stores/settings'
import { syncEngine } from './stores/sync-engine'

/**
 * Hydration gate — waits for all Zustand persist stores to rehydrate
 * and for image blobs to be reconstructed before rendering the main UI.
 */
function useHydrationGate() {
  const [ready, setReady] = useState(false)

  useEffect(() => {
    let cancelled = false

    async function init() {
      await syncEngine.ready()

      await Promise.all([
        usePipelineStore.persist.rehydrate(),
        useImagesStore.persist.rehydrate(),
      ])

      if (cancelled) return

      await useImagesStore.getState().hydrateBlobs()

      if (!cancelled) {
        setReady(true)
      }
    }

    init()

    return () => {
      cancelled = true
    }
  }, [])

  return ready
}

function LoadingScreen() {
  const { t } = useTranslation()
  return (
    <div
      className="min-h-screen flex flex-col items-center justify-center text-white relative overflow-hidden"
      style={{ backgroundColor: 'transparent' }}
    >
      <ParticleField active />
      <div className="relative z-10 flex flex-col items-center">
        <div
          className="relative w-20 h-20 rounded-full flex items-center justify-center mb-6"
          style={{
            border: '1px solid var(--line-strong)',
            background:
              'radial-gradient(70% 70% at 50% 35%, rgba(126, 227, 255, 0.16) 0%, rgba(4, 11, 29, 0.7) 72%)',
            boxShadow: '0 0 50px -18px rgba(126, 227, 255, 0.8)',
          }}
        >
          <BrandMark className="w-12 h-12 text-[var(--ice)] pb-spin-slow" />
          <div
            className="absolute inset-[-7px] rounded-full border-2 animate-spin"
            style={{ borderColor: 'var(--brand-primary)', borderTopColor: 'transparent' }}
            role="status"
          />
        </div>
        <p
          className="pb-eyebrow mb-2"
          style={{ color: 'var(--cyan)', letterSpacing: '0.2em' }}
        >
          {t('chrome.loadingTitle')}
        </p>
        <p
          style={{
            color: 'var(--mist)',
            fontFamily: 'var(--font-heading)',
            fontSize: '1.5rem',
            fontStyle: 'italic',
          }}
        >
          {t('chrome.loadingSubtitle')}
        </p>
      </div>
    </div>
  )
}

function App() {
  const ready = useHydrationGate()
  const { t } = useTranslation()
  const addImages = useImagesStore((state) => state.addImages)
  const [isSettingsOpen, setSettingsOpen] = useState(false)

  const connectWebSocket = useQueueStore((state) => state.connectWebSocket)
  const disconnectWebSocket = useQueueStore((state) => state.disconnectWebSocket)
  const stats = useQueueStore((state) => state.stats)
  const globalProgress = useQueueStore((state) => state.globalProgress)
  const entries = useQueueStore((state) => state.entries)
  const clearFinished = useQueueStore((state) => state.clearFinished)

  useEffect(() => {
    if (ready) {
      connectWebSocket()
    }
    return () => {
      disconnectWebSocket()
    }
  }, [ready, connectWebSocket, disconnectWebSocket])

  const syncToBackend = useSettingsStore((s) => s.syncToBackend)
  const checkBackendStatus = useSettingsStore((s) => s.checkBackendStatus)
  useEffect(() => {
    if (ready) {
      syncToBackend()
    } else {
      checkBackendStatus()
    }
  }, [ready, syncToBackend, checkBackendStatus])

  function handleFileChange(event: React.ChangeEvent<HTMLInputElement>) {
    const files = event.target.files
    if (!files?.length) return
    addImages(Array.from(files))
    event.target.value = ''
  }

  if (!ready) {
    return <LoadingScreen />
  }

  const entryValues = Object.values(entries)
  const totalJobs = entryValues.length
  const completedJobs = entryValues.filter(
    (e) => e.status === 'completed' || e.status === 'failed',
  ).length
  const finishedJobs = entryValues.filter(
    (e) => e.status === 'completed' || e.status === 'failed',
  ).length
  const hasActiveJobs = entryValues.some(
    (e) => e.status === 'enqueued' || e.status === 'processing',
  )

  return (
    <div
      className={`h-screen flex flex-col text-white relative overflow-hidden ${
        hasActiveJobs ? 'pb-processing-active pb-processing-scan' : ''
      }`}
      style={{ backgroundColor: 'transparent' }}
    >
      {/* ── Cielo de partículas: ambiente en reposo, flujos en procesamiento ── */}
      <ParticleField active={hasActiveJobs} />

      <div className="relative z-10 flex flex-col h-full min-h-0">
        <Navbar onOpenSettings={() => setSettingsOpen(true)} />

        <div className="flex flex-1 min-h-0 relative">
          <PipelineEditor />

          {/* ── Área de imágenes + barra de procesamiento ───────────── */}
          <div className="flex-1 flex flex-col min-h-0 relative">
            <div
              className="absolute inset-0 pb-grid pointer-events-none"
              style={{ opacity: 0.55 }}
              aria-hidden="true"
            />

            <div className="flex-1 flex flex-col gap-6 p-6 overflow-y-auto relative z-10">
              <FileInput onChange={handleFileChange} />
              <MiniatureList />
            </div>

            {/* ── Barra global de procesamiento ─────────────────────── */}
            {totalJobs > 0 && (
              <div className="sticky bottom-0 px-6 py-3.5 pb-processing-dock z-20">
                <div className="flex items-center gap-4">
                  <div className="flex items-center gap-3 shrink-0">
                    <div className="relative w-9 h-9 flex items-center justify-center shrink-0">
                      <span
                        className="absolute inset-0 rounded-full"
                        style={{ border: '1px solid var(--line-strong)' }}
                        aria-hidden="true"
                      />
                      <BrandMark className="w-5 h-5 text-[var(--ice)] pb-spin-slow" />
                    </div>
                    <div className="flex flex-col leading-tight">
                      <span
                        style={{
                          fontFamily: 'var(--font-ui)',
                          fontSize: '8.5px',
                          fontWeight: 500,
                          letterSpacing: '0.18em',
                          textTransform: 'uppercase',
                          color: 'var(--faint)',
                        }}
                      >
                        {t('queue.globalProgress')}
                      </span>
                      <span
                        style={{
                          fontFamily: 'var(--font-heading)',
                          fontSize: '1.08rem',
                          fontStyle: 'italic',
                          color: 'var(--ice)',
                        }}
                      >
                        {t('queue.working')}
                      </span>
                    </div>
                  </div>

                  <div className="flex-1 relative">
                    <div className="pb-progress-track rounded-full h-3">
                      <div
                        className="pb-progress-fill rounded-full"
                        style={{ width: `${globalProgress}%` }}
                      />
                      <div className="pb-progress-sparks rounded-full" />
                    </div>
                  </div>

                  <span
                    className="text-xs whitespace-nowrap shrink-0 tabular-nums"
                    style={{
                      color: 'var(--ice)',
                      fontFamily: 'var(--font-ui)',
                      fontWeight: 600,
                      letterSpacing: '0.08em',
                    }}
                  >
                    <span style={{ color: 'var(--cyan)' }}>{completedJobs}</span>
                    <span style={{ color: 'var(--faint)' }}>/{totalJobs}</span>
                    {stats.totalFailed > 0 && (
                      <span className="ml-2" style={{ color: 'var(--brand-accent)' }}>
                        ({stats.totalFailed} {t('queue.failed').toLowerCase()})
                      </span>
                    )}
                  </span>

                  {finishedJobs > 0 && (
                    <button
                      type="button"
                      onClick={() => { void clearFinished() }}
                      className="px-3 py-1.5 rounded-[3px] transition-colors cursor-pointer whitespace-nowrap shrink-0"
                      style={{
                        color: 'var(--ice)',
                        border: '1px solid var(--line-strong)',
                        backgroundColor: 'transparent',
                        fontFamily: 'var(--font-ui)',
                        fontWeight: 600,
                        fontSize: '0.66rem',
                        letterSpacing: '0.08em',
                        textTransform: 'uppercase',
                      }}
                      onMouseEnter={(e) => {
                        e.currentTarget.style.borderColor = 'var(--cyan)'
                      }}
                      onMouseLeave={(e) => {
                        e.currentTarget.style.borderColor = 'var(--line-strong)'
                      }}
                    >
                      {t('queue.clearFinished')}
                    </button>
                  )}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>

      {isSettingsOpen && (
        <SettingsDialog onClose={() => setSettingsOpen(false)} />
      )}
    </div>
  )
}

export default App

import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { useQueueStore, type QueueEntry } from './processing-queue'

function makeEntry(overrides: Partial<QueueEntry> = {}): QueueEntry {
  return {
    imageId: 'img1',
    jobId: 'job-1',
    status: 'enqueued',
    progress: 0,
    error: null,
    resultId: null,
    resultName: null,
    ...overrides,
  }
}

beforeEach(() => {
  useQueueStore.setState({
    entries: {},
    stats: {
      totalEnqueued: 0,
      totalCompleted: 0,
      totalFailed: 0,
      pendingCount: 0,
      currentJobId: null,
    },
    connected: false,
    globalProgress: 0,
  })
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('processing-queue cancel and clear', () => {
  it('cancelEntry calls DELETE and removes the enqueued entry', async () => {
    useQueueStore.setState({ entries: { img1: makeEntry() } })
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ cancelled: true }),
    })
    vi.stubGlobal('fetch', fetchMock)

    await useQueueStore.getState().cancelEntry('img1')

    expect(fetchMock).toHaveBeenCalledWith(
      'http://localhost:55558/api/queue/jobs/job-1',
      { method: 'DELETE' },
    )
    expect(useQueueStore.getState().entries).toEqual({})
  })

  it('cancelEntry ignores non-enqueued entries and entries without jobId', async () => {
    useQueueStore.setState({
      entries: {
        a: makeEntry({ imageId: 'a', status: 'processing', jobId: 'job-a' }),
        b: makeEntry({ imageId: 'b', jobId: null }),
      },
    })
    const fetchMock = vi.fn()
    vi.stubGlobal('fetch', fetchMock)

    await useQueueStore.getState().cancelEntry('a')
    await useQueueStore.getState().cancelEntry('b')

    expect(fetchMock).not.toHaveBeenCalled()
    expect(Object.keys(useQueueStore.getState().entries)).toEqual(['a', 'b'])
  })

  it('cancelEntry keeps the entry when the server rejects the cancel', async () => {
    useQueueStore.setState({ entries: { img1: makeEntry() } })
    const fetchMock = vi.fn().mockResolvedValue({ ok: false, status: 409 })
    vi.stubGlobal('fetch', fetchMock)
    const errorSpy = vi.spyOn(console, 'error').mockImplementation(() => {})

    await useQueueStore.getState().cancelEntry('img1')

    expect(useQueueStore.getState().entries.img1?.status).toBe('enqueued')
    expect(errorSpy).toHaveBeenCalled()
  })

  it('clearFinished POSTs clear and removes only finished entries', async () => {
    useQueueStore.setState({
      entries: {
        done: makeEntry({ imageId: 'done', jobId: 'j1', status: 'completed', progress: 100 }),
        bad: makeEntry({ imageId: 'bad', jobId: 'j2', status: 'failed', progress: 100 }),
        wait: makeEntry({ imageId: 'wait', jobId: 'j3', status: 'enqueued', progress: 0 }),
        busy: makeEntry({ imageId: 'busy', jobId: 'j4', status: 'processing', progress: 50 }),
      },
    })
    const stats = {
      totalEnqueued: 4,
      totalCompleted: 1,
      totalFailed: 1,
      pendingCount: 1,
      currentJobId: 'j4',
    }
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ cleared: 2, stats }),
    })
    vi.stubGlobal('fetch', fetchMock)

    await useQueueStore.getState().clearFinished()

    expect(fetchMock).toHaveBeenCalledWith(
      'http://localhost:55558/api/queue/clear',
      { method: 'POST' },
    )
    const state = useQueueStore.getState()
    expect(Object.keys(state.entries).sort()).toEqual(['busy', 'wait'])
    expect(state.stats.pendingCount).toBe(1)
    expect(state.globalProgress).toBe(25)
  })
})

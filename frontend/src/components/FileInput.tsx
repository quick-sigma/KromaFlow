import { useRef, useState, useEffect, type ComponentProps } from 'react'
import { useTranslation } from 'react-i18next'
import { HiUpload } from 'react-icons/hi'
import BrandMark from './BrandMark'

const IMAGE_ACCEPT = [
  'image/png',
  'image/jpeg',
  'image/gif',
  'image/webp',
  'image/avif',
  'image/bmp',
  'image/tiff',
  'image/svg+xml',
].join(',')

const IMAGE_MIME_TYPES = new Set(IMAGE_ACCEPT.split(','))

type FileInputProps = {
  onChange?: (event: React.ChangeEvent<HTMLInputElement>) => void
} & Omit<ComponentProps<'input'>, 'type' | 'accept' | 'multiple' | 'onChange'>

export default function FileInput({ onChange, ...props }: FileInputProps) {
  const { t } = useTranslation()
  const inputRef = useRef<HTMLInputElement>(null)
  const [isDragging, setIsDragging] = useState(false)

  useEffect(() => {
    let dragCounter = 0

    function handleDragEnter(e: Event) {
      const dt = (e as DragEvent).dataTransfer
      if (dt?.types.includes('Files')) {
        dragCounter++
        setIsDragging(true)
      }
    }

    function handleDragOver(e: Event) {
      e.preventDefault()
    }

    function handleDragLeave() {
      dragCounter--
      if (dragCounter <= 0) {
        dragCounter = 0
        setIsDragging(false)
      }
    }

    function handleDrop(e: Event) {
      e.preventDefault()
      dragCounter = 0
      setIsDragging(false)

      const dt = (e as DragEvent).dataTransfer
      if (!dt?.files.length) return

      const imageFiles = Array.from(dt.files).filter((f) =>
        IMAGE_MIME_TYPES.has(f.type),
      )
      if (!imageFiles.length) return

      const nativeInput = inputRef.current
      if (nativeInput) {
        const fileList = {
          length: imageFiles.length,
          item(index: number) {
            return imageFiles[index] ?? null
          },
          [Symbol.iterator]() {
            return imageFiles[Symbol.iterator]()
          },
        } as unknown as FileList
        for (let i = 0; i < imageFiles.length; i++) {
          Object.defineProperty(fileList, i, {
            value: imageFiles[i],
            enumerable: true,
          })
        }
        Object.defineProperty(nativeInput, 'files', {
          value: fileList,
          writable: true,
        })
        nativeInput.dispatchEvent(new Event('change', { bubbles: true }))
      }
    }

    document.addEventListener('dragenter', handleDragEnter)
    document.addEventListener('dragover', handleDragOver)
    document.addEventListener('dragleave', handleDragLeave)
    document.addEventListener('drop', handleDrop)

    return () => {
      document.removeEventListener('dragenter', handleDragEnter)
      document.removeEventListener('dragover', handleDragOver)
      document.removeEventListener('dragleave', handleDragLeave)
      document.removeEventListener('drop', handleDrop)
    }
  }, [])

  function handleChange(e: React.ChangeEvent<HTMLInputElement>) {
    onChange?.(e)
  }

  return (
    <div className="w-full max-w-2xl mx-auto">
      <input
        ref={inputRef}
        type="file"
        accept={IMAGE_ACCEPT}
        multiple
        data-testid="file-input"
        onChange={handleChange}
        className="hidden"
        {...props}
      />

      {/* ── Dropzone: lámina de archivo Pyramidbuilder ───────────── */}
      <div
        onClick={() => inputRef.current?.click()}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault()
            inputRef.current?.click()
          }
        }}
        role="button"
        tabIndex={0}
        data-testid="file-dropzone"
        className="pb-frame pb-dropzone-grid relative w-full rounded-[3px] px-6 py-9 flex flex-col items-center justify-center gap-2 cursor-pointer select-none transition-all duration-300 overflow-hidden"
        style={{
          border: '1px dashed',
          borderColor: isDragging ? 'var(--cyan)' : 'var(--line-strong)',
          backgroundColor: isDragging
            ? 'rgba(126, 227, 255, 0.06)'
            : 'rgba(4, 11, 29, 0.28)',
          boxShadow: isDragging
            ? 'inset 0 0 70px rgba(126, 227, 255, 0.12), 0 0 42px -20px rgba(126, 227, 255, 0.8)'
            : 'inset 0 0 60px rgba(7, 20, 52, 0.55)',
        }}
      >
        <span
          className="pb-eyebrow absolute top-4 left-1/2 -translate-x-1/2 whitespace-nowrap"
          style={{ opacity: 0.8 }}
        >
          {t('fileInput.eyebrow')}
        </span>

        <div
          className="relative mt-3 mb-1 w-14 h-14 rounded-full flex items-center justify-center transition-transform duration-300"
          style={{
            border: '1px solid var(--line-strong)',
            background:
              'radial-gradient(70% 70% at 50% 35%, rgba(126, 227, 255, 0.14) 0%, rgba(4, 11, 29, 0.55) 72%)',
            transform: isDragging ? 'scale(1.06)' : 'scale(1)',
          }}
        >
          <BrandMark className="w-8 h-8 text-[var(--ice)]" />
          <HiUpload
            className="w-4 h-4 absolute -bottom-1 -right-1"
            style={{
              color: isDragging ? 'var(--brand-accent)' : 'var(--cyan)',
              filter: 'drop-shadow(0 0 6px rgba(126, 227, 255, 0.55))',
            }}
          />
        </div>

        <p
          className="pb-glitch"
          style={{
            color: 'var(--ice)',
            fontFamily: 'var(--font-heading)',
            fontSize: '1.9rem',
            fontWeight: 500,
            lineHeight: 1.05,
            letterSpacing: '-0.01em',
          }}
        >
          {t('fileInput.loadOrDrag')}
        </p>
        <p
          style={{
            color: 'var(--faint)',
            fontFamily: 'var(--font-ui)',
            fontSize: '9.5px',
            fontWeight: 500,
            letterSpacing: '0.16em',
            textTransform: 'uppercase',
          }}
        >
          {t('fileInput.supportedFormats')}
        </p>
      </div>

      {/* ── Full-screen drag overlay ─────────────────────────────── */}
      {isDragging && (
        <div
          data-testid="drop-overlay"
          className="fixed inset-0 z-50 flex items-center justify-center backdrop-blur-md"
          style={{
            background:
              'radial-gradient(75% 70% at 50% 45%, rgba(11, 29, 69, 0.92) 0%, rgba(2, 7, 19, 0.94) 78%)',
          }}
        >
          <div className="flex flex-col items-center gap-4">
            <div
              className="w-20 h-20 rounded-full flex items-center justify-center pb-pulse-soft"
              style={{
                border: '1px solid var(--line-strong)',
                boxShadow: '0 0 60px -18px rgba(126, 227, 255, 0.8)',
              }}
            >
              <BrandMark className="w-12 h-12 text-[var(--ice)]" />
            </div>
            <p
              className="pb-glitch text-center px-4"
              style={{
                color: 'var(--ice)',
                fontFamily: 'var(--font-heading)',
                fontSize: '2.2rem',
                fontWeight: 500,
                lineHeight: 1,
              }}
            >
              {t('fileInput.loadOrDrag')}
            </p>
            <span className="pb-eyebrow" style={{ color: 'var(--cyan)' }}>
              {t('fileInput.dropHint')}
            </span>
          </div>
        </div>
      )}
    </div>
  )
}

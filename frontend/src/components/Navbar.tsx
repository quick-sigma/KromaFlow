import { useTranslation } from 'react-i18next'
import { FiGlobe, FiSettings } from 'react-icons/fi'
import BrandMark from './BrandMark'

type NavbarProps = {
  onOpenSettings: () => void
}

export default function Navbar({ onOpenSettings }: NavbarProps) {
  const { t, i18n } = useTranslation()

  return (
    <>
      <div
        className="w-full shrink-0 select-none"
        style={{
          backgroundColor: '#030918',
          borderBottom: '1px solid var(--line)',
        }}
      >
        <div
          className="w-full px-8 h-7 flex items-center justify-between gap-4"
          style={{
            fontFamily: 'var(--font-ui)',
            fontSize: '9px',
            fontWeight: 500,
            letterSpacing: '0.16em',
            textTransform: 'uppercase',
            color: 'var(--faint)',
          }}
        >
          <span className="inline-flex items-center gap-2 whitespace-nowrap">
            <i
              className="inline-block w-1.5 h-1.5 rounded-full"
              style={{
                backgroundColor: 'var(--cyan)',
                boxShadow: '0 0 8px rgba(126, 227, 255, 0.85)',
              }}
              aria-hidden="true"
            />
            {t('chrome.topbarLeft')}
          </span>
          <span className="hidden md:inline whitespace-nowrap" style={{ color: 'var(--faint)' }}>
            {t('chrome.topbarCenter')}
          </span>
          <span className="whitespace-nowrap" style={{ color: 'var(--faint)' }}>
            {t('chrome.topbarRight')}
          </span>
        </div>
      </div>

      <nav
        className="w-full flex items-center px-8 py-3 shrink-0 select-none relative z-20"
        style={{
          backgroundColor: 'rgba(4, 11, 29, 0.68)',
          backdropFilter: 'blur(18px) saturate(130%)',
          WebkitBackdropFilter: 'blur(18px) saturate(130%)',
          borderBottom: '1px solid var(--line)',
        }}
      >
        {/* ── Espaciador que alinea con el ancho del PipelineEditor ─── */}
        <div className="w-80 shrink-0" aria-hidden="true" />

        {/* ── Marca centrada y controles a la derecha ────────────────── */}
        <div className="flex-1 flex items-center justify-center relative">
          <div className="flex items-center gap-3.5">
            <div
              className="relative w-11 h-11 rounded-full flex items-center justify-center shrink-0"
              style={{
                border: '1px solid var(--line-strong)',
                background:
                  'radial-gradient(70% 70% at 50% 35%, rgba(126, 227, 255, 0.14) 0%, rgba(4, 11, 29, 0.6) 70%)',
                boxShadow: '0 0 26px -12px rgba(126, 227, 255, 0.75)',
              }}
            >
              <BrandMark className="w-8 h-8 text-[var(--ice)] pb-glitch" />
            </div>
            <div className="flex flex-col leading-none">
              <span
                style={{
                  fontFamily: 'var(--font-ui)',
                  fontSize: '7.5px',
                  fontWeight: 500,
                  letterSpacing: '0.22em',
                  textTransform: 'uppercase',
                  color: 'var(--faint)',
                }}
              >
                {t('chrome.brandEyebrow')}
              </span>
              <span
                className="mt-1.5 pb-glitch"
                style={{
                  fontFamily: 'var(--font-heading)',
                  fontSize: '1.9rem',
                  fontWeight: 500,
                  lineHeight: 0.86,
                  letterSpacing: '-0.015em',
                  color: 'var(--ice)',
                }}
              >
                Kroma<em style={{ fontWeight: 400, color: '#d6e5ff' }}>Flow</em>
              </span>
            </div>
          </div>

          <div className="absolute right-0 flex items-center gap-1">
            <button
              type="button"
              onClick={() =>
                i18n.changeLanguage(i18n.language === 'en' ? 'es' : 'en')
              }
              className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-[3px] transition-colors cursor-pointer"
              style={{
                color: 'var(--mist)',
                fontFamily: 'var(--font-ui)',
                fontSize: '10px',
                fontWeight: 500,
                letterSpacing: '0.12em',
                textTransform: 'uppercase',
                border: '1px solid transparent',
              }}
              onMouseEnter={(e) => {
                e.currentTarget.style.color = 'var(--cyan)'
                e.currentTarget.style.borderColor = 'var(--line-strong)'
                e.currentTarget.style.backgroundColor = 'rgba(126, 227, 255, 0.06)'
              }}
              onMouseLeave={(e) => {
                e.currentTarget.style.color = 'var(--mist)'
                e.currentTarget.style.borderColor = 'transparent'
                e.currentTarget.style.backgroundColor = 'transparent'
              }}
              aria-label="Switch language"
            >
              <FiGlobe className="w-3.5 h-3.5" />
              <span>{i18n.language === 'en' ? 'EN' : 'ES'}</span>
            </button>

            <span
              className="w-px h-4 mx-1"
              style={{ backgroundColor: 'var(--line)' }}
              aria-hidden="true"
            />

            <button
              type="button"
              onClick={onOpenSettings}
              className="flex items-center justify-center p-2 rounded-[3px] transition-colors cursor-pointer"
              style={{
                color: 'var(--mist)',
                border: '1px solid transparent',
              }}
              onMouseEnter={(e) => {
                e.currentTarget.style.color = 'var(--cyan)'
                e.currentTarget.style.borderColor = 'var(--line-strong)'
                e.currentTarget.style.backgroundColor = 'rgba(126, 227, 255, 0.06)'
              }}
              onMouseLeave={(e) => {
                e.currentTarget.style.color = 'var(--mist)'
                e.currentTarget.style.borderColor = 'transparent'
                e.currentTarget.style.backgroundColor = 'transparent'
              }}
              aria-label="Settings"
            >
              <FiSettings className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      </nav>
    </>
  )
}

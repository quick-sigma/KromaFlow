type BrandMarkProps = {
  className?: string
}

/** Sello geométrico de Pyramidbuilder: pirámide, eje y pulso KromaFlow. */
export default function BrandMark({ className = '' }: BrandMarkProps) {
  return (
    <svg
      viewBox="0 0 48 48"
      className={className}
      aria-hidden="true"
      focusable="false"
      fill="none"
    >
      <path
        d="M24 4.5 L44.2 41.2 H3.8 Z"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinejoin="round"
      />
      <path
        d="M24 4.5 V41.2 M12 27.2 H36"
        stroke="currentColor"
        strokeWidth="0.8"
        opacity="0.55"
      />
      <path
        d="M16.6 41.2 L24 28.6 L31.4 41.2"
        stroke="var(--cyan, #7ee3ff)"
        strokeWidth="1.15"
        opacity="0.9"
        strokeLinejoin="round"
      />
      <path
        d="M20.6 34.4 L24 29.7 L27.4 34.4"
        stroke="var(--pink, #ff6ba6)"
        strokeWidth="1.05"
        opacity="0.85"
        strokeLinejoin="round"
      />
      <circle cx="24" cy="4.5" r="1.8" fill="currentColor" />
      <circle cx="24" cy="28.6" r="1.15" fill="var(--pink, #ff6ba6)" />
      <path
        d="M7.4 17.5 A19 19 0 0 1 15.2 8.1"
        stroke="currentColor"
        strokeWidth="0.75"
        opacity="0.35"
        strokeLinecap="round"
      />
      <path
        d="M40.6 17.5 A19 19 0 0 0 32.8 8.1"
        stroke="currentColor"
        strokeWidth="0.75"
        opacity="0.35"
        strokeLinecap="round"
      />
    </svg>
  )
}

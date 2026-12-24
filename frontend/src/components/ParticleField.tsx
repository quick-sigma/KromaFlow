import { useEffect, useRef } from 'react'

type ParticleFieldProps = {
  /** Cuando true, las partículas se aceleran y aparecen flujos de datos. */
  active?: boolean
  className?: string
}

type AmbientParticle = {
  x: number
  y: number
  r: number
  alpha: number
  phase: number
  twinkle: number
  vx: number
  vy: number
  color: string
  star: boolean
}

type StreamParticle = {
  x: number
  y: number
  speed: number
  length: number
  thickness: number
  alpha: number
  color: string
  phase: number
  wave: number
}

const PARTICLE_COLORS = ['#edf3ff', '#edf3ff', '#c5d5f1', '#7ee3ff', '#7ee3ff', '#ff6ba6']
const STREAM_COLORS = ['#7ee3ff', '#edf3ff', '#7ee3ff', '#ff6ba6', '#8ab8ff']

function drawStar(ctx: CanvasRenderingContext2D, x: number, y: number, r: number) {
  ctx.beginPath()
  ctx.moveTo(x - r, y)
  ctx.lineTo(x + r, y)
  ctx.moveTo(x, y - r)
  ctx.lineTo(x, y + r)
  ctx.stroke()
}

/**
 * Campo de partículas de Pyramidbuilder.
 *
 * En reposo dibuja un cielo editorial de estrellas/polvo con constelaciones
 * tenues. Mientras hay trabajos en la cola (`active`), la energía sube y
 * aparecen flujos de datos cian/rosa que cruzan el fondo, acompañando la
 * barra de procesamiento. Respeta prefers-reduced-motion y pausa cuando la
 * pestaña está oculta.
 */
export default function ParticleField({ active = false, className = '' }: ParticleFieldProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const activeRef = useRef(active)

  useEffect(() => {
    activeRef.current = active
  }, [active])

  useEffect(() => {
    const canvasMaybe = canvasRef.current
    if (!canvasMaybe) return
    // En pruebas (jsdom) no hay contexto 2D; evitamos ruido y trabajo inútil.
    if (import.meta.env.MODE === 'test') return
    const canvas: HTMLCanvasElement = canvasMaybe

    const ctxMaybe = canvas.getContext('2d')
    if (!ctxMaybe) return
    const ctx: CanvasRenderingContext2D = ctxMaybe

    const reducedMotion =
      typeof window.matchMedia === 'function' &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches

    let width = 0
    let height = 0
    let dpr = 1
    let raf = 0
    let last = performance.now()
    let energy = 0
    let running = true
    let particles: AmbientParticle[] = []
    let streams: StreamParticle[] = []

    function makeParticle(): AmbientParticle {
      const color = PARTICLE_COLORS[Math.floor(Math.random() * PARTICLE_COLORS.length)]
      return {
        x: Math.random() * width,
        y: Math.random() * height,
        r: 0.6 + Math.random() * 1.7,
        alpha: 0.16 + Math.random() * 0.5,
        phase: Math.random() * Math.PI * 2,
        twinkle: 0.4 + Math.random() * 1.5,
        vx: (Math.random() - 0.5) * 7,
        vy: -3 - Math.random() * 9,
        color,
        star: Math.random() < 0.16,
      }
    }

    function makeStream(): StreamParticle {
      return {
        x: Math.random() * (width + 240) - 120,
        y: Math.random() * height,
        speed: 90 + Math.random() * 260,
        length: 18 + Math.random() * 78,
        thickness: 0.8 + Math.random() * 1.4,
        alpha: 0.2 + Math.random() * 0.45,
        color: STREAM_COLORS[Math.floor(Math.random() * STREAM_COLORS.length)],
        phase: Math.random() * Math.PI * 2,
        wave: 0.4 + Math.random() * 1.8,
      }
    }

    function resize() {
      width = window.innerWidth
      height = window.innerHeight
      dpr = Math.min(window.devicePixelRatio || 1, 2)
      canvas.width = Math.round(width * dpr)
      canvas.height = Math.round(height * dpr)
      canvas.style.width = `${width}px`
      canvas.style.height = `${height}px`
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
      const count = Math.min(120, Math.max(38, Math.round((width * height) / 23000)))
      particles = Array.from({ length: count }, makeParticle)
      streams = Array.from({ length: 58 }, makeStream)
    }

    function renderStatic() {
      ctx.clearRect(0, 0, width, height)
      ctx.save()
      ctx.globalCompositeOperation = 'lighter'
      for (const p of particles) {
        ctx.globalAlpha = p.alpha * 0.75
        ctx.fillStyle = p.color
        ctx.beginPath()
        ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2)
        ctx.fill()
      }
      ctx.restore()
    }

    function frame(now: number) {
      if (!running) return
      const dt = Math.min(0.05, (now - last) / 1000 || 0.016)
      last = now
      const t = now / 1000
      const target = activeRef.current ? 1 : 0
      energy += (target - energy) * Math.min(1, dt * 2.4)
      if (energy < 0.002) energy = 0

      ctx.clearRect(0, 0, width, height)
      ctx.save()
      ctx.globalCompositeOperation = 'lighter'

      // Constelaciones entre partículas cercanas
      const linkDistance = 112 + energy * 76
      const linkAlphaBase = 0.035 + energy * 0.085
      ctx.lineWidth = 0.65
      for (let i = 0; i < particles.length; i++) {
        const a = particles[i]
        for (let j = i + 1; j < particles.length; j++) {
          const b = particles[j]
          const dx = a.x - b.x
          const dy = a.y - b.y
          const distSq = dx * dx + dy * dy
          if (distSq > linkDistance * linkDistance) continue
          const dist = Math.sqrt(distSq)
          const alpha = (1 - dist / linkDistance) * linkAlphaBase
          if (alpha <= 0.005) continue
          ctx.globalAlpha = alpha
          ctx.strokeStyle = energy > 0.35 && (i + j) % 5 === 0 ? '#7ee3ff' : '#a9c3f5'
          ctx.beginPath()
          ctx.moveTo(a.x, a.y)
          ctx.lineTo(b.x, b.y)
          ctx.stroke()
        }
      }

      // Polvo / estrellas ambientales
      for (const p of particles) {
        p.x += (p.vx + energy * 16) * dt
        p.y += (p.vy - energy * 6) * dt
        const margin = 24
        if (p.x < -margin) p.x = width + margin
        if (p.x > width + margin) p.x = -margin
        if (p.y < -margin) p.y = height + margin
        if (p.y > height + margin) p.y = -margin

        const twinkle = 0.62 + 0.38 * Math.sin(t * p.twinkle + p.phase)
        ctx.globalAlpha = Math.min(0.95, p.alpha * twinkle + energy * 0.08)
        ctx.fillStyle = p.color
        if (p.star) {
          ctx.strokeStyle = p.color
          ctx.lineWidth = 0.9
          drawStar(ctx, p.x, p.y, p.r * 2.7 + energy * 1.2)
        } else {
          ctx.beginPath()
          ctx.arc(p.x, p.y, p.r + energy * 0.35, 0, Math.PI * 2)
          ctx.fill()
          // halo suave
          ctx.globalAlpha *= 0.22
          ctx.beginPath()
          ctx.arc(p.x, p.y, p.r * 3.2, 0, Math.PI * 2)
          ctx.fill()
        }
      }

      // Flujos de datos cuando hay procesamiento activo
      if (energy > 0.012) {
        for (const s of streams) {
          s.x += s.speed * dt * (0.55 + energy * 0.9)
          s.y += Math.sin(t * s.wave + s.phase) * 5 * dt
          if (s.x - s.length > width + 40) {
            s.x = -80 - Math.random() * 140
            s.y = Math.random() * height
          }
          const gradient = ctx.createLinearGradient(s.x - s.length, s.y, s.x, s.y)
          const alpha = s.alpha * energy
          gradient.addColorStop(0, 'rgba(4, 11, 29, 0)')
          gradient.addColorStop(0.75, s.color)
          gradient.addColorStop(1, '#edf3ff')
          ctx.globalAlpha = alpha
          ctx.strokeStyle = gradient
          ctx.lineWidth = s.thickness
          ctx.lineCap = 'round'
          ctx.beginPath()
          ctx.moveTo(s.x - s.length, s.y)
          ctx.lineTo(s.x, s.y)
          ctx.stroke()

          ctx.globalAlpha = alpha * 0.85
          ctx.fillStyle = '#edf3ff'
          ctx.beginPath()
          ctx.arc(s.x, s.y, s.thickness * 0.85, 0, Math.PI * 2)
          ctx.fill()
        }
      }

      ctx.restore()
      raf = requestAnimationFrame(frame)
    }

    resize()
    if (reducedMotion) {
      renderStatic()
      return () => undefined
    }

    function start() {
      if (running) return
      running = true
      last = performance.now()
      raf = requestAnimationFrame(frame)
    }

    function stop() {
      running = false
      cancelAnimationFrame(raf)
    }

    function onVisibility() {
      if (document.hidden) stop()
      else start()
    }

    const onResize = () => {
      resize()
    }

    window.addEventListener('resize', onResize)
    document.addEventListener('visibilitychange', onVisibility)
    raf = requestAnimationFrame(frame)

    return () => {
      stop()
      window.removeEventListener('resize', onResize)
      document.removeEventListener('visibilitychange', onVisibility)
    }
  }, [])

  return (
    <canvas
      ref={canvasRef}
      data-testid="particle-field"
      data-active={active ? 'true' : 'false'}
      aria-hidden="true"
      className={`pointer-events-none fixed inset-0 z-0 h-full w-full ${className}`}
    />
  )
}

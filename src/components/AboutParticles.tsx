import { useEffect, useRef } from 'react'
import { useMotionSettings } from '../hooks/useMotionSettings'
import {
  createParticleField,
  stepParticle,
  type AboutParticle,
  type ParticlePointer,
  type ParticleState,
} from '../utils/aboutParticles'

export default function AboutParticles() {
  const wrapRef = useRef<HTMLDivElement>(null)
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const { paused, reducedMotion } = useMotionSettings()
  const pausedRef = useRef(paused)
  const reducedMotionRef = useRef(reducedMotion)
  const syncLoopRef = useRef<() => void>(() => {})

  useEffect(() => {
    pausedRef.current = paused
    reducedMotionRef.current = reducedMotion
    syncLoopRef.current()
  }, [paused, reducedMotion])

  useEffect(() => {
    const wrap = wrapRef.current
    const canvas = canvasRef.current
    if (!wrap || !canvas) return
    const ctx = canvas.getContext('2d')
    if (!ctx) return

    let width = 0
    let height = 0
    let dpr = 1
    let particles: AboutParticle[] = []
    let frame = 0
    let frameCount = 0
    let time = 0
    let lastNow = 0
    let visible = false
    let disposed = false

    let pointerInside = false
    let targetX = 0
    let targetY = 0
    const pointer: ParticlePointer = { x: 0, y: 0, strength: 0, radius: 185 }
    const state: ParticleState = {
      x: 0,
      y: 0,
      angle: 0,
      radius: 0,
      length: 0,
      alpha: 0,
      glow: 0,
    }

    const drawFrame = (drawTime: number, activePointer: ParticlePointer) => {
      if (width <= 0 || height <= 0) return
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
      ctx.clearRect(0, 0, width, height)

      for (let i = 0; i < particles.length; i++) {
        const p = particles[i]
        stepParticle(p, drawTime, width, height, activePointer, state)
        ctx.fillStyle = p.color
        ctx.strokeStyle = p.color

        if (p.kind === 'dot') {
          if (state.glow > 0.15) {
            ctx.globalAlpha = state.alpha * 0.22
            ctx.beginPath()
            ctx.arc(state.x, state.y, state.radius * 2.6, 0, Math.PI * 2)
            ctx.fill()
          }
          ctx.globalAlpha = state.alpha
          ctx.beginPath()
          ctx.arc(state.x, state.y, state.radius, 0, Math.PI * 2)
          ctx.fill()
        } else {
          const half = state.length * 0.5
          const cos = Math.cos(state.angle) * half
          const sin = Math.sin(state.angle) * half
          if (state.glow > 0.2) {
            ctx.globalAlpha = state.alpha * 0.2
            ctx.lineCap = 'round'
            ctx.lineWidth = state.radius * 2.5
            ctx.beginPath()
            ctx.moveTo(state.x - cos, state.y - sin)
            ctx.lineTo(state.x + cos, state.y + sin)
            ctx.stroke()
          }
          ctx.globalAlpha = state.alpha
          ctx.lineCap = 'round'
          ctx.lineWidth = state.radius
          ctx.beginPath()
          ctx.moveTo(state.x - cos, state.y - sin)
          ctx.lineTo(state.x + cos, state.y + sin)
          ctx.stroke()
        }
      }
      ctx.globalAlpha = 1
      frameCount += 1
      canvas.dataset.frameCount = String(frameCount)
    }

    const shouldRun = () =>
      !disposed && !pausedRef.current && !reducedMotionRef.current && visible && !document.hidden

    const stopLoop = () => {
      if (frame) {
        cancelAnimationFrame(frame)
        frame = 0
      }
      lastNow = 0
      canvas.dataset.running = 'false'
    }

    const tick = (now: number) => {
      frame = 0
      if (!shouldRun()) {
        stopLoop()
        return
      }
      const delta = lastNow ? Math.min(0.05, Math.max(0, (now - lastNow) / 1000)) : 0.016
      lastNow = now
      time += delta

      const blend = 1 - Math.exp(-delta * 10)
      if (pointerInside) {
        if (pointer.strength < 0.02) {
          pointer.x = targetX
          pointer.y = targetY
        } else {
          pointer.x += (targetX - pointer.x) * blend
          pointer.y += (targetY - pointer.y) * blend
        }
        pointer.strength += (1 - pointer.strength) * blend
      } else {
        pointer.strength += (0 - pointer.strength) * blend
      }

      drawFrame(time, pointer)
      canvas.dataset.running = 'true'
      frame = requestAnimationFrame(tick)
    }

    const syncLoop = () => {
      if (disposed) return
      if (reducedMotionRef.current) {
        stopLoop()
        pointer.strength = 0
        drawFrame(0, pointer)
        return
      }
      if (shouldRun()) {
        canvas.dataset.running = 'true'
        if (!frame) {
          lastNow = 0
          frame = requestAnimationFrame(tick)
        }
      } else {
        stopLoop()
        if (frameCount === 0 && width > 0 && height > 0) {
          drawFrame(time, pointer)
        }
      }
    }

    syncLoopRef.current = syncLoop

    const updateSize = () => {
      const rect = canvas.getBoundingClientRect()
      const nextWidth = Math.round(rect.width)
      const nextHeight = Math.round(rect.height)
      if (nextWidth <= 0 || nextHeight <= 0) return
      if (Math.abs(nextWidth - width) <= 2 && Math.abs(nextHeight - height) <= 2) return

      width = nextWidth
      height = nextHeight
      dpr = Math.min(window.devicePixelRatio || 1, 2)
      canvas.width = Math.round(width * dpr)
      canvas.height = Math.round(height * dpr)
      particles = createParticleField(width, height, 42)
      pointer.radius = Math.max(130, Math.min(210, Math.min(width, height) * 0.22))
      canvas.dataset.particleCount = String(particles.length)

      drawFrame(reducedMotionRef.current ? 0 : time, pointer)
      syncLoop()
    }

    const resizeObserver = new ResizeObserver(updateSize)
    resizeObserver.observe(canvas)

    const intersectionObserver = new IntersectionObserver(
      ([entry]) => {
        visible = Boolean(entry?.isIntersecting)
        syncLoop()
      },
      { threshold: 0 },
    )
    intersectionObserver.observe(wrap)

    const onPointerMove = (event: PointerEvent) => {
      if (event.pointerType === 'touch' || pausedRef.current || reducedMotionRef.current) {
        pointerInside = false
        return
      }
      const rect = canvas.getBoundingClientRect()
      if (
        event.clientX >= rect.left &&
        event.clientX <= rect.right &&
        event.clientY >= rect.top &&
        event.clientY <= rect.bottom
      ) {
        targetX = event.clientX - rect.left
        targetY = event.clientY - rect.top
        pointerInside = true
      } else {
        pointerInside = false
      }
    }

    const clearPointer = () => {
      pointerInside = false
    }

    const onVisibilityChange = () => {
      if (document.hidden) clearPointer()
      syncLoop()
    }

    window.addEventListener('pointermove', onPointerMove, { passive: true })
    document.documentElement.addEventListener('pointerleave', clearPointer)
    window.addEventListener('blur', clearPointer)
    document.addEventListener('visibilitychange', onVisibilityChange)

    updateSize()

    return () => {
      disposed = true
      syncLoopRef.current = () => {}
      stopLoop()
      resizeObserver.disconnect()
      intersectionObserver.disconnect()
      window.removeEventListener('pointermove', onPointerMove)
      document.documentElement.removeEventListener('pointerleave', clearPointer)
      window.removeEventListener('blur', clearPointer)
      document.removeEventListener('visibilitychange', onVisibilityChange)
    }
  }, [])

  return (
    <div ref={wrapRef} className="about-particles-bg" aria-hidden="true">
      <canvas
        ref={canvasRef}
        className="about-particles-canvas"
        data-particle-count="0"
        data-frame-count="0"
        data-running="false"
      />
    </div>
  )
}

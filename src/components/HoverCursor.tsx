import { useEffect, useRef } from 'react'
import { useMotionSettings } from '../hooks/useMotionSettings'
import { resolveCursorType, stepCursorPosition, type HoverCursorType } from '../utils/hoverCursor'

function ArrowLongIcon() {
  return (
    <svg viewBox="0 0 256 256" fill="none" aria-hidden="true">
      <path
        d="M164 48L244 126.709M244 126.709L164 207M244 126.709H12"
        stroke="currentColor"
        strokeWidth={24}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  )
}

export default function HoverCursor() {
  const wrapperRef = useRef<HTMLDivElement>(null)
  const scaleRef = useRef<HTMLDivElement>(null)
  const itemsRef = useRef<Record<Exclude<HoverCursorType, null>, HTMLDivElement | null>>({
    'circle-black': null,
    'circle-white': null,
    arrow: null,
    'arrow-external': null
  })
  const { paused, reducedMotion } = useMotionSettings()

  useEffect(() => {
    const wrapper = wrapperRef.current
    const scaleEl = scaleRef.current
    if (!wrapper || !scaleEl) return

    const finePointer = matchMedia('(hover: hover) and (pointer: fine)')
    let frame = 0
    let scrollRaf = 0
    let lastTime = 0
    let lastScrollCheck = 0
    let inside = false
    let visible = false
    let pressed = false
    let hovering3D = false
    let mouseX = innerWidth / 2
    let mouseY = innerHeight / 2
    let currentX = mouseX
    let currentY = mouseY
    let detectedDomElement: Element | null = null
    let cursorType: HoverCursorType = null

    const applyVisuals = () => {
      const activeType = !paused && inside && finePointer.matches ? cursorType : null
      const nextVisible = activeType !== null
      const scale = nextVisible ? (pressed ? 0.88 : 1) : 0
      wrapper.dataset.visible = String(nextVisible)
      wrapper.dataset.cursorType = activeType ?? 'none'
      wrapper.style.transform = `translate3d(${currentX}px, ${currentY}px, 0)`
      scaleEl.style.transform = `scale(${scale})`
      for (const [key, node] of Object.entries(itemsRef.current)) {
        if (node) node.classList.toggle('is-active', activeType === key)
      }
      visible = nextVisible
    }

    const refreshCursorType = () => {
      if (paused || !inside || !finePointer.matches || document.querySelector('dialog[open]') && !detectedDomElement?.closest('dialog')) {
        cursorType = null
        return
      }
      cursorType = resolveCursorType(detectedDomElement, hovering3D)
    }

    const tick = (now: number) => {
      frame = 0
      if (paused || !finePointer.matches || document.hidden || !inside) {
        visible = false
        cursorType = null
        hovering3D = false
        applyVisuals()
        return
      }

      refreshCursorType()
      const shouldShow = cursorType !== null
      const snap = (!visible && shouldShow) || reducedMotion
      const deltaMs = lastTime ? now - lastTime : 16.6667
      lastTime = now

      currentX = stepCursorPosition(currentX, mouseX, deltaMs, snap)
      currentY = stepCursorPosition(currentY, mouseY, deltaMs, snap)
      applyVisuals()

      const dist = Math.hypot(mouseX - currentX, mouseY - currentY)
      if (shouldShow || dist > 0.25) {
        frame = requestAnimationFrame(tick)
      } else {
        lastTime = 0
      }
    }

    const ensureLoop = () => {
      if (!frame && !paused && finePointer.matches && !document.hidden) {
        frame = requestAnimationFrame(tick)
      }
    }

    const hideAll = () => {
      inside = false
      pressed = false
      hovering3D = false
      detectedDomElement = null
      cursorType = null
      cancelAnimationFrame(frame)
      cancelAnimationFrame(scrollRaf)
      frame = 0
      scrollRaf = 0
      lastTime = 0
      applyVisuals()
    }

    const onPointerMove = (event: PointerEvent) => {
      if (paused || !finePointer.matches || event.pointerType === 'touch') {
        hideAll()
        return
      }
      mouseX = event.clientX
      mouseY = event.clientY
      if (!inside) {
        currentX = mouseX
        currentY = mouseY
        inside = true
      }
      detectedDomElement = event.target instanceof Element ? event.target : null
      refreshCursorType()
      applyVisuals()
      ensureLoop()
    }

    const onPointerDown = (event: PointerEvent) => {
      if (event.pointerType === 'touch') return
      pressed = true
      applyVisuals()
    }

    const onPointerUp = () => {
      if (!pressed) return
      pressed = false
      applyVisuals()
    }

    const onScroll = () => {
      if (!inside || paused || !finePointer.matches || scrollRaf) return
      scrollRaf = requestAnimationFrame((now) => {
        scrollRaf = 0
        if (!inside || paused || !finePointer.matches) return
        if (now - lastScrollCheck < 64) return
        lastScrollCheck = now
        detectedDomElement = document.elementFromPoint(mouseX, mouseY)
        refreshCursorType()
        applyVisuals()
        ensureLoop()
      })
    }

    const onCharacterHover = (event: Event) => {
      const hovering = Boolean((event as CustomEvent<{ hovering: boolean }>).detail?.hovering)
      hovering3D = hovering
      if (hovering && inside) {
        refreshCursorType()
        applyVisuals()
        ensureLoop()
      } else {
        refreshCursorType()
        applyVisuals()
      }
    }

    if (paused || !finePointer.matches) hideAll()
    else applyVisuals()

    document.addEventListener('pointermove', onPointerMove, { passive: true })
    document.addEventListener('pointerdown', onPointerDown, { passive: true })
    document.addEventListener('pointerup', onPointerUp, { passive: true })
    document.documentElement.addEventListener('pointerleave', hideAll)
    document.addEventListener('visibilitychange', hideAll)
    window.addEventListener('blur', hideAll)
    window.addEventListener('scroll', onScroll, { passive: true })
    window.addEventListener('portfolio:character-hover', onCharacterHover)
    finePointer.addEventListener('change', hideAll)

    return () => {
      cancelAnimationFrame(frame)
      cancelAnimationFrame(scrollRaf)
      document.removeEventListener('pointermove', onPointerMove)
      document.removeEventListener('pointerdown', onPointerDown)
      document.removeEventListener('pointerup', onPointerUp)
      document.documentElement.removeEventListener('pointerleave', hideAll)
      document.removeEventListener('visibilitychange', hideAll)
      window.removeEventListener('blur', hideAll)
      window.removeEventListener('scroll', onScroll)
      window.removeEventListener('portfolio:character-hover', onCharacterHover)
      finePointer.removeEventListener('change', hideAll)
    }
  }, [paused, reducedMotion])

  return (
    <div
      ref={wrapperRef}
      className="hover-cursor-wrapper"
      data-visible="false"
      data-cursor-type="none"
      aria-hidden="true"
    >
      <div ref={scaleRef} className="hover-cursor-scale">
        <div
          ref={(el) => {
            itemsRef.current['circle-black'] = el
          }}
          className="hover-cursor-item hover-cursor-circle-black"
        />
        <div
          ref={(el) => {
            itemsRef.current['circle-white'] = el
          }}
          className="hover-cursor-item hover-cursor-circle-white"
        />
        <div
          ref={(el) => {
            itemsRef.current.arrow = el
          }}
          className="hover-cursor-item hover-cursor-arrow"
        >
          <ArrowLongIcon />
        </div>
        <div
          ref={(el) => {
            itemsRef.current['arrow-external'] = el
          }}
          className="hover-cursor-item hover-cursor-arrow-external"
        >
          <ArrowLongIcon />
        </div>
      </div>
    </div>
  )
}

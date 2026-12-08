import { useEffect } from 'react'
import Lenis from 'lenis'
import { notifyFrameTick, setLenis, setSmoothScrollDriving } from '../utils/smoothScrollBus'

/**
 * Coordinates Lenis inertial scrolling with the Three.js frame tick
 * so DOM scroll position and WebGL transforms advance in the same RAF frame.
 */
export function useSmoothScroll(reducedMotion: boolean) {
  useEffect(() => {
    if (reducedMotion || typeof window === 'undefined') {
      setLenis(null)
      setSmoothScrollDriving(false)
      return
    }

    const lenis = new Lenis({
      lerp: 0.085,
      smoothWheel: true,
      syncTouch: false,
      autoRaf: false,
    })

    setLenis(lenis)
    setSmoothScrollDriving(true)

    let disposed = false
    let rafId = 0
    let scrolledThisFrame = false

    const offScroll = lenis.on('scroll', () => {
      scrolledThisFrame = true
    })

    const tick = (now: number) => {
      rafId = 0
      if (disposed || document.hidden) return
      scrolledThisFrame = false
      lenis.raf(now)
      notifyFrameTick(now, scrolledThisFrame)
      if (!disposed && !document.hidden) {
        rafId = requestAnimationFrame(tick)
      }
    }

    const startRaf = () => {
      if (!disposed && !document.hidden && !rafId) {
        rafId = requestAnimationFrame(tick)
      }
    }

    const onVisibilityChange = () => {
      if (document.hidden) {
        if (rafId) {
          cancelAnimationFrame(rafId)
          rafId = 0
        }
      } else {
        startRaf()
      }
    }

    const onDocumentClick = (event: MouseEvent) => {
      if (
        event.defaultPrevented ||
        event.button !== 0 ||
        event.metaKey ||
        event.ctrlKey ||
        event.shiftKey ||
        event.altKey
      ) {
        return
      }
      const anchor = event.target instanceof Element ? event.target.closest<HTMLAnchorElement>('a[href^="#"]') : null
      if (!anchor) return
      const href = anchor.getAttribute('href')
      if (!href || href === '#' || href === '#main-content') return
      const id = href.slice(1)
      const target = document.getElementById(id)
      if (!target) return
      event.preventDefault()
      lenis.scrollTo(target, { offset: id === 'home' || id === 'main-content' ? 0 : -96, duration: 1.05 })
      if (location.hash !== href) {
        history.replaceState(null, '', href)
      }
    }

    document.addEventListener('visibilitychange', onVisibilityChange)
    document.addEventListener('click', onDocumentClick)
    startRaf()

    return () => {
      disposed = true
      if (rafId) {
        cancelAnimationFrame(rafId)
        rafId = 0
      }
      document.removeEventListener('visibilitychange', onVisibilityChange)
      document.removeEventListener('click', onDocumentClick)
      offScroll()
      setSmoothScrollDriving(false)
      setLenis(null)
      lenis.destroy()
    }
  }, [reducedMotion])
}

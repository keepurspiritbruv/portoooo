import { useEffect } from 'react'

const REVEAL_SELECTOR = [
  '.section-heading',
  '.experience-row',
  '.education-grid > article',
  '.project-card',
  '.skills-grid > div',
  '.photo-grid > figure',
  '.contact-copy',
].join(', ')

/**
 * Reveals content cards smoothly once as they approach the viewport,
 * using GPU-composited opacity and translate3d transitions.
 */
export function useSectionReveals(disabled: boolean) {
  useEffect(() => {
    const root = document.documentElement
    if (disabled || typeof IntersectionObserver === 'undefined') {
      root.classList.remove('has-reveal')
      return
    }

    const targets = [...document.querySelectorAll<HTMLElement>(REVEAL_SELECTOR)]
    if (targets.length === 0) return

    root.classList.add('has-reveal')

    const revealThreshold = window.innerHeight + 80
    const pending: HTMLElement[] = []

    for (const el of targets) {
      if (el.classList.contains('is-revealed')) continue
      if (el.getBoundingClientRect().top < revealThreshold) {
        el.classList.add('is-revealed')
      } else {
        pending.push(el)
      }
    }

    if (pending.length === 0) return

    const observer = new IntersectionObserver(
      (entries) => {
        const limit = window.innerHeight + 80
        for (const entry of entries) {
          if (!entry.isIntersecting && entry.boundingClientRect.top >= limit) continue
          entry.target.classList.add('is-revealed')
          observer.unobserve(entry.target)
        }
      },
      { threshold: 0, rootMargin: '0px 0px 80px 0px' },
    )

    for (const el of pending) observer.observe(el)

    return () => {
      observer.disconnect()
      root.classList.remove('has-reveal')
    }
  }, [disabled])
}

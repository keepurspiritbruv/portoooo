import { profile } from '../data/profile'
import { useEffect, useRef, useState } from 'react'
import { Menu, Moon, Sun, X } from 'lucide-react'
import { useMotionSettings } from '../hooks/useMotionSettings'
import { useTheme } from '../hooks/useTheme'

const links = [
  { label: 'About', href: '#about' },
  { label: 'Work', href: '#projects' },
  { label: 'Experience', href: '#experience' },
  { label: 'Contact', href: '#contact' }
]

const Navbar = () => {
  const [mobileOpen, setMobileOpen] = useState(false)
  const [pastHero, setPastHero] = useState(false)
  const toggleRef = useRef<HTMLButtonElement>(null)
  const { paused, reducedMotion, toggleMotion } = useMotionSettings()
  const { isDark, toggleTheme } = useTheme()

  useEffect(() => {
    const hero = document.getElementById('home')
    if (!hero) return

    let rafId = 0
    const updatePastHero = () => {
      setPastHero(hero.getBoundingClientRect().bottom <= 96)
    }

    const scheduleUpdate = () => {
      if (rafId) return
      rafId = requestAnimationFrame(() => {
        rafId = 0
        updatePastHero()
      })
    }

    updatePastHero()

    window.addEventListener('scroll', scheduleUpdate, { passive: true })
    window.addEventListener('resize', scheduleUpdate, { passive: true })

    let resizeObserver: ResizeObserver | null = null
    if (typeof ResizeObserver !== 'undefined') {
      resizeObserver = new ResizeObserver(scheduleUpdate)
      resizeObserver.observe(hero)
    }

    let intersectionObserver: IntersectionObserver | null = null
    if (typeof IntersectionObserver !== 'undefined') {
      intersectionObserver = new IntersectionObserver(scheduleUpdate, {
        rootMargin: '-96px 0px 0px 0px',
        threshold: [0, 0.01, 1],
      })
      intersectionObserver.observe(hero)
    }

    return () => {
      cancelAnimationFrame(rafId)
      window.removeEventListener('scroll', scheduleUpdate)
      window.removeEventListener('resize', scheduleUpdate)
      resizeObserver?.disconnect()
      intersectionObserver?.disconnect()
    }
  }, [])

  useEffect(() => {
    if (!mobileOpen) return
    const close = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setMobileOpen(false)
        toggleRef.current?.focus()
      }
    }
    document.addEventListener('keydown', close)
    return () => document.removeEventListener('keydown', close)
  }, [mobileOpen])
  return (
    <nav className="portfolio-nav" aria-label="Main navigation">
      <a className="nav-brand" href="#home" data-cursor="circle-black" onClick={() => setMobileOpen(false)}>
        {profile.nickname}
        <span>.</span>
      </a>
      <div className="nav-controls">
        {pastHero && (
          <button
            className="theme-control"
            type="button"
            data-cursor="circle-black"
            data-theme-toggle="navbar"
            onClick={toggleTheme}
            aria-label={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
            title={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
            aria-pressed={isDark}
          >
            {isDark ? <Sun size={18} aria-hidden="true" /> : <Moon size={18} aria-hidden="true" />}
          </button>
        )}
        <button
          className="motion-control"
          type="button"
          data-cursor="circle-black"
          onClick={toggleMotion}
          disabled={reducedMotion}
          aria-pressed={paused || reducedMotion}
        >
          {reducedMotion ? 'Motion reduced' : paused ? 'Resume motion' : 'Pause motion'}
        </button>
        <button
          ref={toggleRef}
          className="nav-toggle"
          type="button"
          data-cursor="circle-black"
          aria-label={mobileOpen ? 'Close menu' : 'Open menu'}
          aria-expanded={mobileOpen}
          aria-controls="portfolio-navigation"
          onClick={() => setMobileOpen(!mobileOpen)}
        >
          {mobileOpen ? <X size={22} aria-hidden="true" /> : <Menu size={22} aria-hidden="true" />}
        </button>
      </div>
      <div className={`nav-links${mobileOpen ? ' is-open' : ''}`} id="portfolio-navigation">
        {links.map((link) => (
          <a href={link.href} key={link.href} data-cursor="circle-black" onClick={() => setMobileOpen(false)}>
            {link.label}
          </a>
        ))}
        <a
          className="nav-cv"
          href={profile.cvUrl}
          target="_blank"
          rel="noopener noreferrer"
          data-cursor="circle-black"
          onClick={() => setMobileOpen(false)}
        >
          View CV
        </a>
      </div>
    </nav>
  )
}

export default Navbar

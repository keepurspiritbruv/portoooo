import { profile } from '../data/profile'
import { useEffect, useRef, useState } from 'react'
import { Menu, X } from 'lucide-react'
import { useMotionSettings } from '../hooks/useMotionSettings'

const links = [
  { label: 'About', href: '#about' },
  { label: 'Work', href: '#projects' },
  { label: 'Experience', href: '#experience' },
  { label: 'Contact', href: '#contact' }
]

const Navbar = () => {
  const [mobileOpen, setMobileOpen] = useState(false)
  const toggleRef = useRef<HTMLButtonElement>(null)
  const { paused, reducedMotion, toggleMotion } = useMotionSettings()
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

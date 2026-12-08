import { profile } from '../data/profile'
import { ArrowUpRight } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useMotionSettings } from '../hooks/useMotionSettings'

const Contact = () => {
  const { paused, reducedMotion } = useMotionSettings()
  const [waving, setWaving] = useState(false)
  const greetingTimer = useRef<ReturnType<typeof setTimeout> | null>(null)

  useEffect(() => {
    const onWaveState = (event: Event) => {
      setWaving((event as CustomEvent<{ waving: boolean }>).detail.waving)
    }
    window.addEventListener('portfolio:wave-state', onWaveState)
    return () => {
      window.removeEventListener('portfolio:wave-state', onWaveState)
      if (greetingTimer.current !== null) clearTimeout(greetingTimer.current)
    }
  }, [])

  function wave() {
    const scene = document.querySelector('[data-scene-slot="contact"]')?.getBoundingClientRect()
    if (reducedMotion || !scene || scene.bottom <= 0 || scene.top >= innerHeight) {
      setWaving(true)
      greetingTimer.current = setTimeout(() => setWaving(false), 2000)
    } else {
      window.dispatchEvent(new Event('portfolio:wave'))
    }
  }

  return (
    <section id="contact" className="portfolio-contact">
      <div className="contact-layout portfolio-container">
        <div className="contact-copy">
          <h2>Say hello</h2>
          <p>
            Have a project in mind, an opportunity to share, or just want to say hello? I’d love to
            hear from you.
          </p>
          <a className="contact-email" href={profile.emailHref} data-cursor="circle-black">
            {profile.email} <ArrowUpRight size={20} aria-hidden="true" />
          </a>
          <a className="portfolio-text-link" href={profile.phoneHref} data-cursor="circle-black">
            {profile.phone}
          </a>
          <p className="contact-location">
            {profile.location}, {profile.country}
          </p>
          <div className="portfolio-actions">
            <a
              className="portfolio-text-link"
              href={profile.linkedinUrl}
              target="_blank"
              rel="noopener noreferrer"
              data-cursor="arrow-external"
            >
              LinkedIn <ArrowUpRight size={17} aria-hidden="true" />
            </a>
            <a
              className="portfolio-text-link"
              href={profile.githubUrl}
              target="_blank"
              rel="noopener noreferrer"
              data-cursor="arrow-external"
            >
              GitHub <ArrowUpRight size={17} aria-hidden="true" />
            </a>
            <a
              className="portfolio-text-link"
              href={profile.cvUrl}
              target="_blank"
              rel="noopener noreferrer"
              data-cursor="arrow-external"
            >
              My CV <ArrowUpRight size={17} aria-hidden="true" />
            </a>
          </div>
          <div className="contact-greeting">
            <button className="portfolio-button" type="button" onClick={wave} disabled={paused || waving}>
              {waving ? 'Hello!' : 'Wave'}
            </button>
            <span role="status">{waving ? 'Hello! Thanks for visiting.' : ''}</span>
          </div>
        </div>
        <div className="contact-character">
          <div data-scene-slot="contact" aria-hidden="true" />
        </div>
      </div>
    </section>
  )
}

export default Contact

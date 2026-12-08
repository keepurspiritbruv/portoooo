import { profile } from '../data/profile'
import { ArrowDown, ArrowUpRight } from 'lucide-react'
import SceneEffect from './SceneEffect'

const Hero = () => {
  return (
    <section id="home" className="portfolio-hero">
      <div className="hero-copy">
        <p className="hero-introduction">Hello, I’m</p>
        <h1>
          {profile.nickname}
          <span>.</span>
        </h1>
        <p className="hero-name">{profile.name}</p>
        <p className="hero-summary">
          Full-stack software developer building thoughtful interfaces and connected systems. Based
          in {profile.location}.
        </p>
        <div className="portfolio-actions">
          <a className="portfolio-button primary" href="#projects" data-cursor="arrow">
            View work <ArrowUpRight size={18} aria-hidden="true" />
          </a>
          <a
            className="portfolio-button"
            href={profile.cvUrl}
            target="_blank"
            rel="noopener noreferrer"
            data-cursor="arrow-external"
          >
            View CV <ArrowUpRight size={18} aria-hidden="true" />
          </a>
        </div>
        <a className="hero-scroll" href="#about" data-cursor="circle-black">
          <ArrowDown size={18} aria-hidden="true" /> A little about me
        </a>
      </div>
      <SceneEffect name="hero-ambient-ring" className="effectcraft-fx fx-hero" loop />
      <div data-scene-slot="hero" aria-hidden="true" />
    </section>
  )
}

export default Hero

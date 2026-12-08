import { profile } from '../data/profile'
import { ArrowUpRight } from 'lucide-react'
import SceneEffect from './SceneEffect'
import AboutParticles from './AboutParticles'

const About = () => {
  return (
    <section id="about" className="portfolio-about">
      <AboutParticles />
      <div className="about-frame">
        <div data-scene-slot="about" aria-hidden="true" />
        <SceneEffect name="about-scan-vfx" className="effectcraft-fx fx-about" loop />
        <svg
          className="about-connector"
          viewBox="0 0 260 120"
          fill="none"
          aria-hidden="true"
        >
          <defs>
            <linearGradient id="about-connector-grad" x1="64" y1="76" x2="252" y2="42" gradientUnits="userSpaceOnUse">
              <stop offset="0%" stopColor="#6DB5FF" />
              <stop offset="65%" stopColor="#A9DAFF" />
              <stop offset="100%" stopColor="#E6F4FF" />
            </linearGradient>
          </defs>
          <circle className="about-ring-orbit" cx="38" cy="76" r="26" />
          <circle className="about-ring-pulse" cx="38" cy="76" r="16" />
          <circle className="about-ring-core" cx="38" cy="76" r="9" />
          <circle className="about-ring-dot" cx="38" cy="76" r="3.5" />
          <path className="about-line-track" d="M 64 76 L 104 42 L 252 42" />
          <path className="about-line-flow" d="M 64 76 L 104 42 L 252 42" stroke="url(#about-connector-grad)" />
          <circle className="about-line-end-halo" cx="252" cy="42" r="8" />
          <circle className="about-line-end" cx="252" cy="42" r="4" />
        </svg>
        <svg
          className="about-connector-mobile"
          viewBox="0 0 80 72"
          fill="none"
          aria-hidden="true"
        >
          <circle className="about-ring-orbit" cx="40" cy="20" r="18" />
          <circle className="about-ring-pulse" cx="40" cy="20" r="11" />
          <circle className="about-ring-core" cx="40" cy="20" r="6" />
          <circle className="about-ring-dot" cx="40" cy="20" r="2.8" />
          <path className="about-line-track" d="M 40 32 L 40 66" />
          <path className="about-line-flow about-line-flow-mobile" d="M 40 32 L 40 66" />
          <circle className="about-line-end" cx="40" cy="66" r="3.5" />
        </svg>
        <article className="about-bio">
          <h2>About</h2>
          <p>
            I’m {profile.firstName}, a full-stack software developer and Gadjah Mada University
            graduate based in {profile.location}. I build React interfaces, Node.js services, REST
            APIs, and IoT-connected monitoring applications.
          </p>
          <p>
            I contributed to a four-service weather platform with LSTM anomaly detection and
            developed a coastal early-warning prototype covering five beaches. I work with
            TypeScript, Python, Docker, and relational databases to connect data, services, and
            usable interfaces.
          </p>
          <p>
            Outside development, I enjoy photography and documenting the people and places around
            me.
          </p>
          <div className="portfolio-actions">
            <a
              className="portfolio-text-link"
              href={profile.linkedinUrl}
              target="_blank"
              rel="noopener noreferrer"
              data-cursor="circle-white"
            >
              LinkedIn <ArrowUpRight size={17} aria-hidden="true" />
            </a>
            <a
              className="portfolio-text-link"
              href={profile.githubUrl}
              target="_blank"
              rel="noopener noreferrer"
              data-cursor="circle-white"
            >
              GitHub <ArrowUpRight size={17} aria-hidden="true" />
            </a>
          </div>
        </article>
      </div>
    </section>
  )
}

export default About

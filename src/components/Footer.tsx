import { profile } from '../data/profile'
import { ArrowUpRight } from 'lucide-react'
import { SiGithub, SiLinkedin } from 'react-icons/si'

const Footer = () => (
  <footer className="portfolio-footer">
    <div className="portfolio-container footer-main">
      <div className="footer-lead">
        <a className="footer-identity" href="#home" data-cursor="circle-white">
          {profile.nickname.toLowerCase()}
          <span>.</span>
        </a>
        <p className="footer-heading">Get in touch</p>
        <p>For collaborations and software development opportunities.</p>
        <a className="footer-email" href={profile.emailHref} data-cursor="circle-white">
          {profile.email} <ArrowUpRight size={18} aria-hidden="true" />
        </a>
        <div className="footer-socials">
          <a
            className="footer-social-btn"
            href={profile.githubUrl}
            target="_blank"
            rel="noopener noreferrer"
            aria-label="GitHub"
            title="GitHub"
            data-cursor="circle-white"
          >
            <SiGithub size={20} aria-hidden="true" />
          </a>
          <a
            className="footer-social-btn"
            href={profile.linkedinUrl}
            target="_blank"
            rel="noopener noreferrer"
            aria-label="LinkedIn"
            title="LinkedIn"
            data-cursor="circle-white"
          >
            <SiLinkedin size={20} aria-hidden="true" />
          </a>
        </div>
      </div>
      <div className="footer-meta">
        <p className="footer-meta-label">Location</p>
        <p>
          {profile.name}
          <br />
          {profile.location}
        </p>
      </div>
      <nav aria-label="Footer navigation">
        <a href="#about" data-cursor="circle-white">About</a>
        <a href="#projects" data-cursor="circle-white">Work</a>
        <a href="#experience" data-cursor="circle-white">Experience</a>
        <a href="#contact" data-cursor="circle-white">Contact</a>
      </nav>
    </div>
    <div className="portfolio-container footer-bottom">
      <p>
        © {new Date().getFullYear()} {profile.name}
      </p>
      <a href="#home" data-cursor="circle-white">Back to top ↑</a>
    </div>
  </footer>
)

export default Footer

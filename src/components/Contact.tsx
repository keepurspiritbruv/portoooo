import { profile } from '../data/profile'
import { ArrowUpRight } from 'lucide-react'

const Contact = () => {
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
        </div>
        <div className="contact-character">
          <div data-scene-slot="contact" aria-hidden="true" />
        </div>
      </div>
    </section>
  )
}

export default Contact

import { ArrowUpRight } from 'lucide-react'
import { experiences } from '../data/experience'
import { achievements, education } from '../data/education'

const Experience = () => (
  <section id="experience" className="portfolio-section">
    <div className="portfolio-container">
      <div className="experience-layout">
        <div className="experience-intro">
          <h2>Experience</h2>
          <p className="experience-lead">Software engineering, teaching, and applied research roles across campus labs and production teams.</p>
          <div className="experience-rule" aria-hidden="true" />
          <p className="experience-kicker">TIMELINE</p>
          <p className="experience-span">2022 – Present</p>
          <p className="experience-place">Universitas Gadjah Mada · Yogyakarta</p>
        </div>
        <div className="experience-content">
          <div className="experience-list">
            {experiences.map((experience, index) => (
              <article className={`experience-row${index === 0 ? ' is-current' : ''}`} key={experience.id}>
                <div className="experience-row-head">
                  <h3>{experience.role}</h3>
                  <p className="experience-period">{experience.period.replace(/—/g, '–')}</p>
                </div>
                <p className="experience-company">{experience.company}</p>
                <p className="experience-location">{experience.location}</p>
                <p>{experience.description}</p>
              </article>
            ))}
          </div>
          <div className="education-grid">
            <article>
              <h3>Education</h3>
              <h4>{education.degree}</h4>
              <p>{education.institution} · {education.location}</p>
              <p>{education.period.replace(/—/g, '–')}</p>
              <ul className="education-work-list">
                {education.academicWork.map((work) => (
                  <li className="education-work-item" key={work.title}>
                    <span className="education-work-title">{work.title}</span>
                    {work.linkUrl && work.linkLabel && (
                      <>
                        <br />
                        <a
                          className="portfolio-text-link education-work-link"
                          href={work.linkUrl}
                          target="_blank"
                          rel="noopener noreferrer"
                          data-cursor="arrow-external"
                        >
                          {work.linkLabel} <ArrowUpRight size={17} aria-hidden="true" />
                        </a>
                      </>
                    )}
                  </li>
                ))}
              </ul>
            </article>
            <article>
              <h3>Certification</h3>
              {achievements.map((achievement) => (
                <div key={achievement.name}>
                  <h4>{achievement.name}</h4>
                  <p>{achievement.year} · Total score {achievement.totalScore}</p>
                  <p>{achievement.administeredBy}</p>
                  {achievement.certificationUrl && (
                    <a className="portfolio-text-link" href={achievement.certificationUrl} target="_blank" rel="noopener noreferrer" data-cursor="arrow-external">
                      View certification <ArrowUpRight size={17} aria-hidden="true" />
                    </a>
                  )}
                </div>
              ))}
            </article>
          </div>
        </div>
      </div>
    </div>
  </section>
)

export default Experience

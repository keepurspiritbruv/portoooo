import { ArrowUpRight } from 'lucide-react'
import { projects } from '../data/projects'

const selectedIds = ['miniweather', 'coastal-early-warning', 'mealify', 'pt-pupuk']
const selectedProjects = projects.filter((project) => selectedIds.includes(project.id))

const Projects = () => (
  <section id="projects" className="portfolio-section">
    <div className="portfolio-container">
      <div className="section-heading">
        <h2>Selected work</h2>
        <p>Interfaces, services, and ideas brought into the real world.</p>
      </div>
      <div className="project-grid">
        {selectedProjects.map((project) => {
          const title =
            project.id === 'miniweather' ? 'Miniweather' : project.title.replace(/—/g, '–')
          const primaryUrl = project.liveUrl || project.githubUrl
          const thumbnail = project.thumbnail && (
            <img
              src={project.thumbnail}
              alt={`${title} interface`}
              width={960}
              height={600}
              loading="lazy"
              decoding="async"
            />
          )
          return (
            <article className="project-card" key={project.id}>
              <div className="project-image">
                {thumbnail && primaryUrl ? (
                  <a
                    className="project-image-link"
                    href={primaryUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    data-cursor="arrow-external"
                    aria-label={`Open ${title} (opens in a new tab)`}
                  >
                    {thumbnail}
                  </a>
                ) : (
                  thumbnail
                )}
              </div>
              <div className="project-copy">
                <p className="project-role">
                  {project.id === 'miniweather'
                    ? 'LSTM Autoencoder Development'
                    : project.id === 'coastal-early-warning'
                      ? 'Undergraduate thesis'
                      : project.id === 'pt-pupuk'
                        ? 'Frontend internship'
                        : 'UI/UX & frontend engineering'}{' '}
                  · {project.year}
                </p>
                <h3>{title}</h3>
                <p>{project.longDesc}</p>
                <ul className="project-technologies" aria-label="Technologies">
                  {project.techStack.map((tech) => (
                    <li key={tech}>{tech}</li>
                  ))}
                </ul>
                <div className="portfolio-actions">
                  {project.liveUrl && (
                    <a
                      className="portfolio-text-link"
                      href={project.liveUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      data-cursor="arrow-external"
                      aria-label={`View ${title} (opens in a new tab)`}
                    >
                      View project <ArrowUpRight size={17} aria-hidden="true" />
                    </a>
                  )}
                  {project.githubUrl && (
                    <a
                      className="portfolio-text-link"
                      href={project.githubUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      data-cursor="arrow-external"
                      aria-label={`${title} on GitHub (opens in a new tab)`}
                    >
                      GitHub <ArrowUpRight size={17} aria-hidden="true" />
                    </a>
                  )}
                </div>
              </div>
            </article>
          )
        })}
      </div>
    </div>
  </section>
)

export default Projects

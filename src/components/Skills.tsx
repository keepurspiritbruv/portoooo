import type { IconType } from 'react-icons'
import { VscVscode } from 'react-icons/vsc'
import {
  SiJavascript,
  SiTypescript,
  SiReact,
  SiNextdotjs,
  SiVite,
  SiTailwindcss,
  SiNodedotjs,
  SiExpress,
  SiFastapi,
  SiPython,
  SiSqlite,
  SiPostgresql,
  SiDrizzle,
  SiGit,
  SiDocker,
  SiFigma
} from 'react-icons/si'
import { skillCategories } from '../data/skills'

const skillIcons: Record<string, IconType> = {
  JavaScript: SiJavascript,
  TypeScript: SiTypescript,
  React: SiReact,
  'Next.js': SiNextdotjs,
  Vite: SiVite,
  'Tailwind CSS': SiTailwindcss,
  'Node.js': SiNodedotjs,
  'Express.js': SiExpress,
  FastAPI: SiFastapi,
  Python: SiPython,
  SQLite: SiSqlite,
  PostgreSQL: SiPostgresql,
  'Drizzle ORM': SiDrizzle,
  Git: SiGit,
  Docker: SiDocker,
  Figma: SiFigma,
  'Visual Studio Code': VscVscode
}

const Skills = () => (
  <section id="skills" className="portfolio-section">
    <div className="portfolio-container">
      <div className="section-heading">
        <h2>Tools & capabilities</h2>
        <p>The technologies I use to connect ideas, interfaces, and data.</p>
      </div>
      <div className="skills-grid">
        {skillCategories.map((category) => (
          <article key={category.category}>
            <h3>{category.category}</h3>
            <ul>
              {category.skills.map((skill) => {
                const SkillIcon = skillIcons[skill]
                return (
                  <li key={skill}>
                    {SkillIcon && <SkillIcon aria-hidden="true" size={23} />}
                    <span>{skill}</span>
                  </li>
                )
              })}
            </ul>
          </article>
        ))}
      </div>
    </div>
  </section>
)

export default Skills

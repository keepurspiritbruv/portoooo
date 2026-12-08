import { useEffect, useId, useRef, useState } from 'react'
import { ArrowUpRight, Expand, X } from 'lucide-react'
import { projects } from '../data/projects'
import { getLenis } from '../utils/smoothScrollBus'
import type { Project } from '../types'

const photoIds = ['japan-trip', 'qurban-2024', 'mothers-day-2023', 'nglolang-beach', 'lembah-manah']
const photos = projects.filter((project) => photoIds.includes(project.id) && project.thumbnail)

const Explorations = () => {
  const dialogRef = useRef<HTMLDialogElement>(null)
  const triggerRef = useRef<HTMLButtonElement | null>(null)
  const [selectedPhoto, setSelectedPhoto] = useState<Project | null>(null)
  const titleId = useId()
  const descriptionId = useId()
  useEffect(() => {
    const dialog = dialogRef.current
    if (!selectedPhoto || !dialog) return
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    getLenis()?.stop()
    dialog.showModal()
    return () => {
      dialog.close()
      document.body.style.overflow = previousOverflow
      getLenis()?.start()
      triggerRef.current?.focus()
    }
  }, [selectedPhoto])
  return (
    <section id="explorations" className="portfolio-section">
      <div className="portfolio-container">
        <div className="section-heading">
          <h2>Beyond the screen</h2>
          <p>Community moments, familiar faces, and places along the way.</p>
        </div>
        <div className="photo-grid">
          {photos.map((photo) => (
            <figure key={photo.id}>
              <button
                className="photo-open"
                type="button"
                data-cursor="arrow"
                onClick={(event) => {
                  triggerRef.current = event.currentTarget
                  setSelectedPhoto(photo)
                }}
                aria-label={`Enlarge ${photo.title}`}
                aria-haspopup="dialog"
              >
                <img
                  src={photo.thumbnail}
                  alt={photo.shortDesc}
                  width={960}
                  height={720}
                  loading="lazy"
                  decoding="async"
                />
                <span aria-hidden="true">
                  <Expand size={18} />
                </span>
              </button>
              <figcaption>
                <h3>{photo.title}</h3>
                {photo.liveUrl && (
                  <a
                    className="portfolio-text-link"
                    href={photo.liveUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    data-cursor="arrow-external"
                    aria-label={`View ${photo.title} collection (opens in a new tab)`}
                  >
                    Collection <ArrowUpRight size={16} aria-hidden="true" />
                  </a>
                )}
              </figcaption>
            </figure>
          ))}
        </div>
      </div>
      <dialog
        className="photo-dialog"
        ref={dialogRef}
        data-lenis-prevent
        onClose={() => setSelectedPhoto(null)}
        aria-labelledby={titleId}
        aria-describedby={descriptionId}
      >
        {selectedPhoto && (
          <>
            <div className="photo-dialog-heading">
              <div>
                <h3 id={titleId}>{selectedPhoto.title}</h3>
                <p id={descriptionId}>{selectedPhoto.shortDesc}</p>
              </div>
              <button
                type="button"
                className="photo-close"
                data-cursor="circle-black"
                onClick={() => dialogRef.current?.close()}
                aria-label="Close photo"
                autoFocus
              >
                <X size={22} aria-hidden="true" />
              </button>
            </div>
            <img src={selectedPhoto.thumbnail} alt={selectedPhoto.shortDesc} />
            {selectedPhoto.liveUrl && (
              <a
                className="portfolio-text-link photo-collection"
                href={selectedPhoto.liveUrl}
                target="_blank"
                rel="noopener noreferrer"
                data-cursor="arrow-external"
              >
                View collection <ArrowUpRight size={17} aria-hidden="true" />
              </a>
            )}
          </>
        )}
      </dialog>
    </section>
  )
}

export default Explorations

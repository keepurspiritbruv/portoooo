import { useEffect, useRef, useState } from 'react'
import { useMotionSettings } from '../hooks/useMotionSettings'

interface SceneEffectProps {
  name: string
  className: string
  loop?: boolean
  active?: boolean
}

const SceneEffect = ({ name, className, loop = false, active = true }: SceneEffectProps) => {
  const videoRef = useRef<HTMLVideoElement>(null)
  const previousActive = useRef(active)
  const [visible, setVisible] = useState(false)
  const [pageVisible, setPageVisible] = useState(() => !document.hidden)
  const { paused, reducedMotion } = useMotionSettings()

  useEffect(() => {
    const video = videoRef.current
    if (!video) return
    const observer = new IntersectionObserver(([entry]) => {
      setVisible(entry.isIntersecting)
    })
    observer.observe(video)
    const updatePageVisibility = () => setPageVisible(!document.hidden)
    document.addEventListener('visibilitychange', updatePageVisibility)
    return () => {
      observer.disconnect()
      document.removeEventListener('visibilitychange', updatePageVisibility)
      video.pause()
    }
  }, [])

  useEffect(() => {
    const video = videoRef.current
    if (!video) return
    if (active && !previousActive.current && !loop) video.currentTime = 0
    previousActive.current = active

    if (!active || paused || reducedMotion || !visible || !pageVisible || (!loop && video.ended)) {
      video.pause()
      return
    }

    // Delay attaching the source until motion can actually run.
    if (!video.getAttribute('src')) video.src = `/effects/${name}.webm`
    void video.play().catch(() => {})
  }, [active, loop, name, pageVisible, paused, reducedMotion, visible])

  return (
    <video
      ref={videoRef}
      className={className}
      loop={loop}
      muted
      playsInline
      preload="none"
      poster={!reducedMotion && !paused && visible ? `/effects/${name}.webp` : undefined}
      aria-hidden="true"
      hidden={reducedMotion || paused}
    />
  )
}

export default SceneEffect

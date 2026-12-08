import { useEffect, useState } from 'react'
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion'

interface LoadingScreenProps {
  onComplete: () => void
}

const LoadingScreen = ({ onComplete }: LoadingScreenProps) => {
  const [visible, setVisible] = useState(true)
  const [progress, setProgress] = useState(0)
  const reducedMotion = useReducedMotion()

  useEffect(() => {
    let frame: number
    let start: number | undefined
    const duration = reducedMotion ? 120 : 600
    const tick = (now: number) => {
      start ??= now
      const next = Math.min(100, Math.floor(((now - start) / duration) * 100))
      setProgress(next)
      if (next < 100) {
        frame = window.requestAnimationFrame(tick)
      } else {
        setVisible(false)
        onComplete()
      }
    }
    frame = window.requestAnimationFrame(tick)
    return () => {
      window.cancelAnimationFrame(frame)
    }
  }, [onComplete, reducedMotion])

  return (
    <AnimatePresence>
      {visible && (
        <motion.div initial={{ opacity: 1 }} exit={{ opacity: 0 }}
          transition={{ duration: reducedMotion ? 0 : 0.15 }}
          className="fixed inset-0 z-[100] flex flex-col justify-between bg-bg p-7 text-text-primary sm:p-12"
          role="status" aria-label="Loading portfolio"
        >
          <p className="text-sm font-semibold tracking-[0.25em]">MURGUY</p>
          <div aria-hidden="true" className="mx-auto w-full max-w-4xl">
            <p className="font-display text-[clamp(4rem,14vw,10rem)] italic leading-none">
              Portfolio<span className="text-accent">.</span>
            </p>
            <div className="mt-10 flex justify-between text-xs uppercase tracking-widest text-muted">
              <span>Loading portfolio</span>
              <span className="tabular-nums">{String(progress).padStart(3, '0')}</span>
            </div>
            <div className="mt-4 h-px bg-stroke">
              <div className="h-full origin-left bg-[image:var(--accent-gradient)]" style={{ transform: `scaleX(${progress / 100})` }} />
            </div>
          </div>
          <p className="text-xs text-muted">Dhimas Nurhanindya Putra</p>
        </motion.div>
      )}
    </AnimatePresence>
  )
}

export default LoadingScreen

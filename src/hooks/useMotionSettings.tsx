import { createContext, useCallback, useContext, useEffect, useMemo, useState, useSyncExternalStore } from 'react'
import type { ReactNode } from 'react'

const query = '(prefers-reduced-motion: reduce)'
const subscribe = (callback: () => void) => {
  const media = window.matchMedia(query)
  media.addEventListener('change', callback)
  return () => media.removeEventListener('change', callback)
}
const snapshot = () => window.matchMedia(query).matches

interface MotionSettings {
  paused: boolean
  reducedMotion: boolean
  toggleMotion: () => void
}

const MotionContext = createContext<MotionSettings | null>(null)

export function MotionSettingsProvider({ children }: { children: ReactNode }) {
  const [paused, setPaused] = useState(false)
  const reducedMotion = useSyncExternalStore(subscribe, snapshot, () => true)
  const toggleMotion = useCallback(() => { if (!snapshot()) setPaused(value => !value) }, [])

  useEffect(() => {
    document.body.dataset.motionPaused = String(paused)
    document.body.dataset.reducedMotion = String(reducedMotion)
    return () => {
      delete document.body.dataset.motionPaused
      delete document.body.dataset.reducedMotion
    }
  }, [paused, reducedMotion])

  const value = useMemo(() => ({ paused, reducedMotion, toggleMotion }), [paused, reducedMotion, toggleMotion])
  return <MotionContext.Provider value={value}>{children}</MotionContext.Provider>
}

export function useMotionSettings() {
  const settings = useContext(MotionContext)
  if (!settings) throw new Error('Motion controls require MotionSettingsProvider')
  return settings
}

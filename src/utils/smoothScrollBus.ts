import type Lenis from 'lenis'

export type FrameTickCallback = (now: number, scrolled: boolean) => void

let lenisInstance: Lenis | null = null
let driving = false
const listeners = new Set<FrameTickCallback>()

export function getLenis(): Lenis | null {
  return lenisInstance
}

export function setLenis(instance: Lenis | null) {
  lenisInstance = instance
}

export function isSmoothScrollDriving(): boolean {
  return driving
}

export function setSmoothScrollDriving(active: boolean) {
  driving = active
}

export function subscribeFrameTick(cb: FrameTickCallback): () => void {
  listeners.add(cb)
  return () => {
    listeners.delete(cb)
  }
}

export function notifyFrameTick(now: number, scrolled: boolean) {
  for (const cb of listeners) {
    cb(now, scrolled)
  }
}

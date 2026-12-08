export type HoverCursorType = 'circle-black' | 'circle-white' | 'arrow' | 'arrow-external' | null

const VALID_CURSORS = new Set<Exclude<HoverCursorType, null>>([
  'circle-black',
  'circle-white',
  'arrow',
  'arrow-external'
])

export function resolveCursorType(
  element: Pick<Element, 'getAttribute' | 'parentElement'> | null,
  hovering3D: boolean
): HoverCursorType {
  if (hovering3D) return 'circle-black'
  let current = element
  while (current) {
    const value = current.getAttribute('data-cursor')
    if (
      value === 'circle-black' ||
      value === 'circle-white' ||
      value === 'arrow' ||
      value === 'arrow-external'
    ) {
      if (VALID_CURSORS.has(value)) return value
    }
    current = current.parentElement
  }
  return null
}

export function stepCursorPosition(
  current: number,
  target: number,
  deltaMs: number,
  snap: boolean
): number {
  if (snap) return target
  const clamped = Math.min(Math.max(deltaMs, 1), 64)
  const factor = 1 - Math.pow(0.9, clamped / 16.6667)
  return current + (target - current) * factor
}

export interface AboutParticle {
  nx: number
  ny: number
  depth: number
  size: number
  length: number
  kind: 'dot' | 'dash'
  phase: number
  driftSpeed: number
  color: string
  baseAlpha: number
}

export interface ParticlePointer {
  x: number
  y: number
  strength: number
  radius: number
}

export interface ParticleState {
  x: number
  y: number
  angle: number
  radius: number
  length: number
  alpha: number
  glow: number
}

export const ANTIGRAVITY_PALETTE = [
  '#7FC4FF',
  '#A9DAFF',
  '#DCEEFF',
  '#5A96FF',
  '#8EA8FF',
  '#6FE3FF',
  '#C4D8FF',
] as const

function mulberry32(seed: number) {
  let state = seed >>> 0
  return () => {
    state = (state + 0x6d2b79f5) | 0
    let t = Math.imul(state ^ (state >>> 15), 1 | state)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

export function computeParticleCount(width: number, height: number): number {
  const area = Math.max(1, width) * Math.max(1, height)
  return Math.max(150, Math.min(540, Math.round(area / 2500)))
}

export function createParticleField(width: number, height: number, seed = 42): AboutParticle[] {
  const count = computeParticleCount(width, height)
  const rand = mulberry32(seed)
  const aspect = Math.max(0.25, Math.min(4, Math.max(1, width) / Math.max(1, height)))
  const cols = Math.max(1, Math.round(Math.sqrt(count * aspect)))
  const rows = Math.max(1, Math.ceil(count / cols))
  const totalCells = cols * rows
  const indices = Array.from({ length: totalCells }, (_, i) => i)

  for (let i = totalCells - 1; i > 0; i--) {
    const j = Math.floor(rand() * (i + 1))
    const tmp = indices[i]
    indices[i] = indices[j]
    indices[j] = tmp
  }

  const particles: AboutParticle[] = []
  for (let i = 0; i < count; i++) {
    const cell = indices[i]
    const col = cell % cols
    const row = Math.floor(cell / cols)
    const nx = Math.max(0, Math.min(1, (col + 0.5 + (rand() - 0.5) * 0.84) / cols))
    const ny = Math.max(0, Math.min(1, (row + 0.5 + (rand() - 0.5) * 0.84) / rows))
    const depth = 0.45 + rand() * 0.55
    const kind: AboutParticle['kind'] = rand() < 0.58 ? 'dot' : 'dash'
    const size = kind === 'dot' ? 1.05 + rand() * 1.3 : 1.15 + rand() * 0.7
    const length = kind === 'dash' ? 3.6 + rand() * 4.0 : 0
    const phase = rand() * Math.PI * 2
    const driftSpeed = 0.008 + rand() * 0.014
    const color = ANTIGRAVITY_PALETTE[Math.floor(rand() * ANTIGRAVITY_PALETTE.length)]
    const baseAlpha = (0.24 + rand() * 0.48) * (0.72 + depth * 0.28)

    particles.push({
      nx,
      ny,
      depth,
      size,
      length,
      kind,
      phase,
      driftSpeed,
      color,
      baseAlpha,
    })
  }

  return particles
}

export function stepParticle(
  particle: AboutParticle,
  time: number,
  width: number,
  height: number,
  pointer: ParticlePointer,
  out: ParticleState = { x: 0, y: 0, angle: 0, radius: 0, length: 0, alpha: 0, glow: 0 },
): ParticleState {
  const wy = (((particle.ny - time * particle.driftSpeed * particle.depth) % 1) + 1) % 1
  const waveA = Math.sin(particle.nx * 5.6 + time * 0.55 + particle.phase * 0.4)
  const waveB = Math.cos(wy * 4.8 - time * 0.42 + particle.phase * 0.6)
  const waveC = Math.sin(particle.nx * 3.1 - wy * 2.7 + time * 0.34)

  let x = particle.nx * width + (waveB * 14 + waveC * 8) * particle.depth
  let y = wy * height + (waveA * 12 - waveC * 6) * particle.depth
  const flowVx = waveB * 0.75 + waveC * 0.35
  const flowVy = waveA * 0.55 - 0.85
  let angle = Math.atan2(flowVy, flowVx)
  let glow = 0

  if (pointer.strength > 0.001) {
    const dx = x - pointer.x
    const dy = y - pointer.y
    const dist = Math.hypot(dx, dy)
    if (dist < pointer.radius && dist > 0.001) {
      const norm = 1 - dist / pointer.radius
      const ease = norm * norm * (3 - 2 * norm) * pointer.strength
      const ux = dx / dist
      const uy = dy / dist
      const push = ease * 32 * particle.depth
      const swirl = ease * 16 * particle.depth
      x += ux * push - uy * swirl
      y += uy * push + ux * swirl

      const baseDirX = Math.cos(angle)
      const baseDirY = Math.sin(angle)
      const swirlDirX = ux - uy * 0.55
      const swirlDirY = uy + ux * 0.55
      angle = Math.atan2(
        baseDirY * (1 - ease) + swirlDirY * ease,
        baseDirX * (1 - ease) + swirlDirX * ease,
      )
      glow = ease
    }
  }

  const twinkle = 0.72 + 0.28 * Math.sin(time * (1.3 + particle.depth * 0.9) + particle.phase)
  out.x = x
  out.y = y
  out.angle = angle
  out.radius = particle.size * (1 + glow * 0.45)
  out.length = particle.length * (1 + glow * 0.55)
  out.alpha = Math.min(0.96, particle.baseAlpha * twinkle + glow * 0.45)
  out.glow = glow
  return out
}

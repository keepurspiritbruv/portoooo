import test from 'node:test'
import assert from 'node:assert/strict'
import { computeParticleCount, createParticleField, stepParticle } from '../src/utils/aboutParticles.ts'

test('computeParticleCount scales proportionally and clamps between 150 and 540', () => {
  assert.equal(computeParticleCount(320, 480), 150)
  assert.equal(computeParticleCount(1440, 900), 518)
  assert.equal(computeParticleCount(3840, 2160), 540)
})

test('createParticleField populates all four quadrants evenly and deterministically', () => {
  const fieldA = createParticleField(1440, 900, 42)
  const fieldB = createParticleField(1440, 900, 42)
  assert.deepEqual(fieldA, fieldB)
  assert.equal(fieldA.length, 518)

  const quadrants = [0, 0, 0, 0]
  for (const p of fieldA) {
    const qx = p.nx < 0.5 ? 0 : 1
    const qy = p.ny < 0.5 ? 0 : 2
    quadrants[qx + qy]++
  }
  for (const count of quadrants) {
    assert.ok(count > fieldA.length * 0.15, `expected balanced quadrant distribution, got ${count}/${fieldA.length}`)
  }
})

test('stepParticle drifts with time and displaces/glows inside pointer halo only', () => {
  const field = createParticleField(1200, 800, 7)
  const p = field[0]
  const idle = { x: 0, y: 0, strength: 0, radius: 180 }

  const s0 = stepParticle(p, 0, 1200, 800, idle)
  const s1 = stepParticle(p, 2.5, 1200, 800, idle)
  assert.notEqual(s0.y, s1.y)
  assert.equal(s0.glow, 0)

  const nearPointer = { x: s0.x + 25, y: s0.y + 15, strength: 1, radius: 180 }
  const pushed = stepParticle(p, 0, 1200, 800, nearPointer)
  assert.ok(pushed.glow > 0.2)
  assert.ok(pushed.alpha > s0.alpha)
  assert.ok(Math.hypot(pushed.x - s0.x, pushed.y - s0.y) > 2)

  const farPointer = { x: s0.x + 600, y: s0.y + 400, strength: 1, radius: 180 }
  const untouched = stepParticle(p, 0, 1200, 800, farPointer)
  assert.equal(untouched.glow, 0)
  assert.equal(untouched.x, s0.x)
  assert.equal(untouched.y, s0.y)
})

import test from 'node:test'
import assert from 'node:assert/strict'
import { resolveCursorType, stepCursorPosition } from '../src/utils/hoverCursor.ts'

function fakeNode(cursor, parent = null) {
  return {
    parentElement: parent,
    getAttribute(name) {
      return name === 'data-cursor' ? cursor : null
    }
  }
}

test('resolveCursorType walks up ancestors and prioritizes 3D character hover', () => {
  const card = fakeNode('arrow-external')
  const img = fakeNode(null, card)
  assert.equal(resolveCursorType(img, false), 'arrow-external')
  assert.equal(resolveCursorType(img, true), 'circle-black')
  assert.equal(resolveCursorType(fakeNode('invalid-value'), false), null)
  assert.equal(resolveCursorType(null, false), null)
})

test('stepCursorPosition snaps on first reveal/reduced motion and lerps smoothly otherwise', () => {
  assert.equal(stepCursorPosition(10, 200, 16.6667, true), 200)
  const stepped = stepCursorPosition(0, 100, 16.6667, false)
  assert.ok(stepped > 9.9 && stepped < 10.1)
})

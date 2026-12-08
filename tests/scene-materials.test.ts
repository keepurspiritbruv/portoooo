import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import { createPalette } from '../src/components/spatial/geometry.ts';

test('each scene owns and releases its PBR textures without disposing another scene', (context) => {
  const originalWindow = globalThis.window;
  const originalImage = globalThis.Image;
  Object.assign(globalThis, { window: {}, Image: class {} });
  context.after(() => {
    if (originalWindow === undefined) delete (globalThis as Record<string, unknown>).window;
    else globalThis.window = originalWindow;
    if (originalImage === undefined) delete (globalThis as Record<string, unknown>).Image;
    else globalThis.Image = originalImage;
  });
  context.mock.method(THREE.TextureLoader.prototype, 'load', () => new THREE.Texture());
  const first = createPalette('#2C4983', '#E8EFF9', '#203B70');
  const second = createPalette('#2C4983', '#E8EFF9', '#203B70');
  assert.notEqual(first.colors.tee.normalMap, second.colors.tee.normalMap);
  const firstDispose = context.mock.fn();
  const secondDispose = context.mock.fn();
  first.colors.tee.normalMap!.addEventListener('dispose', firstDispose);
  second.colors.tee.normalMap!.addEventListener('dispose', secondDispose);
  first.disposeTextures();
  first.disposeTextures();
  assert.equal(firstDispose.mock.callCount(), 1);
  assert.equal(secondDispose.mock.callCount(), 0);
  second.disposeTextures();
  assert.equal(secondDispose.mock.callCount(), 1);
});

import test from 'node:test';
import assert from 'node:assert/strict';
import { scanOpacity, advanceWave, startWave, aboutScanProgress } from '../src/components/spatial/scene-math.ts';

test('scan fully removes every body surface centrally and restores both ends', () => {
  assert.equal(scanOpacity(0), 1);
  assert.equal(scanOpacity(.5), 0);
  assert.equal(scanOpacity(.62), 0);
  assert.equal(scanOpacity(1), 1);
  assert.equal(scanOpacity(-2), 1);
  assert.equal(scanOpacity(3), 1);
});

test('wave lasts two active seconds, ignores repeat and freezes while paused', () => {
  assert.equal(startWave(2), 0);
  assert.equal(startWave(.8), .8);
  assert.equal(advanceWave(.8, 1, true), .8);
  assert.equal(advanceWave(1.95, .1, false), 2);
  assert.equal(startWave(advanceWave(1.95, .1, false)), 0);
});

test('scan timing follows stable section bounds through its sticky travel', () => {
  const opacityAt = (scroll: number) => scanOpacity(aboutScanProgress(scroll, 1200, 1800, 1000));
  assert.equal(opacityAt(1000), 1);
  assert.equal(opacityAt(1500), 0);
  assert.equal(opacityAt(2200), 1);
});

test('reduced motion keeps the About character opaque at every scroll position', () => {
  for (const progress of [0, .3, .5, .7, 1]) {
    assert.equal(scanOpacity(progress, true), 1);
  }
});

import test from 'node:test';
import assert from 'node:assert/strict';
import {
  scanOpacity,
  aboutScanProgress,
  heroRoomOpacity,
  pausedAboutFade,
  pausedHeroFade,
  aboutAccessoryFade,
  scanRingFade,
  aboutStageExitFade,
  contactSceneFade,
} from '../src/components/spatial/scene-math.ts';

test('scan fully removes every body surface centrally and restores both ends', () => {
  assert.equal(scanOpacity(0), 1);
  assert.equal(scanOpacity(.5), 0);
  assert.equal(scanOpacity(.62), 0);
  assert.equal(scanOpacity(1), 1);
  assert.equal(scanOpacity(-2), 1);
  assert.equal(scanOpacity(3), 1);
});

test('hero room starts fading immediately on first scroll and completes by ~200-240px', () => {
  assert.equal(heroRoomOpacity(0, 1000), 1);
  assert.equal(heroRoomOpacity(-20, 1000), 1);
  assert.ok(heroRoomOpacity(1, 1000) < 1);
  assert.equal(heroRoomOpacity(120, 1000), 0.5);
  assert.equal(heroRoomOpacity(240, 1000), 0);
  assert.equal(heroRoomOpacity(500, 1000), 0);
  assert.equal(heroRoomOpacity(200, 800), 0);
  assert.equal(heroRoomOpacity(140, 400), 0);
});

test('paused Hero and About fades meet at 0 for bi-directional fade-in and fade-out', () => {
  assert.equal(pausedHeroFade(900, 1000), 1);
  assert.equal(pausedHeroFade(700, 1000), 1);
  assert.equal(pausedHeroFade(580, 1000), 0.5);
  assert.equal(pausedHeroFade(460, 1000), 0);
  assert.equal(pausedAboutFade(460, 1000), 0);
  assert.equal(pausedAboutFade(290, 1000), 0.5);
  assert.equal(pausedAboutFade(120, 1000), 1);
  assert.equal(pausedAboutFade(0, 1000), 1);
  assert.equal(pausedAboutFade(-900, 1000, 660), 1);
  assert.equal(pausedAboutFade(-900, 1000, 440), 0.5);
  assert.equal(pausedAboutFade(-900, 1000, 220), 0);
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

test('About accessory, scan ring, bottom exit, and Contact fades transition smoothly from 0 to 1 and back', () => {
  assert.equal(aboutAccessoryFade(0.48, 0.48, 0.36), 0);
  assert.ok(Math.abs(aboutAccessoryFade(0.66, 0.48, 0.36) - 0.5) < 1e-12);
  assert.equal(aboutAccessoryFade(0.84, 0.48, 0.36), 1);

  assert.equal(scanRingFade(0), 0);
  assert.ok(Math.abs(scanRingFade(0.07) - 0.5) < 1e-12);
  assert.equal(scanRingFade(0.5), 1);
  assert.ok(Math.abs(scanRingFade(0.93) - 0.5) < 1e-12);
  assert.equal(scanRingFade(1), 0);

  assert.equal(aboutStageExitFade(700, 1000), 1);
  assert.equal(aboutStageExitFade(470, 1000), 0.5);
  assert.equal(aboutStageExitFade(240, 1000), 0);

  assert.equal(contactSceneFade(1000, 1400, 1000), 0);
  assert.equal(contactSceneFade(740, 1140, 1000), 0.5);
  assert.equal(contactSceneFade(520, 920, 1000), 1);
  assert.equal(contactSceneFade(-180, 220, 1000), 0.5);
  assert.equal(contactSceneFade(-340, 60, 1000), 0);
});

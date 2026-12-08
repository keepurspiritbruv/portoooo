export const clamp = (value: number, min = 0, max = 1) => Math.min(max, Math.max(min, value));
export const smooth = (value: number) => {
  const t = clamp(value);
  return t * t * t * (t * (t * 6 - 15) + 10);
};

export function scanOpacity(progress: number, reducedMotion = false) {
  if (reducedMotion) return 1;
  const p = clamp(progress);
  return 1 - smooth(p / .32) * (1 - smooth((p - .7) / .3));
}

export function aboutScanProgress(scroll: number, sectionTop: number, sectionHeight: number, viewportHeight: number) {
  return clamp((scroll - sectionTop + viewportHeight * .2) / Math.max(viewportHeight * .65, sectionHeight - viewportHeight * .8));
}

export function aboutAccessoryFade(progress: number, start: number, span: number) {
  return smooth(clamp((progress - start) / Math.max(0.01, span)));
}

export function scanRingFade(aboutProgress: number) {
  return smooth(clamp(aboutProgress / 0.14)) * smooth(clamp((1 - aboutProgress) / 0.14));
}

export function aboutStageExitFade(aboutBottom: number, viewportHeight: number) {
  return smooth(clamp((aboutBottom - viewportHeight * 0.24) / Math.max(1, viewportHeight * 0.46)));
}

export function contactSceneFade(slotTop: number, slotBottom: number, viewportHeight: number) {
  const enter = smooth(clamp((viewportHeight * 0.96 - slotTop) / Math.max(1, viewportHeight * 0.44)));
  const exit = smooth(clamp((slotBottom - viewportHeight * 0.06) / Math.max(1, viewportHeight * 0.32)));
  return enter * exit;
}

export function heroRoomOpacity(scrollY: number, viewportHeight: number) {
  return 1 - smooth(scrollY / Math.max(140, Math.min(viewportHeight * 0.25, 240)));
}

export const PAUSED_HERO_ABOUT_HANDOFF = 0.46;

export function pausedHeroFade(aboutTop: number, viewportHeight: number) {
  return smooth(clamp((aboutTop - viewportHeight * PAUSED_HERO_ABOUT_HANDOFF) / Math.max(1, viewportHeight * 0.24)));
}

export function pausedAboutFade(aboutTop: number, viewportHeight: number, aboutBottom?: number) {
  const enter = smooth(clamp((viewportHeight * PAUSED_HERO_ABOUT_HANDOFF - aboutTop) / Math.max(1, viewportHeight * 0.34)));
  if (aboutBottom === undefined) return enter;
  const exit = smooth(clamp((aboutBottom - viewportHeight * 0.22) / Math.max(1, viewportHeight * 0.44)));
  return enter * exit;
}

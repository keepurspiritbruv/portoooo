export const clamp = (value: number, min = 0, max = 1) => Math.min(max, Math.max(min, value));
export const smooth = (value: number) => { const t = clamp(value); return t * t * (3 - 2 * t); };

export function scanOpacity(progress: number, reducedMotion = false) {
  if (reducedMotion) return 1;
  const p = clamp(progress);
  return 1 - smooth(p / .32) * (1 - smooth((p - .7) / .3));
}

// An active wave cannot restart or accumulate; two active seconds always completes it.
export const startWave = (elapsed: number) => elapsed >= 2 ? 0 : elapsed;
export const advanceWave = (elapsed: number, delta: number, paused: boolean) =>
  paused ? elapsed : clamp(elapsed + Math.max(0, delta), 0, 2);

export function aboutScanProgress(scroll: number, sectionTop: number, sectionHeight: number, viewportHeight: number) {
  return clamp((scroll - sectionTop + viewportHeight * .2) / Math.max(viewportHeight * .65, sectionHeight - viewportHeight * .8));
}

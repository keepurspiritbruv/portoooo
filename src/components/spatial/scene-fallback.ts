import heroImage from '../../assets/scenes/v2-hero-workspace.webp';
import aboutImage from '../../assets/scenes/v2-about-before.webp';
import contactImage from '../../assets/scenes/v2-contact-idle.webp';

type Options = { paused: boolean; reducedMotion: boolean };
const images = { hero: heroImage, about: aboutImage, contact: contactImage };

export function createSceneFallback(host: HTMLElement, initialOptions: Options) {
  let options = initialOptions;
  let disposed = false;
  let greetingTimer = 0;
  let greetingRemaining = 0;
  let greetingStarted = 0;
  const image = document.createElement('img');
  image.className = 'portfolio-scene-fallback';
  image.alt = '';
  image.decoding = 'async';
  Object.assign(image.style, { position: 'absolute', objectFit: 'contain' });
  host.replaceChildren(image);
  host.dataset.webgl = 'unavailable';

  function notifyWave(waving: boolean) {
    window.dispatchEvent(new CustomEvent('portfolio:wave-state', { detail: { waving } }));
  }

  function pauseGreeting() {
    if (!greetingTimer) return;
    clearTimeout(greetingTimer);
    greetingTimer = 0;
    greetingRemaining = Math.max(0, greetingRemaining - (performance.now() - greetingStarted));
  }

  function resumeGreeting() {
    if (greetingTimer || !greetingRemaining || options.paused) return;
    greetingStarted = performance.now();
    greetingTimer = window.setTimeout(() => {
      greetingTimer = 0;
      greetingRemaining = 0;
      notifyWave(false);
    }, greetingRemaining);
  }

  function wave() {
    if (disposed || options.paused || greetingRemaining || host.dataset.stage !== 'contact') return;
    greetingRemaining = 2000;
    notifyWave(true);
    resumeGreeting();
  }

  function update() {
    if (disposed) return;
    const slots = Object.entries(images).flatMap(([stage, src]) => {
      const element = document.querySelector(`[data-scene-slot="${stage}"]`);
      if (!element) return [];
      const rect = element.getBoundingClientRect();
      const visibleHeight = Math.min(rect.bottom, innerHeight) - Math.max(rect.top, 0);
      return visibleHeight > 0 ? [{ stage, src, rect, visibleHeight }] : [];
    });
    const slot = slots.sort((a, b) => b.visibleHeight - a.visibleHeight)[0];
    host.style.visibility = slot && !document.hidden ? 'visible' : 'hidden';
    host.dataset.stage = slot?.stage ?? 'none';
    if (slot) {
      if (image.getAttribute('src') !== slot.src) image.src = slot.src;
      Object.assign(image.style, {
        left: `${slot.rect.left}px`, top: `${slot.rect.top}px`,
        width: `${slot.rect.width}px`, height: `${slot.rect.height}px`,
      });
    }
  }

  const resizeObserver = new ResizeObserver(update);
  for (const slot of document.querySelectorAll('[data-scene-slot]')) resizeObserver.observe(slot);
  window.addEventListener('scroll', update, { passive: true });
  window.addEventListener('resize', update);
  document.addEventListener('visibilitychange', update);
  window.addEventListener('portfolio:wave', wave);
  document.fonts.ready.then(() => { if (!disposed) update(); });
  update();

  return {
    setOptions(next: Options) {
      if (next.paused) pauseGreeting();
      options = next;
      resumeGreeting();
      update();
    },
    dispose() {
      disposed = true;
      pauseGreeting();
      if (greetingRemaining) notifyWave(false);
      window.removeEventListener('portfolio:wave', wave);
      resizeObserver.disconnect();
      window.removeEventListener('scroll', update);
      window.removeEventListener('resize', update);
      document.removeEventListener('visibilitychange', update);
      host.replaceChildren();
    },
  };
}

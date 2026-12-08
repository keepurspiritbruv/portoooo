import { useEffect, useRef } from 'react';
import type { SceneController } from './scene-engine';
import { createSceneFallback } from './scene-fallback';

export type PortfolioSceneProps = {
  paused: boolean;
  reducedMotion: boolean;
  theme: 'light' | 'dark';
  onToggleTheme: () => void;
};

export default function PortfolioScene({ paused, reducedMotion, theme, onToggleTheme }: PortfolioSceneProps) {
  const host = useRef<HTMLDivElement>(null);
  const controller = useRef<SceneController | null>(null);
  const settings = useRef({ paused, reducedMotion, theme, onToggleTheme });

  useEffect(() => {
    let disposed = false;
    void import('./scene-engine').then(({ createScene }) => {
      if (!disposed && host.current) controller.current = createScene(host.current, settings.current);
    }).catch(() => {
      if (!disposed && host.current) controller.current = createSceneFallback(host.current, settings.current);
    });
    return () => { disposed = true; controller.current?.dispose(); controller.current = null; };
  }, []);

  useEffect(() => {
    settings.current = { paused, reducedMotion, theme, onToggleTheme };
    controller.current?.setOptions(settings.current);
  }, [paused, reducedMotion, theme, onToggleTheme]);

  return <div ref={host} className="portfolio-scene"
    style={{ position: 'fixed', inset: 0, pointerEvents: 'none', overflow: 'hidden' }} />;
}

import { useEffect } from 'react';

/** Lightweight global pointer lighting. Updates CSS variables without React renders. */
export default function MaatramPointerEffects() {
  useEffect(() => {
    const root = document.documentElement;
    const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    const coarse = window.matchMedia?.('(pointer: coarse)').matches;
    if (reduced || coarse) return undefined;
    let frame = 0; let px = 50; let py = 35;
    const update = (event) => {
      px = (event.clientX / Math.max(window.innerWidth, 1)) * 100;
      py = (event.clientY / Math.max(window.innerHeight, 1)) * 100;
      if (frame) return;
      frame = window.requestAnimationFrame(() => {
        root.style.setProperty('--mx-pointer-x', `${px}%`);
        root.style.setProperty('--mx-pointer-y', `${py}%`);
        root.style.setProperty('--mx-pointer-opacity', '1'); frame = 0;
      });
    };
    const leave = () => root.style.setProperty('--mx-pointer-opacity', '0.45');
    window.addEventListener('pointermove', update, { passive: true });
    window.addEventListener('pointerout', leave, { passive: true });
    return () => {
      window.removeEventListener('pointermove', update); window.removeEventListener('pointerout', leave);
      if (frame) window.cancelAnimationFrame(frame);
      root.style.removeProperty('--mx-pointer-x'); root.style.removeProperty('--mx-pointer-y');
      root.style.removeProperty('--mx-pointer-opacity');
    };
  }, []);
  return <div className="mx-global-pointer-aura" aria-hidden="true" />;
}

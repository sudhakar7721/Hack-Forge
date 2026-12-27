import React, { useEffect, useRef } from 'react';
import { useReducedMotion } from 'framer-motion';

const CARD_SELECTOR = [
  '.stat-card',
  '.quick-card',
  '.student-feature',
  '.mentor-kpi',
  '.cza-metric',
  '.cza-zone-card',
  '.career-snapshot',
  '.career-links-panel',
  '.cg-opportunity-card',
  '.community-post',
  '.special-team-card',
  '.volunteer-card',
  '.super-approval-card',
  '.info-card',
  '.academic-summary > div',
  '.profile-field',
  '.profile-item',
  '.report-grid > div',
  '.conversion-record',
  '.notification-item',
  '.module-line',
].join(',');

const SURFACE_SELECTOR = [
  '.panel',
  '.cgpa-panel',
  '.career-completion-panel',
  '.career-form',
  '.inline-compose',
  '.assign-form',
  '.mentor-card',
  '.modal',
  '.apple-toast',
].join(',');

const BUTTON_SELECTOR = 'button, [role="button"], .primary-btn, .outline-btn, .cza-approve-button, .m-btn, .dock-item';
const INTERACTIVE_SELECTOR = 'a, button, [role="button"], summary, .dock-item, .stat-card, .quick-card, .student-feature';
const NATIVE_INPUT_SELECTOR = 'input, textarea, select, option, [contenteditable="true"]';

export default function MaatramPointerEngine() {
  const reduceMotion = useReducedMotion();
  const cursorRef = useRef(null);
  const trailRef = useRef(null);
  const burstRef = useRef(null);
  const isCoarse =
    typeof window !== 'undefined' && window.matchMedia?.('(pointer: coarse)').matches;

  useEffect(() => {
    if (typeof window === 'undefined' || reduceMotion || isCoarse) return undefined;

    let rafId = 0;
    let targetX = -100;
    let targetY = -100;
    let prevX = -100;
    let trailX = -100;
    let trailY = -100;
    let lastTarget = null;
    let visible = false;
    let activeCard = null;
    let activeCardRect = null;
    let activeSurface = null;
    let activeSurfaceRect = null;
    let burstTimer = 0;

    const resetNode = (el, cls) => {
      if (!el) return;
      el.style.removeProperty('--mx');
      el.style.removeProperty('--my');
      el.style.removeProperty('--msx');
      el.style.removeProperty('--msy');
      el.classList.remove(cls);
    };

    const applyPointerCoords = (el, rect, cls) => {
      if (!rect || rect.width <= 0 || rect.height <= 0) return;
      const px = Math.min(1, Math.max(0, (targetX - rect.left) / rect.width));
      const py = Math.min(1, Math.max(0, (targetY - rect.top) / rect.height));
      el.style.setProperty('--mx', `${(px * 100).toFixed(1)}%`);
      el.style.setProperty('--my', `${(py * 100).toFixed(1)}%`);
      el.style.setProperty('--msx', `${((0.5 - px) * 14).toFixed(1)}px`);
      el.style.setProperty('--msy', `${((0.5 - py) * 12 + 8).toFixed(1)}px`);
      el.classList.add(cls);
    };

    const tick = () => {
      rafId = 0;
      const root = document.documentElement;
      root.style.setProperty('--mp-x', `${Math.round((targetX / Math.max(window.innerWidth, 1)) * 100)}%`);
      root.style.setProperty('--mp-y', `${Math.round((targetY / Math.max(window.innerHeight, 1)) * 100)}%`);

      if (!visible) {
        prevX = targetX;
        trailX = targetX;
        trailY = targetY;
        visible = true;
      } else {
        trailX += (targetX - trailX) * 0.28;
        trailY += (targetY - trailY) * 0.28;
      }

      const vx = Math.max(-12, Math.min(12, (targetX - prevX) * 0.65));
      prevX += (targetX - prevX) * 0.45;

      const el = lastTarget;
      const isNativeField = Boolean(el?.closest?.(NATIVE_INPUT_SELECTOR));
      const nextCard = !isNativeField ? (el?.closest?.(CARD_SELECTOR) || null) : null;
      const nextSurface = !isNativeField ? (el?.closest?.(SURFACE_SELECTOR) || null) : null;
      const isBtn = !isNativeField && Boolean(el?.closest?.(BUTTON_SELECTOR));
      const isInteractive = !isNativeField && Boolean(el?.closest?.(INTERACTIVE_SELECTOR));

      root.classList.toggle('maatram-has-custom-cursor', !isNativeField);

      if (cursorRef.current) {
        // 1:1 instant pointer tracking with zero lag
        cursorRef.current.style.setProperty('--cx', `${targetX}px`);
        cursorRef.current.style.setProperty('--cy', `${targetY}px`);
        cursorRef.current.style.setProperty('--ctilt', `${vx.toFixed(2)}deg`);
        cursorRef.current.classList.toggle('is-visible', !isNativeField);
        cursorRef.current.classList.toggle('is-hovering', isInteractive);
        cursorRef.current.classList.toggle('is-button', isBtn);
        cursorRef.current.classList.toggle('is-card', Boolean(nextCard));
      }

      if (trailRef.current) {
        trailRef.current.style.setProperty('--tx', `${trailX.toFixed(1)}px`);
        trailRef.current.style.setProperty('--ty', `${trailY.toFixed(1)}px`);
        trailRef.current.classList.toggle('is-visible', !isNativeField);
      }

      if (activeCard !== nextCard) {
        resetNode(activeCard, 'is-pointer-active');
        activeCard = nextCard;
        activeCardRect = activeCard ? activeCard.getBoundingClientRect() : null;
      }
      if (activeCard && activeCardRect) {
        applyPointerCoords(activeCard, activeCardRect, 'is-pointer-active');
      }

      if (activeSurface !== nextSurface) {
        resetNode(activeSurface, 'is-surface-lit');
        activeSurface = nextSurface;
        activeSurfaceRect = activeSurface ? activeSurface.getBoundingClientRect() : null;
      }
      if (activeSurface && activeSurfaceRect) {
        applyPointerCoords(activeSurface, activeSurfaceRect, 'is-surface-lit');
      }

      if (Math.abs(targetX - trailX) > 0.6 || Math.abs(targetY - trailY) > 0.6 || Math.abs(vx) > 0.25) {
        rafId = requestAnimationFrame(tick);
      }
    };

    const onPointerMove = (event) => {
      targetX = event.clientX;
      targetY = event.clientY;
      lastTarget = event.target;
      if (!rafId) rafId = requestAnimationFrame(tick);
    };

    const onPointerDown = (event) => {
      cursorRef.current?.classList.add('is-pressed');
      if (burstRef.current && !event.target?.closest?.(NATIVE_INPUT_SELECTOR)) {
        burstRef.current.style.setProperty('--bx', `${event.clientX}px`);
        burstRef.current.style.setProperty('--by', `${event.clientY}px`);
        burstRef.current.classList.remove('is-bursting');
        void burstRef.current.offsetWidth;
        burstRef.current.classList.add('is-bursting');
        clearTimeout(burstTimer);
        burstTimer = window.setTimeout(() => {
          burstRef.current?.classList.remove('is-bursting');
        }, 420);
      }
    };

    const onPointerUp = () => cursorRef.current?.classList.remove('is-pressed');

    const onPointerLeave = () => {
      if (rafId) {
        cancelAnimationFrame(rafId);
        rafId = 0;
      }
      visible = false;
      lastTarget = null;
      document.documentElement.classList.remove('maatram-has-custom-cursor');
      cursorRef.current?.classList.remove('is-visible', 'is-hovering', 'is-button', 'is-card', 'is-pressed');
      trailRef.current?.classList.remove('is-visible');
      resetNode(activeCard, 'is-pointer-active');
      resetNode(activeSurface, 'is-surface-lit');
      activeCard = null;
      activeCardRect = null;
      activeSurface = null;
      activeSurfaceRect = null;
    };

    window.addEventListener('pointermove', onPointerMove, { passive: true });
    window.addEventListener('pointerdown', onPointerDown, { passive: true });
    window.addEventListener('pointerup', onPointerUp, { passive: true });
    document.addEventListener('mouseleave', onPointerLeave, { passive: true });
    return () => {
      if (rafId) cancelAnimationFrame(rafId);
      clearTimeout(burstTimer);
      document.documentElement.classList.remove('maatram-has-custom-cursor');
      window.removeEventListener('pointermove', onPointerMove);
      window.removeEventListener('pointerdown', onPointerDown);
      window.removeEventListener('pointerup', onPointerUp);
      document.removeEventListener('mouseleave', onPointerLeave);
      resetNode(activeCard, 'is-pointer-active');
      resetNode(activeSurface, 'is-surface-lit');
    };
  }, [reduceMotion, isCoarse]);

  if (reduceMotion || isCoarse) return null;

  return (
    <>
      <div ref={trailRef} className="maatram-cap-trail" aria-hidden="true" />
      <div ref={burstRef} className="maatram-click-burst" aria-hidden="true">
        <span className="maatram-click-ripple" />
        <span className="maatram-click-dot d1" />
        <span className="maatram-click-dot d2" />
        <span className="maatram-click-dot d3" />
        <span className="maatram-click-dot d4" />
        <span className="maatram-click-dot d5" />
      </div>
      <div ref={cursorRef} className="maatram-cap-cursor" aria-hidden="true">
        <span className="maatram-cap-halo" />
        <span className="maatram-cap-disc">
          <svg className="maatram-cap-svg" viewBox="0 0 28 28" width="18" height="18">
            <path
              d="M14 5L3 10.5L14 16L25 10.5L14 5Z"
              fill="#101010"
              stroke="#101010"
              strokeWidth="1.2"
              strokeLinejoin="round"
            />
            <path
              d="M7.5 13.5V19C7.5 21 10.4 22.6 14 22.6C17.6 22.6 20.5 21 20.5 19V13.5"
              fill="#191919"
              stroke="#101010"
              strokeWidth="1.2"
              strokeLinecap="round"
            />
            <path d="M23.5 11.2V18.5" stroke="#101010" strokeWidth="1.5" strokeLinecap="round" />
            <circle cx="23.5" cy="19.5" r="1.4" fill="#101010" />
          </svg>
        </span>
      </div>
    </>
  );
}

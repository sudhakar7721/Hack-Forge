export const MAATRAM_EASE = [0.22, 1, 0.36, 1];

export const INTENSITY_SCALE = {
  subtle: { distance: 6, scale: 0.01, duration: 0.22, glow: 0.14 },
  medium: { distance: 12, scale: 0.025, duration: 0.3, glow: 0.24 },
  elevated: { distance: 20, scale: 0.04, duration: 0.38, glow: 0.36 },
};

const FAMILY_SPECS = [
  { family: '3d-pointer-interactions', kind: 'pointer', variants: ['lift-up', 'lift-micro', 'depth-press', 'proximity-raise', 'hover-float'] },
  { family: 'perspective-depth', kind: 'spatial', variants: ['stage-near', 'stage-mid', 'stage-far', 'layer-fore', 'layer-back'] },
  { family: 'dynamic-shadows', kind: 'shadow', variants: ['directional-soft', 'directional-deep', 'amber-ambient', 'emerald-ambient', 'reset-flat'] },
  { family: 'magnetic-hover', kind: 'magnetic', variants: ['btn-primary', 'btn-outline', 'icon-pull', 'pill-nudge', 'dock-pull'] },
  { family: 'pointer-spotlight', kind: 'spotlight', variants: ['gold-tight', 'gold-wide', 'warm-orange', 'ivory-soft', 'surface-wash'] },
  { family: 'surface-reflections', kind: 'reflection', variants: ['diagonal-sheen', 'top-edge-glint', 'glass-specular', 'button-sweep', 'card-sheen'] },
  { family: 'golden-borders', kind: 'border', variants: ['hairline-gold', 'active-aura', 'focus-ring', 'dashed-empty', 'selected-edge'] },
  { family: 'animated-gradients', kind: 'gradient', variants: ['hero-emerald', 'gold-bar', 'warm-ivory', 'dark-dock', 'sweep-beam'] },
  { family: 'glass-edge-lighting', kind: 'glass', variants: ['dock-frosted', 'card-ivory', 'panel-subtle', 'modal-overlay', 'toast-glass'] },
  { family: 'ambient-lighting', kind: 'ambient', variants: ['workspace-radial', 'hero-halo', 'cursor-halo', 'star-glow', 'badge-glow'] },
  { family: 'golden-particle-effects', kind: 'particle', variants: ['drift-slow', 'drift-diagonal', 'rise-soft', 'orbit-gentle', 'pulse-dust'] },
  { family: 'floating-stars', kind: 'star', variants: ['twinkle-4pt', 'twinkle-delayed', 'sparkle-corner', 'constellation-node', 'activation-burst'] },
  { family: 'interactive-background-layers', kind: 'background', variants: ['starfield-back', 'main-ambient', 'hero-depth-a', 'hero-depth-b', 'grid-calm'] },
  { family: 'cinematic-entrances', kind: 'motion', variants: ['fade-up', 'fade-down', 'fade-scale', 'slide-right', 'slide-left'] },
  { family: 'staggered-text-reveal', kind: 'stagger', variants: ['heading-fast', 'subtitle-follow', 'list-tight', 'list-relaxed', 'chip-cascade'] },
  { family: 'hero-object-motion', kind: 'hero3d', variants: ['cap-float', 'books-settle', 'alumni-orbit', 'admin-pillars', 'core-rings'] },
  { family: 'section-transitions', kind: 'transition', variants: ['stage-enter', 'stage-exit', 'tab-switch', 'drawer-slide', 'route-fade'] },
  { family: 'scroll-reveal', kind: 'viewport', variants: ['reveal-early', 'reveal-standard', 'reveal-deep', 'reveal-left', 'reveal-right'] },
  { family: 'dashboard-animations', kind: 'dashboard', variants: ['kpi-grid', 'shortcut-row', 'overview-panel', 'command-hero', 'approval-strip'] },
  { family: 'kpi-counters', kind: 'counter', variants: ['int-fast', 'int-smooth', 'decimal-cgpa', 'percent-bar', 'badge-count'] },
  { family: 'premium-data-panels', kind: 'panel', variants: ['ivory-elevated', 'gold-accented', 'comparison-box', 'summary-tile', 'detail-drawer'] },
  { family: 'profile-card-effects', kind: 'profile', variants: ['snapshot-card', 'links-panel', 'avatar-ring', 'completion-orb', 'badge-wall'] },
  { family: 'interactive-forms', kind: 'form', variants: ['input-focus', 'input-hover', 'input-invalid', 'submit-sweep', 'section-reveal'] },
  { family: 'table-highlight-effects', kind: 'table', variants: ['row-ivory', 'row-selected', 'cell-focus', 'header-sticky', 'container-lift'] },
  { family: 'chart-animations', kind: 'chart', variants: ['bar-grow', 'progress-fill', 'metric-reveal', 'tooltip-pop', 'axis-fade'] },
  { family: 'modal-transitions', kind: 'modal', variants: ['backdrop-fade', 'dialog-spring', 'drawer-rise', 'confirm-pop', 'close-rotate'] },
  { family: 'notification-animations', kind: 'toast', variants: ['toast-slide', 'alert-fade', 'unread-pulse', 'dismiss-out', 'banner-reveal'] },
  { family: 'loading-shimmer', kind: 'loader', variants: ['skeleton-bar', 'dot-pulse', 'card-placeholder', 'inline-busy', 'hero-fallback'] },
  { family: 'empty-state-animations', kind: 'empty', variants: ['icon-float', 'panel-fade', 'dashed-frame', 'cta-nudge', 'calm-placeholder'] },
  { family: 'advanced-spatial-motion', kind: 'spatial-motion', variants: ['dock-cosine', 'dock-pill-slide', 'cursor-follow', 'cursor-hover', 'cursor-press'] },
];

function buildMotionVariant(kind, variant, intensity = 'medium') {
  const cfg = INTENSITY_SCALE[intensity] || INTENSITY_SCALE.medium;
  if (kind === 'motion' || kind === 'transition' || kind === 'viewport') {
    const dirX = variant.includes('left') ? -cfg.distance : variant.includes('right') ? cfg.distance : 0;
    const dirY = variant.includes('down') ? -cfg.distance : variant.includes('exit') ? -cfg.distance / 2 : cfg.distance;
    return {
      initial: { opacity: 0, x: dirX, y: dirY, scale: variant.includes('scale') ? 1 - cfg.scale : 1 },
      animate: { opacity: 1, x: 0, y: 0, scale: 1 },
      exit: { opacity: 0, y: -Math.round(cfg.distance / 2) },
      transition: { duration: cfg.duration, ease: MAATRAM_EASE },
    };
  }
  if (kind === 'modal') {
    return {
      initial: { opacity: 0, scale: 1 - cfg.scale * 1.4, y: cfg.distance },
      animate: { opacity: 1, scale: 1, y: 0 },
      exit: { opacity: 0, scale: 1 - cfg.scale, y: Math.round(cfg.distance * 0.6) },
      transition: { duration: cfg.duration * 0.8, ease: MAATRAM_EASE },
    };
  }
  if (kind === 'stagger') {
    return {
      container: {
        hidden: {},
        visible: { transition: { staggerChildren: variant.includes('fast') ? 0.04 : 0.07 } },
      },
      item: {
        hidden: { opacity: 0, y: cfg.distance },
        visible: { opacity: 1, y: 0, transition: { duration: cfg.duration, ease: MAATRAM_EASE } },
      },
    };
  }
  return {
    intensity,
    duration: cfg.duration,
    ease: MAATRAM_EASE,
    glowOpacity: cfg.glow,
    liftPx: variant.includes('micro') ? -2 : -Math.round(cfg.distance / 3),
  };
}

export const MAATRAM_EFFECT_PRESETS = Object.freeze(
  FAMILY_SPECS.reduce((acc, spec, famIdx) => {
    spec.variants.forEach((variant, varIdx) => {
      const intensity = varIdx === 0 ? 'subtle' : varIdx === 4 ? 'elevated' : 'medium';
      const id = `${spec.family}:${variant}`;
      acc[id] = {
        id,
        index: famIdx * 5 + varIdx + 1,
        family: spec.family,
        variant,
        kind: spec.kind,
        intensity,
        reducedMotionSafe: true,
        config: buildMotionVariant(spec.kind, variant, intensity),
      };
    });
    return acc;
  }, {}),
);

export function getMaatramEffect(id, { intensity, duration, reducedMotion = false } = {}) {
  const base = MAATRAM_EFFECT_PRESETS[id] || MAATRAM_EFFECT_PRESETS['cinematic-entrances:fade-up'];
  if (reducedMotion) {
    return {
      ...base,
      config: {
        initial: false,
        animate: { opacity: 1, x: 0, y: 0, scale: 1 },
        transition: { duration: 0.01 },
      },
    };
  }
  const activeIntensity = intensity || base.intensity;
  const config = buildMotionVariant(base.kind, base.variant, activeIntensity);
  if (duration && config.transition) {
    config.transition = { ...config.transition, duration };
  }
  return { ...base, intensity: activeIntensity, config };
}

export function listEffectsByFamily(family) {
  return Object.values(MAATRAM_EFFECT_PRESETS).filter((preset) => preset.family === family);
}

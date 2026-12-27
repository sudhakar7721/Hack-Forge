# Maatram Centralized Effect Catalog (150 Presets · 30 Families)

Defined in `MaatramEffectPresets.js` (`MAATRAM_EFFECT_PRESETS`, `getMaatramEffect`, `listEffectsByFamily`) and integrated across `MaatramMotion.jsx`, `SectionStage.jsx`, `MaatramPointerEngine.jsx`, `MaatramVerticalDock.jsx`, `MaatramHero3D.jsx`, and `apple-maatram.css`.

| # | Effect Family | Presets (5 per family = 150 total) | Primary Integration |
|---|---|---|---|
| 1 | `3d-pointer-interactions` | `lift-up`, `lift-micro`, `depth-press`, `proximity-raise`, `hover-float` | `MaatramPointerEngine.jsx`, `Premium3DCard` |
| 2 | `perspective-depth` | `stage-near`, `stage-mid`, `stage-far`, `layer-fore`, `layer-back` | `SectionStage.jsx`, `apple-maatram.css` |
| 3 | `dynamic-shadows` | `directional-soft`, `directional-deep`, `amber-ambient`, `emerald-ambient`, `reset-flat` | `MaatramPointerEngine.jsx` (`--msx`, `--msy`) |
| 4 | `magnetic-hover` | `btn-primary`, `btn-outline`, `icon-pull`, `pill-nudge`, `dock-pull` | `MaatramPointerEngine.jsx` (`--mbx`, `--mby`) |
| 5 | `pointer-spotlight` | `gold-tight`, `gold-wide`, `warm-orange`, `ivory-soft`, `surface-wash` | `MaatramPointerEngine.jsx` (`--mx`, `--my`) |
| 6 | `surface-reflections` | `diagonal-sheen`, `top-edge-glint`, `glass-specular`, `button-sweep`, `card-sheen` | `apple-maatram.css` (Sections 19, 22, 23) |
| 7 | `golden-borders` | `hairline-gold`, `active-aura`, `focus-ring`, `dashed-empty`, `selected-edge` | `apple-maatram.css` (Sections 12, 18, 22) |
| 8 | `animated-gradients` | `hero-emerald`, `gold-bar`, `warm-ivory`, `dark-dock`, `sweep-beam` | `apple-maatram.css`, `SectionStage.jsx` |
| 9 | `glass-edge-lighting` | `dock-frosted`, `card-ivory`, `panel-subtle`, `modal-overlay`, `toast-glass` | `MaatramVerticalDock.jsx`, `apple-maatram.css` |
| 10 | `ambient-lighting` | `workspace-radial`, `hero-halo`, `cursor-halo`, `star-glow`, `badge-glow` | `MaatramPointerEngine.jsx`, `apple-maatram.css` |
| 11 | `golden-particle-effects` | `drift-slow`, `drift-diagonal`, `rise-soft`, `orbit-gentle`, `pulse-dust` | `GoldenStarfield` (`SectionStage.jsx`) |
| 12 | `floating-stars` | `twinkle-4pt`, `twinkle-delayed`, `sparkle-corner`, `constellation-node`, `activation-burst` | `GoldenStarfield` (`SectionStage.jsx`) |
| 13 | `interactive-background-layers` | `starfield-back`, `main-ambient`, `hero-depth-a`, `hero-depth-b`, `grid-calm` | `SectionStage.jsx`, `WorkspacePage.jsx` |
| 14 | `cinematic-entrances` | `fade-up`, `fade-down`, `fade-scale`, `slide-right`, `slide-left` | `MaatramMotion.jsx` (`AnimatedSection`) |
| 15 | `staggered-text-reveal` | `heading-fast`, `subtitle-follow`, `list-tight`, `list-relaxed`, `chip-cascade` | `StaggerContainer`, `StaggerItem` |
| 16 | `hero-object-motion` | `cap-float`, `books-settle`, `alumni-orbit`, `admin-pillars`, `core-rings` | `MaatramHero3D.jsx` (Student/Alumni/Admin/Core) |
| 17 | `section-transitions` | `stage-enter`, `stage-exit`, `tab-switch`, `drawer-slide`, `route-fade` | `PageTransition`, `SectionStage.jsx` |
| 18 | `scroll-reveal` | `reveal-early`, `reveal-standard`, `reveal-deep`, `reveal-left`, `reveal-right` | `ScrollReveal`, `SectionReveal` |
| 19 | `dashboard-animations` | `kpi-grid`, `shortcut-row`, `overview-panel`, `command-hero`, `approval-strip` | `WorkspacePage.jsx`, `AdminSuperDashboard.jsx` |
| 20 | `kpi-counters` | `int-fast`, `int-smooth`, `decimal-cgpa`, `percent-bar`, `badge-count` | `AnimatedCounter` (`Stat.jsx`, `CollegeZoneAllocation.jsx`) |
| 21 | `premium-data-panels` | `ivory-elevated`, `gold-accented`, `comparison-box`, `summary-tile`, `detail-drawer` | `apple-maatram.css` (Section 22) |
| 22 | `profile-card-effects` | `snapshot-card`, `links-panel`, `avatar-ring`, `completion-orb`, `badge-wall` | `AlumniCareerDashboard.jsx`, `apple-maatram.css` |
| 23 | `interactive-forms` | `input-focus`, `input-hover`, `input-invalid`, `submit-sweep`, `section-reveal` | `apple-maatram.css` (Section 23) |
| 24 | `table-highlight-effects` | `row-ivory`, `row-selected`, `cell-focus`, `header-sticky`, `container-lift` | `apple-maatram.css` (Sections 18, 21, 23) |
| 25 | `chart-animations` | `bar-grow`, `progress-fill`, `metric-reveal`, `tooltip-pop`, `axis-fade` | `apple-maatram.css` (Sections 22, 23) |
| 26 | `modal-transitions` | `backdrop-fade`, `dialog-spring`, `drawer-rise`, `confirm-pop`, `close-rotate` | `SmoothModal` (`WorkspacePage.jsx`) |
| 27 | `notification-animations` | `toast-slide`, `alert-fade`, `unread-pulse`, `dismiss-out`, `banner-reveal` | `WorkspacePage.jsx`, `apple-maatram.css` |
| 28 | `loading-shimmer` | `skeleton-bar`, `dot-pulse`, `card-placeholder`, `inline-busy`, `hero-fallback` | `PremiumLoader`, `apple-maatram.css` (Section 15) |
| 29 | `empty-state-animations` | `icon-float`, `panel-fade`, `dashed-frame`, `cta-nudge`, `calm-placeholder` | `AnimatedEmptyState`, `apple-maatram.css` |
| 30 | `advanced-spatial-motion` | `dock-cosine`, `dock-pill-slide`, `cursor-follow`, `cursor-hover`, `cursor-press` | `MaatramVerticalDock.jsx`, `MaatramPointerEngine.jsx` |

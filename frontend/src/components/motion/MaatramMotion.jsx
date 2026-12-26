import React, { useEffect, useRef, useState } from 'react';
import { AnimatePresence, MotionConfig, motion, useReducedMotion, useScroll, useSpring } from 'framer-motion';
import { Inbox } from 'lucide-react';

export const MAATRAM_EASE = [0.22, 1, 0.36, 1];

export function MaatramMotionProvider({ children }) {
  return <MotionConfig reducedMotion="user">{children}</MotionConfig>;
}

export function MaatramScrollProgress() {
  const reduceMotion = useReducedMotion();
  const { scrollYProgress } = useScroll();
  const scaleX = useSpring(scrollYProgress, { stiffness: 260, damping: 32, restDelta: 0.001 });
  if (reduceMotion) return null;
  return (
    <motion.div
      className="m3d-scroll-progress"
      style={{ scaleX }}
      aria-hidden="true"
    />
  );
}

export function PageTransition({ pageKey, children, className = '' }) {
  const reduceMotion = useReducedMotion();
  return (
    <AnimatePresence mode="wait">
      <motion.div
        key={pageKey}
        className={className}
        initial={reduceMotion ? false : { opacity: 0, y: 10, scale: 0.995 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        exit={reduceMotion ? undefined : { opacity: 0, y: -6, scale: 0.995 }}
        transition={{ duration: 0.24, ease: MAATRAM_EASE }}
      >
        {children}
      </motion.div>
    </AnimatePresence>
  );
}

export function ScrollReveal({ children, className = '', delay = 0, y = 16 }) {
  const reduceMotion = useReducedMotion();
  if (reduceMotion) {
    return <div className={className}>{children}</div>;
  }
  return (
    <motion.div
      className={className}
      initial={{ opacity: 0, y }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, amount: 0.12 }}
      transition={{ duration: 0.42, delay, ease: MAATRAM_EASE }}
    >
      {children}
    </motion.div>
  );
}

export function AnimatedSection({ children, className = '', delay = 0, as = 'section', ...rest }) {
  const reduceMotion = useReducedMotion();
  const Tag = motion[as] || motion.section;
  return (
    <Tag
      className={className}
      initial={reduceMotion ? false : { opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.36, delay, ease: MAATRAM_EASE }}
      {...rest}
    >
      {children}
    </Tag>
  );
}

export function Premium3DCard({ children, className = '', onClick, style, as = 'div', ...rest }) {
  const reduceMotion = useReducedMotion();
  const cardRef = useRef(null);
  const [tilt, setTilt] = useState({ rx: 0, ry: 0, gx: 50, gy: 50, active: false });
  const Tag = motion[as] || motion.div;

  function handleMove(event) {
    if (reduceMotion || !cardRef.current) return;
    const rect = cardRef.current.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    const px = (event.clientX - rect.left) / rect.width;
    const py = (event.clientY - rect.top) / rect.height;
    setTilt({
      rx: (0.5 - py) * 7,
      ry: (px - 0.5) * 8,
      gx: Math.round(px * 100),
      gy: Math.round(py * 100),
      active: true,
    });
  }

  function handleLeave() {
    setTilt((prev) => (prev.active ? { rx: 0, ry: 0, gx: 50, gy: 50, active: false } : prev));
  }

  return (
    <Tag
      ref={cardRef}
      className={`m3d-card ${tilt.active ? 'is-tilting' : ''} ${className}`.trim()}
      onClick={onClick}
      onMouseMove={handleMove}
      onMouseLeave={handleLeave}
      whileHover={reduceMotion ? undefined : { y: -4 }}
      whileTap={reduceMotion || !onClick ? undefined : { scale: 0.985 }}
      transition={{ type: 'spring', stiffness: 320, damping: 24 }}
      style={{
        ...style,
        transform: reduceMotion
          ? undefined
          : `perspective(900px) rotateX(${tilt.rx.toFixed(2)}deg) rotateY(${tilt.ry.toFixed(2)}deg)`,
        '--m3d-gx': `${tilt.gx}%`,
        '--m3d-gy': `${tilt.gy}%`,
      }}
      {...rest}
    >
      {children}
    </Tag>
  );
}

export const InteractiveHoverCard = Premium3DCard;

export function Floating3DIcon({ children, className = '', delay = 0 }) {
  const reduceMotion = useReducedMotion();
  return (
    <motion.span
      className={`m3d-floating-icon ${className}`.trim()}
      animate={reduceMotion ? undefined : { y: [0, -5, 0], rotateZ: [0, 1.5, 0, -1.5, 0] }}
      transition={reduceMotion ? undefined : { duration: 4.5, delay, repeat: Infinity, ease: 'easeInOut' }}
    >
      {children}
    </motion.span>
  );
}

export function AnimatedCounter({ value, duration = 650 }) {
  const reduceMotion = useReducedMotion();
  const numeric = typeof value === 'number' ? value : Number(value);
  const isNumeric = Number.isFinite(numeric) && String(value ?? '').trim() !== '';
  const [display, setDisplay] = useState(isNumeric ? numeric : value);
  const prevRef = useRef(isNumeric ? 0 : value);

  useEffect(() => {
    if (!isNumeric) {
      setDisplay(value);
      return;
    }
    if (reduceMotion) {
      setDisplay(numeric);
      prevRef.current = numeric;
      return;
    }
    const start = Number.isFinite(prevRef.current) ? prevRef.current : 0;
    const end = numeric;
    if (start === end) {
      setDisplay(end);
      return;
    }
    const startTime = performance.now();
    let frame = 0;
    const isFloat = !Number.isInteger(end);
    const step = (now) => {
      const progress = Math.min(1, (now - startTime) / duration);
      const eased = 1 - Math.pow(1 - progress, 3);
      const current = start + (end - start) * eased;
      setDisplay(isFloat ? Number(current.toFixed(2)) : Math.round(current));
      if (progress < 1) {
        frame = requestAnimationFrame(step);
      } else {
        prevRef.current = end;
      }
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [value, isNumeric, numeric, duration, reduceMotion]);

  return <>{isNumeric ? display : value}</>;
}

export function SmoothModal({ open, onClose, children, className = 'modal', labelledBy }) {
  const reduceMotion = useReducedMotion();
  return (
    <AnimatePresence>
      {open && (
        <motion.div
          className="modal-backdrop"
          initial={reduceMotion ? false : { opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={reduceMotion ? undefined : { opacity: 0 }}
          transition={{ duration: 0.18 }}
          onClick={onClose}
        >
          <motion.div
            className={className}
            role="dialog"
            aria-modal="true"
            aria-labelledby={labelledBy}
            initial={reduceMotion ? false : { opacity: 0, scale: 0.96, y: 12 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={reduceMotion ? undefined : { opacity: 0, scale: 0.97, y: 8 }}
            transition={{ duration: 0.22, ease: MAATRAM_EASE }}
            onClick={(event) => event.stopPropagation()}
          >
            {children}
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}

export function MotionButton({ children, className = '', ...rest }) {
  const reduceMotion = useReducedMotion();
  return (
    <motion.button
      className={className}
      whileHover={reduceMotion ? undefined : { y: -1.5 }}
      whileTap={reduceMotion ? undefined : { scale: 0.97 }}
      transition={{ type: 'spring', stiffness: 420, damping: 26 }}
      {...rest}
    >
      {children}
    </motion.button>
  );
}

export const AnimatedButton = MotionButton;
export const SectionReveal = ScrollReveal;
export const PremiumCard = Premium3DCard;
export const Interactive3DCard = Premium3DCard;
export const AnimatedFeatureCard = Premium3DCard;
export const AnimatedStatCard = Premium3DCard;

export function AnimatedEmptyState({ icon: Icon = Inbox, title, description, action = null, className = '' }) {
  const reduceMotion = useReducedMotion();
  return (
    <motion.div
      className={`m3d-empty-state ${className}`.trim()}
      initial={reduceMotion ? false : { opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3, ease: MAATRAM_EASE }}
    >
      <span className="m3d-empty-icon">
        <Floating3DIcon>
          <Icon size={24} />
        </Floating3DIcon>
      </span>
      <b>{title}</b>
      {description && <p>{description}</p>}
      {action}
    </motion.div>
  );
}

export function PremiumLoader({ label = 'Loading Maatram workspace…', rows = 3, className = '' }) {
  return (
    <div className={`m3d-loader ${className}`.trim()} role="status" aria-live="polite">
      <div className="m3d-loader-head">
        <span className="m3d-loader-dot" aria-hidden="true" />
        <span>{label}</span>
      </div>
      <div className="m3d-loader-bars" aria-hidden="true">
        {Array.from({ length: rows }).map((_, i) => (
          <span key={i} className="m3d-skeleton-bar" style={{ width: `${92 - i * 14}%` }} />
        ))}
      </div>
    </div>
  );
}

export function AnimatedTimeline({ items = [], renderItem, className = '' }) {
  const reduceMotion = useReducedMotion();
  return (
    <div className={`m3d-timeline ${className}`.trim()}>
      {items.map((item, index) => (
        <motion.div
          key={item?.id ?? index}
          initial={reduceMotion ? false : { opacity: 0, x: -8 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.28, delay: Math.min(index * 0.04, 0.28), ease: MAATRAM_EASE }}
        >
          {renderItem(item, index)}
        </motion.div>
      ))}
    </div>
  );
}

export function StaggerContainer({ children, className = '', stagger = 0.06 }) {
  const reduceMotion = useReducedMotion();
  if (reduceMotion) return <div className={className}>{children}</div>;
  return (
    <motion.div
      className={className}
      initial="hidden"
      animate="visible"
      variants={{
        hidden: {},
        visible: { transition: { staggerChildren: stagger } },
      }}
    >
      {children}
    </motion.div>
  );
}

export function StaggerItem({ children, className = '' }) {
  const reduceMotion = useReducedMotion();
  if (reduceMotion) return <div className={className}>{children}</div>;
  return (
    <motion.div
      className={className}
      variants={{
        hidden: { opacity: 0, y: 12 },
        visible: { opacity: 1, y: 0, transition: { duration: 0.34, ease: MAATRAM_EASE } },
      }}
    >
      {children}
    </motion.div>
  );
}

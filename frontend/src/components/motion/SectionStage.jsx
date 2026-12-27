import React from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { MAATRAM_EASE } from './MaatramMotion';

const STARS = [
  { id: 's1', top: '4%', left: '6%', size: 11, delay: 0, dur: 4.6, kind: 'star' },
  { id: 's2', top: '9%', left: '84%', size: 13, delay: 0.9, dur: 5.2, kind: 'star' },
  { id: 's3', top: '19%', left: '93%', size: 8, delay: 1.7, dur: 4.2, kind: 'dot' },
  { id: 's4', top: '28%', left: '3%', size: 7, delay: 0.5, dur: 5.6, kind: 'dot' },
  { id: 's5', top: '39%', left: '96%', size: 10, delay: 2.1, dur: 4.9, kind: 'star' },
  { id: 's6', top: '52%', left: '14%', size: 6, delay: 1.2, dur: 5.8, kind: 'dot' },
  { id: 's7', top: '63%', left: '89%', size: 11, delay: 0.4, dur: 5.0, kind: 'star' },
  { id: 's8', top: '74%', left: '5%', size: 9, delay: 2.4, dur: 4.7, kind: 'star' },
  { id: 's9', top: '82%', left: '78%', size: 7, delay: 1.5, dur: 5.4, kind: 'dot' },
  { id: 's10', top: '14%', left: '48%', size: 6, delay: 2.8, dur: 6.0, kind: 'dot' },
  { id: 's11', top: '47%', left: '56%', size: 8, delay: 0.7, dur: 5.3, kind: 'star' },
  { id: 's12', top: '90%', left: '36%', size: 6, delay: 1.9, dur: 5.5, kind: 'dot' },
];

export function GoldenStarfield() {
  const reduceMotion = useReducedMotion();
  if (reduceMotion) return null;

  return (
    <div className="maatram-starfield" aria-hidden="true">
      <div className="maatram-bg-orb is-orb-gold" />
      <div className="maatram-bg-orb is-orb-orange" />
      <div className="maatram-bg-geo is-geo-ring" />
      <div className="maatram-bg-geo is-geo-diamond" />
      {STARS.map((item) =>
        item.kind === 'star' ? (
          <svg
            key={item.id}
            className="maatram-star"
            viewBox="0 0 24 24"
            style={{
              top: item.top,
              left: item.left,
              width: item.size,
              height: item.size,
              animationDelay: `${item.delay}s`,
              animationDuration: `${item.dur}s`,
            }}
          >
            <path
              d="M12 1.5L14.3 9.7L22.5 12L14.3 14.3L12 22.5L9.7 14.3L1.5 12L9.7 9.7Z"
              fill="currentColor"
            />
          </svg>
        ) : (
          <span
            key={item.id}
            className="maatram-particle"
            style={{
              top: item.top,
              left: item.left,
              width: item.size,
              height: item.size,
              animationDelay: `${item.delay}s`,
              animationDuration: `${item.dur}s`,
            }}
          />
        ),
      )}
    </div>
  );
}

export function SectionStage({ pageKey, children }) {
  const reduceMotion = useReducedMotion();

  return (
    <div className="section-stage">
      <GoldenStarfield />
      <AnimatePresence mode="wait">
        <motion.div
          key={pageKey}
          className="section-stage-body"
          initial={
            reduceMotion
              ? false
              : {
                  opacity: 0,
                  y: 10,
                  scale: 0.985,
                }
          }
          animate={{
            opacity: 1,
            y: 0,
            scale: 1,
          }}
          exit={
            reduceMotion
              ? undefined
              : {
                  opacity: 0,
                  y: -6,
                  scale: 0.99,
                }
          }
          transition={{ duration: 0.35, ease: MAATRAM_EASE }}
        >
          {!reduceMotion && (
            <motion.div
              key={`sweep-${pageKey}`}
              className="section-activation-sweep"
              initial={{ x: '-110%', opacity: 0.7 }}
              animate={{ x: '130%', opacity: 0 }}
              transition={{ duration: 0.75, ease: MAATRAM_EASE }}
              aria-hidden="true"
            />
          )}
          {children}
        </motion.div>
      </AnimatePresence>
    </div>
  );
}

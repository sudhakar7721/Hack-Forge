import { useEffect } from 'react';

const TILT_TARGETS = [
  '.stat-card', '.quick-card', '.panel', '.student-feature', '.feature-card',
  '.module-line', '.volunteer-card', '.mentor-kpi', '.report-grid > div',
  '.role-card', '.login-card', '.cgpa-panel', '.profile-field',
  '.community-management-stats > *', '.special-impact-grid > *',
];

export default function MaatramExperience() {
  useEffect(() => {
    const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    if (reduce) return undefined;

    const selector = TILT_TARGETS.join(',');
    const observed = new WeakSet();
    const cleanups = [];
    const revealObserver = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add('mx-in-view');
          revealObserver.unobserve(entry.target);
        }
      });
    }, { threshold: 0.08, rootMargin: '0px 0px -35px 0px' });

    const attach = () => {
      document.querySelectorAll(selector).forEach((el) => {
        if (observed.has(el)) return;
        observed.add(el);
        el.classList.add('mx-motion-card');
        revealObserver.observe(el);
        const move = (event) => {
          const rect = el.getBoundingClientRect();
          const x = (event.clientX - rect.left) / rect.width;
          const y = (event.clientY - rect.top) / rect.height;
          el.style.setProperty('--mx-rx', `${(0.5 - y) * 9}deg`);
          el.style.setProperty('--mx-ry', `${(x - 0.5) * 11}deg`);
          el.style.setProperty('--mx-light-x', `${x * 100}%`);
          el.style.setProperty('--mx-light-y', `${y * 100}%`);
        };
        const reset = () => {
          el.style.setProperty('--mx-rx', '0deg');
          el.style.setProperty('--mx-ry', '0deg');
          el.style.setProperty('--mx-light-x', '50%');
          el.style.setProperty('--mx-light-y', '50%');
        };
        el.addEventListener('pointermove', move, { passive: true });
        el.addEventListener('pointerleave', reset, { passive: true });
        cleanups.push(() => {
          el.removeEventListener('pointermove', move);
          el.removeEventListener('pointerleave', reset);
          el.classList.remove('mx-motion-card', 'mx-in-view');
          el.style.removeProperty('--mx-rx');
          el.style.removeProperty('--mx-ry');
        });
      });
    };

    attach();
    const mutationObserver = new MutationObserver(attach);
    mutationObserver.observe(document.body, { childList: true, subtree: true });

    return () => {
      mutationObserver.disconnect();
      revealObserver.disconnect();
      cleanups.forEach((cleanup) => cleanup());
    };
  }, []);

  return <div className="mx-ambient-system" aria-hidden="true" />;
}

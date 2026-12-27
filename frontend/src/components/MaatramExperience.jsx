import { useEffect } from 'react';

const REVEAL_TARGETS = [
  '.stat-card', '.quick-card', '.student-feature', '.feature-card',
  '.module-line', '.volunteer-card', '.mentor-kpi', '.report-grid > div',
  '.role-card', '.login-card', '.cgpa-panel', '.profile-field',
  '.community-management-stats > *', '.special-impact-grid > *',
];

export default function MaatramExperience() {
  useEffect(() => {
    const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    if (reduce) return undefined;

    const selector = REVEAL_TARGETS.join(',');
    const observed = new WeakSet();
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
        revealObserver.observe(el);
      });
    };

    attach();
    const mutationObserver = new MutationObserver(attach);
    mutationObserver.observe(document.body, { childList: true, subtree: true });

    return () => {
      mutationObserver.disconnect();
      revealObserver.disconnect();
    };
  }, []);

  return <div className="mx-ambient-system" aria-hidden="true" />;
}

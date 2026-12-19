import { useCallback, useEffect, useRef, useState } from 'react';

const MIN_THUMB_HEIGHT = 36;

function readScrollMetrics() {
  const root = document.documentElement;
  const viewportHeight = window.innerHeight;
  const scrollHeight = Math.max(root.scrollHeight, document.body?.scrollHeight || 0);
  const maxScroll = Math.max(scrollHeight - viewportHeight, 0);
  const thumbHeight = maxScroll
    ? Math.min(viewportHeight, Math.max(MIN_THUMB_HEIGHT, (viewportHeight / scrollHeight) * viewportHeight))
    : viewportHeight;
  const maxThumbTop = Math.max(viewportHeight - thumbHeight, 0);
  const scrollTop = Math.min(window.scrollY || root.scrollTop, maxScroll);

  return {
    maxScroll,
    scrollTop,
    thumbHeight,
    thumbTop: maxScroll ? (scrollTop / maxScroll) * maxThumbTop : 0,
  };
}

function getScrollBehavior() {
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth';
}

export default function CustomScrollbar() {
  const [metrics, setMetrics] = useState(readScrollMetrics);
  const [dragging, setDragging] = useState(false);
  const dragStart = useRef(null);
  const animationFrame = useRef(0);

  const updateMetrics = useCallback(() => {
    cancelAnimationFrame(animationFrame.current);
    animationFrame.current = requestAnimationFrame(() => {
      setMetrics(readScrollMetrics());
    });
  }, []);

  useEffect(() => {
    updateMetrics();
    window.addEventListener('scroll', updateMetrics, { passive: true });
    window.addEventListener('resize', updateMetrics);

    const observer = typeof ResizeObserver === 'undefined'
      ? null
      : new ResizeObserver(updateMetrics);
    observer?.observe(document.documentElement);
    if (document.body) observer?.observe(document.body);

    return () => {
      cancelAnimationFrame(animationFrame.current);
      window.removeEventListener('scroll', updateMetrics);
      window.removeEventListener('resize', updateMetrics);
      observer?.disconnect();
    };
  }, [updateMetrics]);

  const scrollTo = useCallback((top, behavior = getScrollBehavior()) => {
    window.scrollTo({
      top: Math.max(0, Math.min(top, metrics.maxScroll)),
      behavior,
    });
  }, [metrics.maxScroll]);

  function handlePointerDown(event) {
    event.preventDefault();
    const thumb = event.currentTarget.querySelector('.page-scrollbar-thumb');
    const onThumb = thumb && (event.target === thumb || thumb.contains(event.target));

    if (!onThumb) {
      const bounds = event.currentTarget.getBoundingClientRect();
      const maxThumbTop = Math.max(bounds.height - metrics.thumbHeight, 0);
      const desiredTop = event.clientY - bounds.top - metrics.thumbHeight / 2;
      const progress = maxThumbTop ? Math.max(0, Math.min(desiredTop / maxThumbTop, 1)) : 0;
      scrollTo(progress * metrics.maxScroll);
      return;
    }

    event.currentTarget.setPointerCapture(event.pointerId);
    dragStart.current = {
      pointerY: event.clientY,
      scrollTop: metrics.scrollTop,
      maxScroll: metrics.maxScroll,
      maxThumbTop: Math.max(window.innerHeight - metrics.thumbHeight, 0),
    };
    setDragging(true);
  }

  function handlePointerMove(event) {
    if (!dragStart.current) return;

    const { pointerY, scrollTop, maxScroll, maxThumbTop } = dragStart.current;
    const progress = maxThumbTop
      ? (event.clientY - pointerY) / maxThumbTop
      : 0;
    scrollTo(scrollTop + progress * maxScroll, 'auto');
  }

  function finishDragging() {
    dragStart.current = null;
    setDragging(false);
  }

  function handleKeyDown(event) {
    const step = Math.max(40, window.innerHeight * 0.1);
    let target;

    switch (event.key) {
      case 'ArrowDown':
        target = metrics.scrollTop + step;
        break;
      case 'ArrowUp':
        target = metrics.scrollTop - step;
        break;
      case 'PageDown':
      case ' ':
        target = metrics.scrollTop + window.innerHeight;
        break;
      case 'PageUp':
        target = metrics.scrollTop - window.innerHeight;
        break;
      case 'Home':
        target = 0;
        break;
      case 'End':
        target = metrics.maxScroll;
        break;
      default:
        return;
    }

    event.preventDefault();
    scrollTo(target);
  }

  if (!metrics.maxScroll) return null;

  const progress = Math.round((metrics.scrollTop / metrics.maxScroll) * 100);

  return (
    <div
      className={`page-scrollbar${dragging ? ' is-dragging' : ''}`}
      role="scrollbar"
      tabIndex={0}
      aria-label="Page scroll position"
      aria-orientation="vertical"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={progress}
      aria-valuetext={`Page scroll: ${progress}%`}
      onKeyDown={handleKeyDown}
      onPointerDown={handlePointerDown}
      onPointerMove={handlePointerMove}
      onPointerUp={finishDragging}
      onPointerCancel={finishDragging}
      onLostPointerCapture={finishDragging}
      style={{
        '--thumb-height': `${metrics.thumbHeight}px`,
        '--thumb-top': `${metrics.thumbTop}px`,
      }}
    >
      <span className="page-scrollbar-thumb" aria-hidden="true" />
    </div>
  );
}

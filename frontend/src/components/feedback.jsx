import { useCallback, useEffect, useId, useRef, useState } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { AlertCircle, CheckCircle2, Info, X } from 'lucide-react';

const FOCUSABLE = [
  'a[href]',
  'button:not([disabled])',
  'input:not([disabled])',
  'select:not([disabled])',
  'textarea:not([disabled])',
  '[tabindex]:not([tabindex="-1"])',
].join(',');

function useDialogFocus(open, panelRef, onClose) {
  const closeRef = useRef(onClose);
  useEffect(() => {
    closeRef.current = onClose;
  }, [onClose]);

  useEffect(() => {
    if (!open) return undefined;

    const previousFocus = document.activeElement;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const focusFrame = requestAnimationFrame(() => {
      const panel = panelRef.current;
      const firstFocusable = panel?.querySelector(FOCUSABLE);
      (firstFocusable || panel)?.focus();
    });

    function handleKeyDown(event) {
      if (event.key === 'Escape') {
        closeRef.current?.();
        return;
      }

      if (event.key !== 'Tab' || !panelRef.current) return;
      const focusable = [...panelRef.current.querySelectorAll(FOCUSABLE)];
      if (!focusable.length) {
        event.preventDefault();
        panelRef.current.focus();
        return;
      }

      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }

    document.addEventListener('keydown', handleKeyDown);
    return () => {
      cancelAnimationFrame(focusFrame);
      document.removeEventListener('keydown', handleKeyDown);
      document.body.style.overflow = previousOverflow;
      if (previousFocus instanceof HTMLElement && previousFocus.isConnected) {
        previousFocus.focus();
      }
    };
  }, [open, panelRef]);
}

export function Modal({
  open,
  onClose,
  title,
  ariaLabel = 'Dialog',
  closeOnBackdrop = true,
  children,
  className = '',
}) {
  const panelRef = useRef(null);
  const titleId = useId();
  const reduceMotion = useReducedMotion();
  useDialogFocus(open, panelRef, onClose);

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          className="ui-dialog-backdrop"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          onMouseDown={(event) => {
            if (closeOnBackdrop && event.target === event.currentTarget) onClose?.();
          }}
        >
          <motion.section
            ref={panelRef}
            className={`ui-modal ${className}`.trim()}
            role="dialog"
            aria-modal="true"
            aria-labelledby={title ? titleId : undefined}
            aria-label={title ? undefined : ariaLabel}
            tabIndex={-1}
            initial={{ opacity: 0, y: reduceMotion ? 0 : 12, scale: reduceMotion ? 1 : 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: reduceMotion ? 0 : 8, scale: reduceMotion ? 1 : 0.98 }}
            transition={{ duration: reduceMotion ? 0.12 : 0.25, ease: [0.22, 1, 0.36, 1] }}
          >
            {(title || onClose) && (
              <header className="ui-dialog-header">
                {title && <h2 id={titleId}>{title}</h2>}
                {onClose && (
                  <button className="ui-icon-button" type="button" onClick={onClose} aria-label="Close dialog">
                    <X size={18} />
                  </button>
                )}
              </header>
            )}
            {children}
          </motion.section>
        </motion.div>
      )}
    </AnimatePresence>
  );
}

export function SlideOver({
  open,
  onClose,
  title,
  ariaLabel = 'Details panel',
  children,
  className = '',
}) {
  const panelRef = useRef(null);
  const titleId = useId();
  const reduceMotion = useReducedMotion();
  useDialogFocus(open, panelRef, onClose);

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          className="ui-dialog-backdrop ui-slide-over-backdrop"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) onClose?.();
          }}
        >
          <motion.aside
            ref={panelRef}
            className={`ui-slide-over ${className}`.trim()}
            role="dialog"
            aria-modal="true"
            aria-labelledby={title ? titleId : undefined}
            aria-label={title ? undefined : ariaLabel}
            tabIndex={-1}
            initial={reduceMotion ? { opacity: 0 } : { x: '100%' }}
            animate={{ x: 0 }}
            exit={reduceMotion ? { opacity: 0 } : { x: '100%' }}
            transition={{ duration: reduceMotion ? 0.12 : 0.25, ease: [0.22, 1, 0.36, 1] }}
          >
            <header className="ui-dialog-header">
              {title && <h2 id={titleId}>{title}</h2>}
              <button className="ui-icon-button" type="button" onClick={onClose} aria-label="Close panel">
                <X size={18} />
              </button>
            </header>
            {children}
          </motion.aside>
        </motion.div>
      )}
    </AnimatePresence>
  );
}

export function Toast({
  open: openProp,
  title,
  message,
  tone = 'success',
  icon: Icon,
  action,
  duration = 5000,
  onDismiss,
}) {
  const [internalOpen, setInternalOpen] = useState(true);
  const open = openProp ?? internalOpen;
  const dismissCallback = useRef(onDismiss);
  dismissCallback.current = onDismiss;
  const dismiss = useCallback(() => {
    if (openProp === undefined) setInternalOpen(false);
    dismissCallback.current?.();
  }, [openProp]);
  const reduceMotion = useReducedMotion();

  useEffect(() => {
    if (!open || duration <= 0) return undefined;
    const timer = window.setTimeout(dismiss, duration);
    return () => window.clearTimeout(timer);
  }, [dismiss, duration, open]);

  const StatusIcon = Icon || (
    tone === 'error' ? AlertCircle : tone === 'info' ? Info : CheckCircle2
  );

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          className={`ui-toast ui-toast-${tone}`}
          role={tone === 'error' ? 'alert' : 'status'}
          initial={{ opacity: 0, y: reduceMotion ? 0 : 12 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: reduceMotion ? 0 : 8 }}
          transition={{ duration: reduceMotion ? 0.12 : 0.2 }}
        >
          <StatusIcon className="ui-toast-icon" size={19} aria-hidden="true" />
          <div className="ui-toast-copy">
            {title && <strong>{title}</strong>}
            {message && <span>{message}</span>}
          </div>
          {action && (
            <button type="button" className="ui-toast-action" onClick={action.onClick}>
              {action.label}
            </button>
          )}
          {onDismiss && (
            <button type="button" className="ui-icon-button" onClick={dismiss} aria-label="Dismiss notification">
              <X size={16} />
            </button>
          )}
        </motion.div>
      )}
    </AnimatePresence>
  );
}

export function ToastStack({ items = [], onDismiss }) {
  if (!items.length) return null;

  return (
    <div className="ui-toast-stack" aria-live="polite">
      {items.map((item) => (
        <Toast
          key={item.id}
          {...item}
          onDismiss={() => onDismiss?.(item.id)}
        />
      ))}
    </div>
  );
}

export function Skeleton({ className = '', width, height, rounded = false, ...props }) {
  return (
    <span
      {...props}
      className={`ui-skeleton ${rounded ? 'is-rounded' : ''} ${className}`.trim()}
      style={{ width, height, ...props.style }}
      aria-hidden="true"
    />
  );
}

export function EmptyState({
  icon: Icon = Info,
  title = 'Nothing here yet',
  message = 'Add a record to get started.',
  actionLabel,
  onAction,
}) {
  return (
    <section className="ui-empty-state" aria-live="polite">
      <span className="ui-empty-icon"><Icon size={22} aria-hidden="true" /></span>
      <h3>{title}</h3>
      <p>{message}</p>
      {actionLabel && onAction && (
        <button type="button" className="ui-button ui-button-secondary" onClick={onAction}>
          {actionLabel}
        </button>
      )}
    </section>
  );
}

export function AstrolabeLoader({ label = 'Loading student data' }) {
  return (
    <div className="ui-astrolabe" role="status" aria-label={`${label}: Applied, Admitted, Student, Alumni`}>
      <span className="ui-astrolabe-orbit" aria-hidden="true">
        <i /><i /><i /><i />
      </span>
      <span className="ui-astrolabe-label">{label}</span>
    </div>
  );
}

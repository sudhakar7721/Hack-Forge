import { motion, useReducedMotion } from 'framer-motion';
import { Check, Circle, LoaderCircle, X } from 'lucide-react';
import { AnimatedNumber } from './data';

export function Button({
  variant = 'primary',
  loading = false,
  disabled = false,
  className = '',
  children,
  type = 'button',
  ...props
}) {
  const isDisabled = disabled || loading;
  const reduceMotion = useReducedMotion();

  return (
    <motion.button
      {...props}
      type={type}
      disabled={isDisabled}
      aria-busy={loading || undefined}
      className={`ui-button ui-button-${variant} ${className}`.trim()}
      whileTap={isDisabled || reduceMotion ? undefined : { scale: 0.98 }}
    >
      {loading && <LoaderCircle className="ui-button-spinner" size={16} aria-hidden="true" />}
      <span>{children}</span>
    </motion.button>
  );
}

export function SealButton({
  status = 'idle',
  successLabel = 'Submitted',
  errorMessage = 'Submission failed. Please try again.',
  children = 'Submit',
  className = '',
  ...props
}) {
  const completed = status === 'success';
  const failed = status === 'error';

  return (
    <Button
      {...props}
      className={`ui-seal-button ${completed ? 'is-success' : ''} ${failed ? 'is-error' : ''} ${className}`}
      loading={status === 'loading' || status === 'pending'}
      aria-invalid={failed || undefined}
    >
      {completed && <Check size={16} aria-hidden="true" />}
      {failed && <X size={16} aria-hidden="true" />}
      {completed ? successLabel : children}
      {failed && <span className="ui-sr-only" role="status">{errorMessage}</span>}
    </Button>
  );
}

export function Toggle({
  checked,
  onChange,
  label,
  disabled = false,
  className = '',
  ...props
}) {
  return (
    <button
      {...props}
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      disabled={disabled}
      className={`ui-toggle ${checked ? 'is-checked' : ''} ${className}`.trim()}
      onClick={() => onChange?.(!checked)}
    >
      <span className="ui-toggle-knob" aria-hidden="true" />
      {label && <span className="ui-toggle-label">{label}</span>}
    </button>
  );
}

export function Card({ as = 'div', className = '', children, ...props }) {
  const Element = motion[as] || motion.div;
  return (
    <Element {...props} className={`ui-card ${className}`.trim()}>
      {children}
    </Element>
  );
}

export function GlassCard({ className = '', children, onPointerMove, ...props }) {
  function handlePointerMove(event) {
    if (
      event.pointerType !== 'touch'
      && !window.matchMedia('(prefers-reduced-motion: reduce)').matches
    ) {
      const bounds = event.currentTarget.getBoundingClientRect();
      const x = ((event.clientX - bounds.left) / bounds.width) * 100;
      const y = ((event.clientY - bounds.top) / bounds.height) * 100;
      event.currentTarget.style.setProperty('--caustic-x', `${x}%`);
      event.currentTarget.style.setProperty('--caustic-y', `${y}%`);
    }

    onPointerMove?.(event);
  }

  return (
    <Card
      {...props}
      className={`ui-glass-card ${className}`.trim()}
      onPointerMove={handlePointerMove}
    >
      {children}
    </Card>
  );
}

export function StatCard({ icon: Icon = Circle, label, value, hint, format, className = '' }) {
  return (
    <Card className={`ui-stat-card ${className}`.trim()}>
      <span className="ui-stat-icon"><Icon aria-hidden="true" /></span>
      <span className="ui-stat-label">{label}</span>
      <strong className="ui-stat-value">
        {typeof value === 'number'
          ? <AnimatedNumber value={value} format={format} />
          : value}
      </strong>
      {hint && <span className="ui-stat-hint">{hint}</span>}
    </Card>
  );
}

export function Badge({ icon: Icon = Circle, tone = 'neutral', children, className = '' }) {
  return (
    <span className={`ui-badge ui-badge-${tone} ${className}`.trim()}>
      <Icon size={14} aria-hidden="true" />
      <span>{children}</span>
    </span>
  );
}

import React, { useState } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { Eye, EyeOff } from 'lucide-react';

export default function PremiumPasswordInput({
  id,
  value,
  onChange,
  autoComplete = 'current-password',
  placeholder = '',
  required = false,
  minLength,
  maxLength,
  leftIcon = null,
}) {
  const [visible, setVisible] = useState(false);
  const reduceMotion = useReducedMotion();

  return (
    <div className={`pw-field${leftIcon ? ' has-left-icon' : ''}`}>
      {leftIcon && <span className="input-lead-icon" aria-hidden="true">{leftIcon}</span>}
      <input
        id={id}
        type={visible ? 'text' : 'password'}
        value={value}
        onChange={onChange}
        autoComplete={autoComplete}
        placeholder={placeholder}
        required={required}
        minLength={minLength}
        maxLength={maxLength}
      />
      <button
        type="button"
        className="pw-toggle"
        onClick={() => setVisible(v => !v)}
        aria-label={visible ? 'Hide password' : 'Show password'}
        aria-pressed={visible}
        title={visible ? 'Hide password' : 'Show password'}
      >
        <AnimatePresence mode="wait" initial={false}>
          <motion.span
            key={visible ? 'hide' : 'show'}
            className="pw-toggle-icon"
            initial={reduceMotion ? false : { opacity: 0, scale: 0.72, rotate: -18 }}
            animate={{ opacity: 1, scale: 1, rotate: 0 }}
            exit={reduceMotion ? undefined : { opacity: 0, scale: 0.72, rotate: 18 }}
            transition={{ duration: 0.16, ease: [0.22, 1, 0.36, 1] }}
          >
            {visible ? <EyeOff size={16} /> : <Eye size={16} />}
          </motion.span>
        </AnimatePresence>
      </button>
    </div>
  );
}

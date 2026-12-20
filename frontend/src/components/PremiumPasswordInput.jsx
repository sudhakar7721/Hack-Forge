import React, { useState } from 'react';
import { Eye, EyeOff } from 'lucide-react';

export default function PremiumPasswordInput({ id, value, onChange, autoComplete = 'current-password', placeholder = '', required = false, minLength, maxLength }) {
  const [visible, setVisible] = useState(false);
  return (
    <div className="pw-field">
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
        title={visible ? 'Hide password' : 'Show password'}
      >
        {visible ? <EyeOff size={16}/> : <Eye size={16}/>}
      </button>
    </div>
  );
}

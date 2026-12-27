import React, { useEffect, useState } from 'react';
import maatramLogo from '../assets/maatram-logo-4k.png';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import {
  ArrowRight,
  CheckCircle2,
  Loader2,
  Lock,
  Mail,
  Phone,
  ShieldCheck,
  User,
  Users,
  X,
} from 'lucide-react';

function GoogleMark() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" className="login-google-icon">
      <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" />
      <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" />
      <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" />
      <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" />
    </svg>
  );
}
import LoginOrb from '../components/LoginOrb';
import PremiumPasswordInput from '../components/PremiumPasswordInput';
import useAppContext from '../hooks/useAppContext';

const AMBIENT_PARTICLES = [
  { id: 1, top: '12%', left: '10%', size: 6, delay: 0, dur: 9 },
  { id: 2, top: '24%', right: '11%', size: 8, delay: 1.4, dur: 11 },
  { id: 3, bottom: '18%', left: '14%', size: 5, delay: 2.2, dur: 10 },
  { id: 4, bottom: '28%', right: '9%', size: 7, delay: 0.8, dur: 12 },
  { id: 5, top: '56%', left: '6%', size: 4, delay: 3.1, dur: 8.5 },
  { id: 6, top: '68%', right: '15%', size: 5, delay: 1.9, dur: 10.5 },
];

const EASE_OUT = [0.22, 1, 0.36, 1];

export default function LoginPage() {
  const {
    username,
    setUsername,
    password,
    setPassword,
    showForgot,
    setShowForgot,
    showRegister,
    setShowRegister,
    showGoogle,
    setShowGoogle,
    googleEmail,
    setGoogleEmail,
    googlePassword,
    setGooglePassword,
    googleConfigured,
    registerForm,
    setRegisterForm,
    phone,
    setPhone,
    otp,
    setOtp,
    newPassword,
    setNewPassword,
    forgotUser,
    setForgotUser,
    otpReady,
    busy,
    message,
    setMessage,
    error,
    setError,
    signIn,
    register,
    signInWithEmailPassword,
    signInWithGoogle,
    sendOtp,
    reset,
  } = useAppContext();

  const reduceMotion = useReducedMotion();
  const [focusedField, setFocusedField] = useState(null);

  useEffect(() => {
    function onKey(e) {
      if (e.key === 'Escape') {
        if (showForgot) setShowForgot(false);
        if (showRegister) setShowRegister(false);
        if (showGoogle) setShowGoogle(false);
      }
    }
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [showForgot, showRegister, showGoogle, setShowForgot, setShowRegister, setShowGoogle]);

  const itemMotion = (delay = 0) =>
    reduceMotion
      ? {}
      : {
          initial: { opacity: 0, y: 10 },
          animate: { opacity: 1, y: 0 },
          transition: { duration: 0.42, delay, ease: EASE_OUT },
        };

  return (
    <div className="login-shell">
      <section className="login-hero">
        <motion.div className="brand" {...itemMotion(0.02)}>
          <a
            className="brand-logo"
            href="https://www.maatramfoundation.com/"
            target="_blank"
            rel="noopener noreferrer"
            aria-label="Maatram Foundation website"
          >
            <img src={maatramLogo} alt="Maatram Foundation logo" />
          </a>
          <div>
            <strong>
              Maatram
            </strong>
            <small>STUDENT LIFECYCLE</small>
          </div>
        </motion.div>

        <div className="hero-copy">
          <motion.div className="eyebrow" {...itemMotion(0.08)}>
            ONE COMMUNITY. EVERY JOURNEY.
          </motion.div>
          <motion.h1 {...itemMotion(0.14)}>
            Every student story,
            <br />
            <em>connected.</em>
          </motion.h1>
          <motion.p {...itemMotion(0.2)}>
            A trusted space to manage applications, student milestones, volunteering and alumni
            careers — all in one place.
          </motion.p>
          <motion.div className="hero-points" {...itemMotion(0.26)}>
            <div>
              <CheckCircle2 /> One connected student record
            </div>
            <div>
              <CheckCircle2 /> Transparent lifecycle history
            </div>
            <div>
              <CheckCircle2 /> Student-to-alumni continuity
            </div>
          </motion.div>
        </div>

        <motion.div className="hero-footer" {...itemMotion(0.32)}>
          MAATRAM COMMUNITY <span>•</span> STUDENT LIFECYCLE PLATFORM
        </motion.div>
        <div className="yellow-orb orb1" aria-hidden="true" />
        <div className="yellow-orb orb2" aria-hidden="true" />
      </section>

      <section className="login-panel login-panel-premium">
        <div className="login-ambient-bg" aria-hidden="true">
          <div className="login-aurora login-aurora-a" />
          <div className="login-aurora login-aurora-b" />
          <div className="login-dot-grid" />
          {!reduceMotion &&
            AMBIENT_PARTICLES.map((p) => (
              <motion.span
                key={p.id}
                className="login-particle"
                style={{
                  top: p.top,
                  bottom: p.bottom,
                  left: p.left,
                  right: p.right,
                  width: p.size,
                  height: p.size,
                }}
                animate={{
                  y: [0, -14, 0],
                  opacity: [0.22, 0.65, 0.22],
                  scale: [1, 1.18, 1],
                }}
                transition={{
                  duration: p.dur,
                  delay: p.delay,
                  repeat: Infinity,
                  ease: 'easeInOut',
                }}
              />
            ))}
        </div>

        <motion.div
          className="login-card login-card-premium"
          initial={reduceMotion ? false : { opacity: 0, y: 20, scale: 0.978 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          transition={{ duration: 0.5, ease: EASE_OUT }}
        >
          <span className="login-card-accent-bar" aria-hidden="true" />

          <div className="mobile-brand">
            <a
              className="mobile-logo"
              href="https://www.maatramfoundation.com/"
              target="_blank"
              rel="noopener noreferrer"
            >
              <img src={maatramLogo} alt="Maatram Foundation logo" />
            </a>
            <b>
              Maatram
            </b>
          </div>

          <motion.div className="login-eyebrow-pill" {...itemMotion(0.08)}>
            <span className="login-eyebrow-dot" aria-hidden="true" />
            WELCOME TO MAATRAM FOUNDATION
          </motion.div>

          <motion.h2 className="login-heading-premium" {...itemMotion(0.14)}>
            Sign in to continue
          </motion.h2>
          <motion.p className="login-subtitle-premium" {...itemMotion(0.19)}>
            Enter your credentials. The correct workspace opens automatically.
          </motion.p>

          <motion.form
            onSubmit={signIn}
            className="login-form login-form-premium"
            {...itemMotion(0.24)}
          >
            <label
              className={`login-field${focusedField === 'username' ? ' is-focused' : ''}${
                username ? ' is-filled' : ''
              }`}
              onFocus={() => setFocusedField('username')}
              onBlur={() => setFocusedField(null)}
            >
              <span className="login-field-label">Username or Email</span>
              <span className="login-input-wrap has-left-icon">
                <span className="input-lead-icon" aria-hidden="true">
                  <User size={16} />
                </span>
                <input
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  required
                  autoComplete="username"
                  placeholder="Enter your username or email"
                />
              </span>
            </label>

            <label
              className={`login-field${focusedField === 'password' ? ' is-focused' : ''}${
                password ? ' is-filled' : ''
              }`}
              onFocus={() => setFocusedField('password')}
              onBlur={() => setFocusedField(null)}
            >
              <span className="login-field-label">Password</span>
              <PremiumPasswordInput
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                autoComplete="current-password"
                placeholder="Enter your password"
                leftIcon={<Lock size={16} />}
              />
            </label>

            <div className="login-links login-links-premium">
              <button
                className="forgot-link login-text-link"
                type="button"
                onClick={() => {
                  setShowRegister(true);
                  setError('');
                  setMessage('');
                }}
              >
                Register
              </button>
              <button
                className="forgot-link login-text-link"
                type="button"
                onClick={() => {
                  setShowForgot(true);
                  setError('');
                  setForgotUser(username);
                }}
              >
                Forgot password?
              </button>
            </div>

            <motion.button
              type="submit"
              className="primary-btn full login-submit-btn"
              disabled={busy}
              whileHover={reduceMotion || busy ? undefined : { y: -1.5 }}
              whileTap={reduceMotion || busy ? undefined : { scale: 0.985 }}
              transition={{ duration: 0.16, ease: EASE_OUT }}
            >
              <span className="login-submit-shimmer" aria-hidden="true" />
              <span className="login-submit-content">
                {busy ? (
                  <>
                    <Loader2 size={17} className="login-spinner" />
                    Signing in…
                  </>
                ) : (
                  <>
                    Sign in
                    <ArrowRight size={17} className="login-submit-arrow" />
                  </>
                )}
              </span>
            </motion.button>
          </motion.form>

          <motion.div className="login-divider login-divider-premium" {...itemMotion(0.3)}>
            <span>or</span>
          </motion.div>

          <motion.button
            type="button"
            className="github-btn full login-github-btn login-google-btn"
            onClick={() => signInWithGoogle()}
            whileHover={reduceMotion ? undefined : { y: -1 }}
            whileTap={reduceMotion ? undefined : { scale: 0.988 }}
            transition={{ duration: 0.16, ease: EASE_OUT }}
            {...itemMotion(0.34)}
          >
            <GoogleMark />
            <span>Continue with Google</span>
          </motion.button>

          <AnimatePresence mode="wait">
            {error && (
              <motion.div
                key={`err-${error}`}
                className="error-msg login-alert-premium"
                role="alert"
                initial={reduceMotion ? false : { opacity: 0, y: -6, scale: 0.98 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={reduceMotion ? undefined : { opacity: 0, y: -4 }}
                transition={{ duration: 0.2, ease: EASE_OUT }}
              >
                {error}
              </motion.div>
            )}
            {!error && message && (
              <motion.div
                key={`msg-${message}`}
                className="info-msg login-alert-premium"
                role="status"
                initial={reduceMotion ? false : { opacity: 0, y: -6, scale: 0.98 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={reduceMotion ? undefined : { opacity: 0, y: -4 }}
                transition={{ duration: 0.2, ease: EASE_OUT }}
              >
                <span>{message}</span>
              </motion.div>
            )}
          </AnimatePresence>

          <motion.div className="login-trust-footer" {...itemMotion(0.38)}>
            <ShieldCheck size={13} aria-hidden="true" />
            <span>Protected session · Role-based workspace routing</span>
          </motion.div>
        </motion.div>
      </section>

      <LoginOrb className="login-orb" size="panel" />

      <AnimatePresence>
        {showGoogle && (
          <motion.div
            className="modal-backdrop"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={() => setShowGoogle(false)}
          >
            <motion.div
              className="modal small-modal login-modal-premium"
              role="dialog"
              aria-modal="true"
              aria-labelledby="google-signin-title"
              initial={reduceMotion ? false : { opacity: 0, scale: 0.95, y: 14 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={reduceMotion ? undefined : { opacity: 0, scale: 0.96, y: 10 }}
              transition={{ duration: 0.26, ease: EASE_OUT }}
              onClick={(e) => e.stopPropagation()}
            >
              <span className="login-card-accent-bar" aria-hidden="true" />
              <button
                type="button"
                className="modal-close"
                aria-label="Close Google sign-in"
                onClick={() => setShowGoogle(false)}
              >
                <X />
              </button>
              <div className="modal-symbol">
                <GoogleMark />
              </div>
              <h2 id="google-signin-title">Sign in with Email</h2>
              <p className="muted">
                Enter your registered email address and password to open your matching workspace
                (Student, Alumni, Admin, or Core Team).
              </p>
              <form
                className="stack-form"
                onSubmit={signInWithEmailPassword}
              >
                <label className="login-field">
                  <span className="login-field-label">Registered email address</span>
                  <span className="login-input-wrap has-left-icon">
                    <span className="input-lead-icon" aria-hidden="true">
                      <Mail size={16} />
                    </span>
                    <input
                      type="email"
                      value={googleEmail}
                      onChange={(e) => setGoogleEmail(e.target.value)}
                      autoComplete="email"
                      placeholder="name@example.com"
                      required
                    />
                  </span>
                </label>
                <label className="login-field">
                  <span className="login-field-label">Password</span>
                  <PremiumPasswordInput
                    value={googlePassword}
                    onChange={(e) => setGooglePassword(e.target.value)}
                    autoComplete="current-password"
                    placeholder="Enter your password"
                    required
                    leftIcon={<Lock size={16} />}
                  />
                </label>
                {error && (
                  <div className="error-msg" role="alert">
                    {error}
                  </div>
                )}
                <button type="submit" className="primary-btn full login-submit-btn" disabled={busy}>
                  <span className="login-submit-content">
                    {busy ? (
                      <>
                        <Loader2 size={17} className="login-spinner" />
                        Verifying…
                      </>
                    ) : (
                      <>
                        Verify &amp; Sign in
                        <ArrowRight size={17} className="login-submit-arrow" />
                      </>
                    )}
                  </span>
                </button>
                {googleConfigured === false && (
                  <div className="info-msg login-google-note" role="status">
                    <span>
                      To enable one-click Google OAuth without typing a password, add{' '}
                      <code>GOOGLE_CLIENT_ID</code> and <code>GOOGLE_CLIENT_SECRET</code> to{' '}
                      <code>backend/.env</code>.
                    </span>
                  </div>
                )}
                <button
                  type="button"
                  className="outline-btn full"
                  onClick={() => {
                    setGooglePassword('');
                    setShowGoogle(false);
                  }}
                >
                  Cancel
                </button>
              </form>
            </motion.div>
          </motion.div>
        )}

        {showForgot && (
          <motion.div
            className="modal-backdrop"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={() => setShowForgot(false)}
          >
            <motion.div
              className="modal small-modal login-modal-premium"
              role="dialog"
              aria-modal="true"
              initial={reduceMotion ? false : { opacity: 0, scale: 0.95, y: 14 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={reduceMotion ? undefined : { opacity: 0, scale: 0.96, y: 10 }}
              transition={{ duration: 0.26, ease: EASE_OUT }}
              onClick={(e) => e.stopPropagation()}
            >
              <span className="login-card-accent-bar" aria-hidden="true" />
              <button
                className="modal-close"
                aria-label="Close password reset"
                onClick={() => setShowForgot(false)}
              >
                <X />
              </button>
              <div className="modal-symbol">
                <Phone />
              </div>
              <h2>Reset your password</h2>
              <p className="muted">
                Enter the phone number linked to your account to request a one-time reset code.
              </p>
              <form onSubmit={otpReady ? reset : sendOtp} className="stack-form">
                {!otpReady ? (
                  <>
                    <label>
                      Phone number
                      <input
                        value={phone}
                        onChange={(e) => setPhone(e.target.value)}
                        placeholder="Enter registered phone number"
                        required
                      />
                    </label>
                    <label>
                      Username
                      <input
                        value={forgotUser}
                        onChange={(e) => setForgotUser(e.target.value)}
                        required
                      />
                    </label>
                    <button className="primary-btn full login-submit-btn">
                      <span className="login-submit-content">Request reset code</span>
                    </button>
                  </>
                ) : (
                  <>
                    <label>
                      One-time code
                      <input
                        value={otp}
                        onChange={(e) => setOtp(e.target.value)}
                        placeholder="6-digit code"
                        required
                      />
                    </label>
                    <label>
                      New password
                      <PremiumPasswordInput
                        minLength="8"
                        maxLength="72"
                        value={newPassword}
                        onChange={(e) => setNewPassword(e.target.value)}
                        autoComplete="new-password"
                        required
                        leftIcon={<Lock size={16} />}
                      />
                    </label>
                    <button className="primary-btn full login-submit-btn">
                      <span className="login-submit-content">Reset password</span>
                    </button>
                  </>
                )}
              </form>
              {error && (
                <div className="error-msg" role="alert">
                  {error}
                </div>
              )}
              {message && (
                <div className="info-msg" role="status">
                  {message}
                </div>
              )}
              <small className="muted">SMS delivery must be configured for production use.</small>
            </motion.div>
          </motion.div>
        )}

        {showRegister && (
          <motion.div
            className="modal-backdrop"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={() => {
              setShowRegister(false);
              setError('');
            }}
          >
            <motion.div
              className="modal small-modal register-modal login-modal-premium"
              role="dialog"
              aria-modal="true"
              aria-labelledby="register-title"
              initial={reduceMotion ? false : { opacity: 0, scale: 0.95, y: 14 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={reduceMotion ? undefined : { opacity: 0, scale: 0.96, y: 10 }}
              transition={{ duration: 0.26, ease: EASE_OUT }}
              onClick={(e) => e.stopPropagation()}
            >
              <span className="login-card-accent-bar" aria-hidden="true" />
              <button
                type="button"
                className="modal-close"
                onClick={() => {
                  setShowRegister(false);
                  setRegisterForm({
                    full_name: '',
                    username: '',
                    email: '',
                    phone: '',
                    password: '',
                    confirm_password: '',
                  });
                  setError('');
                }}
                aria-label="Close registration"
              >
                <X />
              </button>
              <div className="modal-symbol">
                <Users />
              </div>
              <h2 id="register-title">Create student account</h2>
              <p className="muted">Register as a student. Sign in with your username.</p>
              <form onSubmit={register} className="stack-form">
                <label>
                  Full name
                  <input
                    value={registerForm.full_name}
                    onChange={(e) => setRegisterForm({ ...registerForm, full_name: e.target.value })}
                    autoComplete="name"
                    maxLength="160"
                    required
                  />
                </label>
                <label>
                  Username
                  <input
                    value={registerForm.username}
                    onChange={(e) => setRegisterForm({ ...registerForm, username: e.target.value })}
                    autoComplete="username"
                    maxLength="100"
                    required
                  />
                </label>
                <label>
                  Email address
                  <input
                    type="email"
                    value={registerForm.email}
                    onChange={(e) => setRegisterForm({ ...registerForm, email: e.target.value })}
                    autoComplete="email"
                    maxLength="160"
                    required
                  />
                </label>
                <label>
                  Phone number
                  <input
                    type="tel"
                    value={registerForm.phone}
                    onChange={(e) => setRegisterForm({ ...registerForm, phone: e.target.value })}
                    autoComplete="tel"
                    minLength="8"
                    maxLength="20"
                    required
                  />
                </label>
                <label>
                  Password
                  <PremiumPasswordInput
                    value={registerForm.password}
                    onChange={(e) => setRegisterForm({ ...registerForm, password: e.target.value })}
                    autoComplete="new-password"
                    minLength="8"
                    maxLength="72"
                    required
                    leftIcon={<Lock size={16} />}
                  />
                </label>
                <label>
                  Confirm password
                  <PremiumPasswordInput
                    value={registerForm.confirm_password}
                    onChange={(e) =>
                      setRegisterForm({ ...registerForm, confirm_password: e.target.value })
                    }
                    autoComplete="new-password"
                    minLength="8"
                    maxLength="72"
                    required
                    leftIcon={<Lock size={16} />}
                  />
                </label>
                <button className="primary-btn full login-submit-btn" disabled={busy}>
                  <span className="login-submit-content">
                    {busy ? (
                      <>
                        <Loader2 size={17} className="login-spinner" />
                        Creating account...
                      </>
                    ) : (
                      'Create account'
                    )}
                  </span>
                </button>
              </form>
              {error && (
                <div className="error-msg" role="alert">
                  {error}
                </div>
              )}
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

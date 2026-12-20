import React, { useEffect } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { ArrowRight, CheckCircle2, Github, Phone, Users, X } from 'lucide-react';
import LoginOrb from '../components/LoginOrb';
import PremiumPasswordInput from '../components/PremiumPasswordInput';
import useAppContext from '../hooks/useAppContext';

export default function LoginPage() {
  const {
    API,
    api,
    emptyStudent,
    user,
    setUser,
    username,
    setUsername,
    password,
    setPassword,
    showForgot,
    setShowForgot,
    showRegister,
    setShowRegister,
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
    setOtpReady,
    page,
    setPage,
    students,
    setStudents,
    alumni,
    setAlumni,
    stats,
    setStats,
    query,
    setQuery,
    selected,
    setSelected,
    form,
    setForm,
    modal,
    setModal,
    busy,
    setBusy,
    message,
    setMessage,
    error,
    setError,
    mobileNav,
    setMobileNav,
    volunteerType,
    setVolunteerType,
    alumniProjects,
    setAlumniProjects,
    alumniAvailability,
    setAlumniAvailability,
    projectForm,
    setProjectForm,
    availabilityForm,
    setAvailabilityForm,
    infos,
    setInfos,
    feedback,
    setFeedback,
    infoForm,
    setInfoForm,
    feedbackText,
    setFeedbackText,
    assignId,
    setAssignId,
    assignForm,
    setAssignForm,
    subjectForm,
    setSubjectForm,
    zoneFilter,
    setZoneFilter,
    menu,
    load,
    saveStudentField,
    signIn,
    register,
    signInWithGithub,
    signOut,
    sendOtp,
    reset,
    saveStudent,
    myStudent,
    filtered,
    zoneStudents
  } = useAppContext();
  const reduceMotion = useReducedMotion();
  useEffect(() => {
    function onKey(e) {
      if (e.key === 'Escape') {
        if (showForgot) setShowForgot(false);
        if (showRegister) setShowRegister(false);
      }
    }
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [showForgot, showRegister, setShowForgot, setShowRegister]);
  return (
  <div className="login-shell">
   <section className="login-hero">
    <div className="brand">
     <a className="brand-logo" href="https://www.maatramfoundation.com/" target="_blank" rel="noreferrer" aria-label="Maatram Foundation website"><img src="/maatram-logo-4k.png" alt="Maatram Foundation logo"/></a>
     <div><strong>Maatram<span>.</span></strong><small>STUDENT LIFECYCLE</small></div>
    </div>
    <div className="hero-copy">
     <div className="eyebrow">ONE COMMUNITY. EVERY JOURNEY.</div>
     <h1>Every student story,<br/><em>connected.</em></h1>
     <p>A trusted space to manage applications, student milestones, volunteering and alumni careers — all in one place.</p>
     <div className="hero-points">
      <div><CheckCircle2/> One connected student record</div>
      <div><CheckCircle2/> Transparent lifecycle history</div>
      <div><CheckCircle2/> Student-to-alumni continuity</div>
     </div>
    </div>
    <div className="hero-footer">MAATRAM COMMUNITY <span>•</span> STUDENT LIFECYCLE PLATFORM</div>
    <div className="yellow-orb orb1"/>
    <div className="yellow-orb orb2"/>
   </section>
   <section className="login-panel">
    <motion.div
      className="login-card"
      initial={reduceMotion ? false : { opacity: 0, y: 16, scale: 0.985 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ duration: 0.42, ease: [0.22, 1, 0.36, 1] }}
    >
     <div className="mobile-brand">
      <a className="mobile-logo" href="https://www.maatramfoundation.com/" target="_blank" rel="noreferrer"><img src="/maatram-logo-4k.png" alt="Maatram Foundation logo"/></a>
      <b>Maatram<span>.</span></b>
     </div>
     <div className="eyebrow">WELCOME TO MAATRAM FOUNDATION</div>
     <h2>Sign in to continue</h2>
     <p className="muted">Enter your credentials. The correct workspace opens automatically.</p>
     <form onSubmit={signIn} className="login-form">
      <label>Username<input value={username} onChange={e=>setUsername(e.target.value)} required autoComplete="username" placeholder="Enter your username"/></label>
      <label>Password<PremiumPasswordInput value={password} onChange={e=>setPassword(e.target.value)} required autoComplete="current-password" placeholder="Enter your password"/></label>
      <div className="login-links">
       <button className="forgot-link" type="button" onClick={()=>{setShowRegister(true);setError('');setMessage('')}}>Register</button>
       <button className="forgot-link" type="button" onClick={()=>{setShowForgot(true);setError('');setForgotUser(username)}}>Forgot password?</button>
      </div>
      <button className="primary-btn full" disabled={busy}>{busy?'Signing in…':'Sign in'} <ArrowRight size={17}/></button>
     </form>
     <div className="login-divider"><span>or</span></div>
     <button type="button" className="github-btn full" onClick={signInWithGithub}><Github size={18}/> Continue with GitHub</button>
     {error&&<div className="error-msg" role="alert">{error}</div>}
     {message&&<div className="info-msg" role="status">{message}</div>}
    </motion.div>
   </section>
   <LoginOrb className="login-orb" size="panel"/>
   <AnimatePresence>
   {showForgot&&<motion.div className="modal-backdrop" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={()=>setShowForgot(false)}><motion.div className="modal small-modal" role="dialog" aria-modal="true" initial={reduceMotion ? false : { opacity: 0, scale: 0.96, y: 12 }} animate={{ opacity: 1, scale: 1, y: 0 }} exit={{ opacity: 0, scale: 0.97, y: 8 }} onClick={e=>e.stopPropagation()}><button className="modal-close" aria-label="Close password reset" onClick={()=>setShowForgot(false)}><X/></button><div className="modal-symbol"><Phone/></div><h2>Reset your password</h2><p className="muted">Enter the phone number linked to your account to request a one-time reset code.</p><form onSubmit={otpReady?reset:sendOtp} className="stack-form">{!otpReady?<><label>Phone number<input value={phone} onChange={e=>setPhone(e.target.value)} placeholder="Enter registered phone number" required/></label><label>Username<input value={forgotUser} onChange={e=>setForgotUser(e.target.value)} required/></label><button className="primary-btn full">Request reset code</button></>:<><label>One-time code<input value={otp} onChange={e=>setOtp(e.target.value)} placeholder="6-digit code" required/></label><label>New password<PremiumPasswordInput minLength="8" maxLength="72" value={newPassword} onChange={e=>setNewPassword(e.target.value)} autoComplete="new-password" required/></label><button className="primary-btn full">Reset password</button></>}</form>{error&&<div className="error-msg" role="alert">{error}</div>}{message&&<div className="info-msg" role="status">{message}</div>}<small className="muted">SMS delivery must be configured for production use.</small></motion.div></motion.div>}
   {showRegister&&<motion.div className="modal-backdrop" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={()=>{setShowRegister(false);setError("")}}><motion.div className="modal small-modal register-modal" role="dialog" aria-modal="true" aria-labelledby="register-title" initial={reduceMotion ? false : { opacity: 0, scale: 0.96, y: 12 }} animate={{ opacity: 1, scale: 1, y: 0 }} exit={{ opacity: 0, scale: 0.97, y: 8 }} onClick={e=>e.stopPropagation()}><button type="button" className="modal-close" onClick={()=>{setShowRegister(false);setRegisterForm({full_name:'',username:'',email:'',phone:'',password:'',confirm_password:''});setError("")}} aria-label="Close registration"><X/></button><div className="modal-symbol"><Users/></div><h2 id="register-title">Create student account</h2><p className="muted">Register as a student. Sign in with your username.</p><form onSubmit={register} className="stack-form"><label>Full name<input value={registerForm.full_name} onChange={e=>setRegisterForm({...registerForm,full_name:e.target.value})} autoComplete="name" maxLength="160" required/></label><label>Username<input value={registerForm.username} onChange={e=>setRegisterForm({...registerForm,username:e.target.value})} autoComplete="username" maxLength="100" required/></label><label>Email address<input type="email" value={registerForm.email} onChange={e=>setRegisterForm({...registerForm,email:e.target.value})} autoComplete="email" maxLength="160" required/></label><label>Phone number<input type="tel" value={registerForm.phone} onChange={e=>setRegisterForm({...registerForm,phone:e.target.value})} autoComplete="tel" minLength="8" maxLength="20" required/></label><label>Password<PremiumPasswordInput value={registerForm.password} onChange={e=>setRegisterForm({...registerForm,password:e.target.value})} autoComplete="new-password" minLength="8" maxLength="72" required/></label><label>Confirm password<PremiumPasswordInput value={registerForm.confirm_password} onChange={e=>setRegisterForm({...registerForm,confirm_password:e.target.value})} autoComplete="new-password" minLength="8" maxLength="72" required/></label><button className="primary-btn full" disabled={busy}>{busy?"Creating account...":"Create account"}</button></form>{error&&<div className="error-msg" role="alert">{error}</div>}</motion.div></motion.div>}
   </AnimatePresence>
  </div>
  );
}

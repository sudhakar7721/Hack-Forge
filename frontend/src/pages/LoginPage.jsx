import React from 'react';
import { ArrowRight, CheckCircle2, Github, Phone, Users, X } from 'lucide-react';
import LoginOrb from '../components/LoginOrb';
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
    <div className="login-card">
     <div className="mobile-brand">
      <a className="mobile-logo" href="https://www.maatramfoundation.com/" target="_blank" rel="noreferrer"><img src="/maatram-logo-4k.png" alt="Maatram Foundation logo"/></a>
      <b>Maatram<span>.</span></b>
     </div>
     <div className="eyebrow">WELCOME TO MAATRAM FOUNDATION</div>
     <h2>Sign in to continue</h2>
     <p className="muted">Enter your credentials. The correct workspace opens automatically.</p>
     <form onSubmit={signIn} className="login-form">
      <label>Username<input value={username} onChange={e=>setUsername(e.target.value)} required autoComplete="username"/></label>
      <label>Password<input type="password" value={password} onChange={e=>setPassword(e.target.value)} required autoComplete="current-password"/></label>
      <div className="login-links">
       <button className="forgot-link" type="button" onClick={()=>{setShowRegister(true);setError('');setMessage('')}}>Register</button>
       <button className="forgot-link" type="button" onClick={()=>{setShowForgot(true);setError('');setForgotUser(username)}}>Forgot password?</button>
      </div>
      <button className="primary-btn full" disabled={busy}>{busy?'Signing in…':'Sign in'} <ArrowRight size={17}/></button>
     </form>
     <div className="login-divider"><span>or</span></div>
     <button type="button" className="github-btn full" onClick={signInWithGithub}><Github size={18}/> Continue with GitHub</button>
     {error&&<div className="error-msg">{error}</div>}
     {message&&<div className="info-msg">{message}</div>}
    </div>
   </section>
   <LoginOrb className="login-orb" size="panel"/>
   {showForgot&&<div className="modal-backdrop"><div className="modal small-modal"><button className="modal-close" onClick={()=>setShowForgot(false)}><X/></button><div className="modal-symbol"><Phone/></div><h2>Reset your password</h2><p className="muted">Enter the phone number linked to your account. Demo mode displays an OTP on screen.</p><form onSubmit={otpReady?reset:sendOtp} className="stack-form">{!otpReady?<><label>Phone number<input value={phone} onChange={e=>setPhone(e.target.value)} placeholder="Enter registered phone number" required/></label><label>Username<input value={forgotUser} onChange={e=>setForgotUser(e.target.value)} required/></label><button className="primary-btn full">Get demo OTP</button></>:<><label>Demo OTP<input value={otp} onChange={e=>setOtp(e.target.value)} placeholder="123456" required/></label><label>New password<input type="password" minLength="8" value={newPassword} onChange={e=>setNewPassword(e.target.value)} required/></label><button className="primary-btn full">Reset password</button></>}</form>{error&&<div className="error-msg">{error}</div>}{message&&<div className="info-msg">{message}</div>}<small className="muted">Production SMS delivery must be integrated separately.</small></div></div>}
   {showRegister&&<div className="modal-backdrop"><div className="modal small-modal register-modal" role="dialog" aria-modal="true" aria-labelledby="register-title"><button type="button" className="modal-close" onClick={()=>{setShowRegister(false);setRegisterForm({full_name:'',username:'',email:'',phone:'',password:'',confirm_password:''});setError("")}} aria-label="Close registration"><X/></button><div className="modal-symbol"><Users/></div><h2 id="register-title">Create student account</h2><p className="muted">Register as a student. Sign in with your username.</p><form onSubmit={register} className="stack-form"><label>Full name<input value={registerForm.full_name} onChange={e=>setRegisterForm({...registerForm,full_name:e.target.value})} autoComplete="name" maxLength="160" required/></label><label>Username<input value={registerForm.username} onChange={e=>setRegisterForm({...registerForm,username:e.target.value})} autoComplete="username" maxLength="100" required/></label><label>Email address<input type="email" value={registerForm.email} onChange={e=>setRegisterForm({...registerForm,email:e.target.value})} autoComplete="email" maxLength="160" required/></label><label>Phone number<input type="tel" value={registerForm.phone} onChange={e=>setRegisterForm({...registerForm,phone:e.target.value})} autoComplete="tel" minLength="8" maxLength="20" required/></label><label>Password<input type="password" value={registerForm.password} onChange={e=>setRegisterForm({...registerForm,password:e.target.value})} autoComplete="new-password" minLength="8" maxLength="72" required/></label><label>Confirm password<input type="password" value={registerForm.confirm_password} onChange={e=>setRegisterForm({...registerForm,confirm_password:e.target.value})} autoComplete="new-password" minLength="8" maxLength="72" required/></label><button className="primary-btn full" disabled={busy}>{busy?"Creating account...":"Create account"}</button></form>{error&&<div className="error-msg">{error}</div>}</div></div>}
  </div>
  );
}

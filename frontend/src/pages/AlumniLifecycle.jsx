import React, { useEffect, useState } from 'react';
import { motion, useReducedMotion } from 'framer-motion';
import { ArrowRight, BadgeCheck, Bell, BriefcaseBusiness, Check, Clock3, GraduationCap, ShieldCheck, Sparkles } from 'lucide-react';

const initialAlumniProfile = {
  full_name: '',
  batch: '',
  department: '',
  passing_year: '',
  phone: '',
  personal_email: '',
  current_city: '',
  linkedin_profile: '',
  career_status: 'Working',
};

export function CourseCompletionPanel({ student, api, onSaved }) {
  const [form, setForm] = useState({
    course: student?.course || '',
    department: student?.department || '',
    course_completion_status: student?.course_completion_status || 'In Progress',
    passed_out_year: student?.passed_out_year || '',
    passing_month: student?.passing_month || '',
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [saved, setSaved] = useState('');

  useEffect(() => {
    setForm({
      course: student?.course || '',
      department: student?.department || '',
      course_completion_status: student?.course_completion_status || 'In Progress',
      passed_out_year: student?.passed_out_year || '',
      passing_month: student?.passing_month || '',
    });
  }, [student]);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError('');
    setSaved('');
    try {
      await api('/students/me/course-completion', {
        method: 'POST',
        body: JSON.stringify({ ...form, passing_month: form.passing_month || null }),
      });
      setSaved('Your course details have been submitted for review.');
      await onSaved();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  const isConverted = student?.alumni_conversion_status === 'Converted';
  return (
    <motion.section className="panel lifecycle-panel" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
      <div className="panel-head">
        <div><h3>Course completion & alumni journey</h3><p>Submit your passing details for administrator verification.</p></div>
        <span className={`lifecycle-status ${student?.alumni_conversion_status === 'Converted' ? 'is-complete' : ''}`}>
          {student?.alumni_conversion_status || 'Pending'}
        </span>
      </div>
      {isConverted ? (
        <div className="lifecycle-complete"><BadgeCheck/><div><b>You’re now part of the alumni community.</b><span>Your existing account and student record are still connected.</span></div></div>
      ) : (
        <form className="lifecycle-form" onSubmit={submit}>
          <label>Course<input required maxLength="150" value={form.course} onChange={e => setForm({ ...form, course: e.target.value })} placeholder="Your completed course"/></label>
          <label>Department<input maxLength="150" value={form.department} onChange={e => setForm({ ...form, department: e.target.value })} placeholder="Department"/></label>
          <label>Course completion status<select value={form.course_completion_status} onChange={e => setForm({ ...form, course_completion_status: e.target.value })}><option>Not Started</option><option>In Progress</option><option>Completed</option></select></label>
          <label>Year of passing<input type="number" min="1900" max="2100" required={form.course_completion_status === 'Completed'} value={form.passed_out_year} onChange={e => setForm({ ...form, passed_out_year: e.target.value })} placeholder="e.g. 2025"/></label>
          <label>Month of passing<select required={form.course_completion_status === 'Completed'} value={form.passing_month} onChange={e => setForm({ ...form, passing_month: e.target.value })}><option value="">Select month</option><option>April</option><option>September</option></select></label>
          <div className="lifecycle-form-foot">
            <p>Review status: <b>{student?.course_completion_verified ? 'Completion verified' : 'Awaiting administrator review'}</b></p>
            <button className="primary-btn" disabled={busy}>{busy ? 'Submitting…' : 'Save course details'} <ArrowRight size={16}/></button>
          </div>
        </form>
      )}
      {error && <div className="error-msg">{error}</div>}
      {saved && <div className="info-msg">{saved}</div>}
    </motion.section>
  );
}

export function AdminConversionCenter({ api }) {
  const [students, setStudents] = useState([]);
  const [history, setHistory] = useState([]);
  const [showHistory, setShowHistory] = useState(false);
  const [busyId, setBusyId] = useState(null);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');

  async function refresh() {
    setError('');
    try {
      const rows = await api('/admin/alumni-conversions');
      setStudents(rows);
    } catch (e) {
      setError(e.message);
    }
  }

  async function loadHistory() {
    try {
      setHistory(await api('/admin/alumni-conversions/history'));
      setShowHistory(true);
    } catch (e) {
      setError(e.message);
    }
  }

  useEffect(() => { refresh(); }, []);

  async function review(student, action) {
    setBusyId(student.id);
    setError('');
    setMessage('');
    try {
      if (action === 'verify') {
        await api(`/admin/alumni-conversions/${student.id}/verify`, { method: 'POST' });
        setMessage(`${student.full_name}’s course completion is verified. Choose approve or reject conversion.`);
      } else {
        const result = await api(`/admin/alumni-conversions/${student.id}/decision`, {
          method: 'POST',
          body: JSON.stringify({ decision: action }),
        });
        setMessage(result.message);
      }
      await refresh();
      if (showHistory) await loadHistory();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusyId(null);
    }
  }

  return (
    <motion.section className="panel conversion-center" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
      <div className="panel-head">
        <div><h3>Course completion & alumni conversion</h3><p>Verify submitted passing details, then approve or reject the role conversion.</p></div>
        <button className="outline-btn" onClick={loadHistory}><Clock3 size={16}/> Conversion history</button>
      </div>
      {error && <div className="error-msg">{error}</div>}
      {message && <div className="info-msg">{message}<button aria-label="Dismiss message" onClick={() => setMessage('')}>×</button></div>}
      <div className="conversion-list">
        {students.map(student => (
          <article className="conversion-record" key={student.id}>
            <div className="conversion-record-top">
              <div className="conversion-avatar"><GraduationCap/></div>
              <div className="conversion-record-name"><b>{student.full_name}</b><span>{student.course || 'Course not specified'}{student.department ? ` · ${student.department}` : ''}</span></div>
              <span className={`lifecycle-status ${student.alumni_conversion_status === 'Converted' ? 'is-complete' : ''}`}>{student.alumni_conversion_status}</span>
            </div>
            <div className="conversion-facts">
              <span><small>Course completion</small><b>{student.course_completion_status}</b></span>
              <span><small>Passed</small><b>{student.passing_month || '—'} {student.passed_out_year || ''}</b></span>
              <span><small>Verification</small><b>{student.course_completion_verified ? 'Verified' : 'Needs review'}</b></span>
            </div>
            {student.alumni_conversion_status !== 'Converted' && (
              <div className="conversion-actions">
                {!student.course_completion_verified ? (
                  <button className="primary-btn" disabled={busyId === student.id} onClick={() => review(student, 'verify')}><ShieldCheck size={16}/> {busyId === student.id ? 'Saving…' : 'Verify completion'}</button>
                ) : (
                  <>
                    <button className="primary-btn" disabled={busyId === student.id} onClick={() => review(student, 'Approved')}><Check size={16}/> Approve & convert</button>
                    <button className="outline-btn reject-action" disabled={busyId === student.id} onClick={() => review(student, 'Rejected')}>Reject conversion</button>
                  </>
                )}
              </div>
            )}
          </article>
        ))}
        {!students.length && <div className="lifecycle-empty"><Check/><b>No course completions awaiting review</b><span>Students who submit passing details will appear here.</span></div>}
      </div>
      {showHistory && <div className="history-block">
        <div className="panel-head"><div><h3>Conversion history</h3><p>Latest 500 student completion and administrator actions.</p></div><button className="outline-btn" onClick={() => setShowHistory(false)}>Hide history</button></div>
        <div className="table-wrap"><table><thead><tr><th>STUDENT</th><th>ACTION</th><th>DETAILS</th><th>BY</th><th>DATE</th></tr></thead><tbody>
          {history.map(item => <tr key={item.id}><td>{item.student_name}</td><td>{item.action.replaceAll('_', ' ')}</td><td>{item.note || '—'}</td><td>{item.performed_by}</td><td>{item.created_at ? new Date(item.created_at).toLocaleString() : '—'}</td></tr>)}
          {!history.length && <tr><td className="empty" colSpan="5">No conversion history yet.</td></tr>}
        </tbody></table></div>
      </div>}
    </motion.section>
  );
}

export function AlumniOnboarding({ api, user, student, setMessage, setError }) {
  const [form, setForm] = useState({ ...initialAlumniProfile });
  const [busy, setBusy] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [saved, setSaved] = useState(false);
  const completedFields = ['full_name', 'batch', 'department', 'passing_year', 'phone', 'personal_email', 'current_city', 'career_status']
    .filter(key => String(form[key] || '').trim()).length;
  const progress = Math.round(completedFields / 8 * 100);

  useEffect(() => {
    let active = true;
    api('/alumni/onboarding')
      .then(profile => {
        if (!active) return;
        setForm(current => ({
          ...initialAlumniProfile,
          ...Object.fromEntries(Object.entries(profile).map(([key, value]) => [key, value ?? ''])),
          full_name: profile.full_name || user.display_name || '',
          department: profile.department || student?.department || '',
          passing_year: profile.passing_year || student?.passed_out_year || '',
          phone: profile.phone || user.phone || '',
          career_status: profile.career_status || 'Working',
        }));
        setSaved(Boolean(profile.batch && profile.department && profile.personal_email));
        setLoaded(true);
      })
      .catch(e => { if (active) { setError(e.message); setLoaded(true); } });
    return () => { active = false; };
  }, [api, setError, student?.department, student?.passed_out_year, user.display_name, user.phone]);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      await api('/alumni/onboarding', {
        method: 'PUT',
        body: JSON.stringify({ ...form, passing_year: Number(form.passing_year) }),
      });
      setSaved(true);
      setMessage('Your alumni profile has been saved.');
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <motion.section className="panel lifecycle-panel onboarding-panel" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
      <div className="panel-head"><div><span className="eyebrow">YOUR NEXT CHAPTER</span><h3>Complete your alumni profile</h3><p>Share a few details to help Maatram stay connected to your journey.</p></div><BriefcaseBusiness className="onboarding-mark"/></div>
      {!loaded ? <p className="muted">Loading your saved profile…</p> : (
        <>
        <div className="onboarding-progress"><div><span>PROFILE COMPLETENESS</span><b>{progress}%</b></div><div className="onboarding-progress-track" role="progressbar" aria-label="Alumni profile completeness" aria-valuemin="0" aria-valuemax="100" aria-valuenow={progress}><i style={{ width: `${progress}%` }}/></div></div>
        <form className="lifecycle-form" onSubmit={submit}>
          <label>Full name<input autoComplete="name" required maxLength="160" value={form.full_name} onChange={e => setForm({ ...form, full_name: e.target.value })}/></label>
          <label>Batch<input required maxLength="80" placeholder="e.g. 2021–2025" value={form.batch} onChange={e => setForm({ ...form, batch: e.target.value })}/></label>
          <label>Department<input required maxLength="150" value={form.department} onChange={e => setForm({ ...form, department: e.target.value })}/></label>
          <label>Year of passing<input type="number" required min="1900" max="2100" value={form.passing_year} onChange={e => setForm({ ...form, passing_year: e.target.value })}/></label>
          <label>Phone number<input type="tel" required minLength="8" maxLength="20" autoComplete="tel" value={form.phone} onChange={e => setForm({ ...form, phone: e.target.value })}/></label>
          <label>Personal email<input type="email" required maxLength="160" autoComplete="email" value={form.personal_email} onChange={e => setForm({ ...form, personal_email: e.target.value })}/></label>
          <label>Current city<input required maxLength="120" autoComplete="address-level2" value={form.current_city} onChange={e => setForm({ ...form, current_city: e.target.value })}/></label>
          <label>LinkedIn profile<input type="url" maxLength="500" placeholder="https://www.linkedin.com/in/…" value={form.linkedin_profile} onChange={e => setForm({ ...form, linkedin_profile: e.target.value })}/></label>
          <label>Career status<select required value={form.career_status} onChange={e => setForm({ ...form, career_status: e.target.value })}><option>Working</option><option>Higher Studies</option><option>Business</option><option>Preparing for Opportunities</option><option>Seeking Job</option><option>Other</option><option>Employed</option><option>Self-employed</option><option>Studying</option><option>Seeking opportunities</option></select></label>
          <div className="lifecycle-form-foot"><p>{saved ? 'Your profile is saved. You can update it anytime.' : 'You can finish this later; your alumni access is already active.'}</p><button className="primary-btn" disabled={busy}>{busy ? 'Saving…' : 'Save alumni profile'} <ArrowRight size={16}/></button></div>
        </form>
        </>
      )}
    </motion.section>
  );
}

export function AlumniWelcome({ notification, onComplete, onClose }) {
  const reduceMotion = useReducedMotion();
  if (!notification) return null;
  return (
    <div className="modal-backdrop alumni-welcome-backdrop" role="presentation">
      <motion.section className="alumni-welcome-modal" role="dialog" aria-modal="true" aria-labelledby="alumni-welcome-title" initial={{ opacity: 0, scale: 0.94, y: 16 }} animate={{ opacity: 1, scale: 1, y: 0 }} transition={{ duration: 0.35 }}>
        <button type="button" className="modal-close alumni-welcome-close" onClick={onClose} aria-label="Close welcome">×</button>
        <div className="alumni-orbit orbit-one"/><div className="alumni-orbit orbit-two"/>
        <motion.div className="alumni-cap-stage" animate={reduceMotion ? undefined : { y: [0, -7, 0], rotate: [-2, 2, -2] }} transition={{ duration: 4, repeat: Infinity, ease: 'easeInOut' }}>
          <span className="alumni-particle particle-one"/><span className="alumni-particle particle-two"/><GraduationCap size={64}/>
        </motion.div>
        <span className="banner-chip"><Sparkles size={13}/> THE JOURNEY CONTINUES</span>
        <h2 id="alumni-welcome-title">{notification.title}</h2>
        <p>{notification.message}</p>
        <div className="welcome-privilege"><BadgeCheck/><span>Your username, password and student history remain connected to this account.</span></div>
        <button className="primary-btn full" onClick={onComplete}>Complete My Alumni Profile <ArrowRight size={17}/></button>
        <button className="welcome-later" onClick={onClose}>I’ll do this later</button>
      </motion.section>
    </div>
  );
}

export function NotificationsPanel({ notifications, markRead, markAllRead, openLink, api }) {
  const [prefs, setPrefs] = useState(null);
  const [showPrefs, setShowPrefs] = useState(false);

  async function togglePrefs() {
    if (!showPrefs && !prefs && api) {
      try { setPrefs(await api('/mentorship/notification-preferences')); } catch {}
    }
    setShowPrefs(v => !v);
  }

  async function updatePref(key, value) {
    const next = { ...prefs, [key]: value };
    setPrefs(next);
    if (api) {
      try { await api('/mentorship/notification-preferences', { method: 'PUT', body: JSON.stringify(next) }); } catch {}
    }
  }

  const hasUnread = notifications.some(item => !item.read_at);
  return (
    <section className="panel lifecycle-panel">
      <div className="panel-head">
        <div><h3>Your notifications</h3><p>Important updates are saved to your account.</p></div>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
          {hasUnread && markAllRead && <button type="button" className="outline-btn" onClick={markAllRead}>Mark all read</button>}
          {api && <button type="button" className="outline-btn" onClick={togglePrefs}>Preferences</button>}
          <Bell className="onboarding-mark"/>
        </div>
      </div>
      {showPrefs && prefs && (
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, padding: '12px 14px', marginBottom: 14, borderRadius: 12, background: '#fafaf5', border: '1px solid #e9e6d8' }}>
          {[['assignments', 'Assignments'], ['sessions', 'Sessions'], ['learning_plans', 'Learning Plans'], ['help_requests', 'Help Requests'], ['messages', 'Messages'], ['feedback', 'Feedback']].map(([key, label]) => (
            <label key={key} style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 12, fontWeight: 700 }}>
              <input type="checkbox" checked={Boolean(prefs[key])} onChange={e => updatePref(key, e.target.checked)}/>
              {label}
            </label>
          ))}
        </div>
      )}
      <div className="notification-list">
        {notifications.map(item => (
          <article className={`notification-item ${item.read_at ? '' : 'unread'}`} key={item.id}>
            <div className="notification-icon"><Bell size={17}/></div>
            <div><b>{item.title}</b><p>{item.message}</p><small>{item.created_at ? new Date(item.created_at).toLocaleString() : 'Recently'}</small></div>
            {item.link && <button className="text-btn" onClick={() => openLink(item.link)}>Open</button>}
            {!item.read_at && <button className="outline-btn" onClick={() => markRead(item.id)}>Mark read</button>}
          </article>
        ))}
        {!notifications.length && <div className="lifecycle-empty"><Bell/><b>You’re all caught up</b><span>New updates will appear here.</span></div>}
      </div>
    </section>
  );
}

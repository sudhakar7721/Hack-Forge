import React, { useEffect, useState } from 'react';
import { safeExternalUrl } from '../utils/safeUrl';
import {
  Award,
  BookOpen,
  CalendarClock,
  CheckCircle2,
  ClipboardList,
  Compass,
  Download,
  GraduationCap,
  HeartHandshake,
  LifeBuoy,
  MessageSquare,
  Plus,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Star,
  Target,
  Upload,
  Users,
} from 'lucide-react';
import {
  ConnectionBridge,
  MentorshipShell,
  StarPicker,
  ThreadPanel,
  csvToList,
  downloadAuthorizedFile,
  statusTone,
} from './MentorshipShared';

const EXPERTISE_DEFAULTS = [
  'Data Analytics', 'Python Development', 'Web Development', 'Software Engineering',
  'Artificial Intelligence', 'Career Guidance', 'Resume Preparation', 'Interview Preparation',
  'Communication Skills', 'Higher Studies', 'Entrepreneurship', 'Project Guidance', 'Internship Guidance',
];

const WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];

const HELP_CATEGORIES = [
  'Academic Guidance', 'Career Guidance', 'Resume Review', 'Interview Preparation',
  'Project Support', 'Technical Doubts', 'Internship Guidance', 'Communication Skills',
  'Personal Development', 'Higher Studies Guidance', 'Other Approved Support',
];

export function StudentMentorshipDashboard({ api, user, setMessage, setError }) {
  const [tab, setTab] = useState('Overview');
  const [loading, setLoading] = useState(true);
  const [assignments, setAssignments] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [plans, setPlans] = useState([]);
  const [helpRequests, setHelpRequests] = useState([]);
  const [activities, setActivities] = useState([]);
  const [feedbacks, setFeedbacks] = useState([]);

  const [sessionForm, setSessionForm] = useState({ title: '', session_date: '', start_time: '18:00', end_time: '19:00', session_mode: 'Online', meeting_location_or_link: '', discussion_topics: '' });
  const [helpForm, setHelpForm] = useState({ title: '', category: 'Career Guidance', description: '', preferred_support_mode: 'Online', urgency_level: 'Medium' });
  const [reassignReason, setReassignReason] = useState('');
  const [fbForm, setFbForm] = useState({ assignment_id: '', ratings: { guidance_quality: 5, communication: 5, helpfulness: 5, learning_support: 5, session_experience: 5 }, suggestions: '', is_anonymous: false });

  async function load() {
    setLoading(true);
    try {
      const [a, s, p, h, act, fb] = await Promise.all([
        api('/mentorship/assignments'),
        api('/mentorship/sessions'),
        api('/mentorship/learning-plans'),
        api('/mentorship/help-requests'),
        api('/mentorship/activity-logs'),
        api('/mentorship/feedback'),
      ]);
      setAssignments(a);
      setSessions(s);
      setPlans(p);
      setHelpRequests(h);
      setActivities(act);
      setFeedbacks(fb);
    } catch (e) { setError(e.message); }
    finally { setLoading(false); }
  }

  useEffect(() => { load(); }, []);

  const current = assignments.find(a => a.status === 'Active') || assignments.find(a => a.status === 'Pending Confirmation') || null;
  const pendingTasks = plans.flatMap(p => (p.milestones || []).filter(m => m.status !== 'Completed').map(m => ({ ...m, planTitle: p.title })));

  async function requestSession(e) {
    e.preventDefault();
    if (!current) return setError('You need an active mentor assignment first.');
    try {
      await api('/mentorship/sessions', { method: 'POST', body: JSON.stringify({ ...sessionForm, assignment_id: current.id }) });
      setSessionForm({ title: '', session_date: '', start_time: '18:00', end_time: '19:00', session_mode: 'Online', meeting_location_or_link: '', discussion_topics: '' });
      setMessage('Mentorship session requested.');
      await load();
    } catch (err) { setError(err.message); }
  }

  async function submitHelp(e) {
    e.preventDefault();
    try {
      await api('/mentorship/help-requests', { method: 'POST', body: JSON.stringify(helpForm) });
      setHelpForm({ title: '', category: 'Career Guidance', description: '', preferred_support_mode: 'Online', urgency_level: 'Medium' });
      setMessage('Private support request submitted.');
      await load();
    } catch (err) { setError(err.message); }
  }

  async function uploadAttachment(reqId, file) {
    if (!file) return;
    const body = new FormData();
    body.append('file', file);
    try {
      await api(`/mentorship/help-requests/${reqId}/attachments`, { method: 'POST', body });
      setMessage('Attachment uploaded securely.');
      await load();
    } catch (err) { setError(err.message); }
  }

  async function updateMilestone(mId, status, student_submission) {
    try {
      await api(`/mentorship/milestones/${mId}`, { method: 'PATCH', body: JSON.stringify({ status, student_submission }) });
      setMessage('Milestone progress updated.');
      await load();
    } catch (err) { setError(err.message); }
  }

  async function requestReassignment() {
    if (!current || reassignReason.trim().length < 5) {
      setError('Enter a reason (at least 5 characters) to request mentor reassignment.');
      return;
    }
    try {
      await api('/mentorship/reassignment-requests', { method: 'POST', body: JSON.stringify({ assignment_id: current.id, reason: reassignReason }) });
      setReassignReason('');
      setMessage('Reassignment request sent to Admin for review.');
      await load();
    } catch (err) { setError(err.message); }
  }

  async function submitFeedback(e) {
    e.preventDefault();
    const aid = fbForm.assignment_id ? Number(fbForm.assignment_id) : current?.id;
    if (!aid) return setError('No mentorship assignment selected.');
    try {
      await api('/mentorship/feedback', {
        method: 'POST',
        body: JSON.stringify({
          assignment_id: aid,
          ratings: fbForm.ratings,
          suggestions: fbForm.suggestions,
          is_anonymous: fbForm.is_anonymous,
        }),
      });
      setFbForm(f => ({ ...f, suggestions: '', is_anonymous: false }));
      setMessage('Thank you! Your mentorship feedback was submitted.');
      await load();
    } catch (err) { setError(err.message); }
  }

  const tabs = [
    ['Overview', Compass], ['Sessions', CalendarClock], ['Learning Plans', Target],
    ['Private Support', LifeBuoy], ['Messages', MessageSquare], ['Feedback', Star],
  ];

  return (
    <MentorshipShell
      eyebrow="STUDENT MENTORSHIP & PRIVATE SUPPORT"
      title="Your Guidance Journey"
      description="Connect privately with your assigned Maatram Alumni mentor, track personalized learning milestones, schedule sessions, and request confidential support."
      icon={GraduationCap}
    >
      <div className="mentor-tabs" role="tablist">
        {tabs.map(([label, Icon]) => (
          <button key={label} type="button" role="tab" aria-selected={tab === label} className={`mentor-tab ${tab === label ? 'is-active' : ''}`} onClick={() => setTab(label)}>
            <Icon size={15}/> {label}
          </button>
        ))}
        <button type="button" className="mentor-tab" style={{ marginLeft: 'auto' }} onClick={load}><RefreshCw size={14}/> Refresh</button>
      </div>

      {loading && <div className="mentor-card"><div className="m-empty">Loading your mentorship workspace...</div></div>}

      {!loading && tab === 'Overview' && (
        <>
          <div className="mentor-kpi-grid">
            <div className="mentor-kpi"><div className="mentor-kpi-top">Mentor Status <span className="mentor-kpi-icon"><HeartHandshake size={16}/></span></div><strong>{current ? current.status : 'Unassigned'}</strong><small>{current?.mentor?.alumni_name || 'Awaiting Admin assignment'}</small></div>
            <div className="mentor-kpi"><div className="mentor-kpi-top">Upcoming Sessions <span className="mentor-kpi-icon"><CalendarClock size={16}/></span></div><strong>{sessions.filter(s => ['Requested', 'Scheduled', 'Confirmed', 'Rescheduled'].includes(s.status)).length}</strong><small>{sessions.filter(s => s.status === 'Completed').length} completed</small></div>
            <div className="mentor-kpi"><div className="mentor-kpi-top">Pending Tasks <span className="mentor-kpi-icon"><ClipboardList size={16}/></span></div><strong>{pendingTasks.length}</strong><small>Across {plans.length} learning plan{plans.length === 1 ? '' : 's'}</small></div>
            <div className="mentor-kpi"><div className="mentor-kpi-top">Private Requests <span className="mentor-kpi-icon"><ShieldCheck size={16}/></span></div><strong>{helpRequests.filter(h => !['Resolved', 'Closed'].includes(h.status)).length}</strong><small>{helpRequests.length} total submitted</small></div>
          </div>

          <div className="mentor-card">
            <div className="mentor-card-head">
              <div><h3>Your Mentor Connection</h3><p className="m-sub">Live relationship overview and transparent rule-based match breakdown</p></div>
              {current?.started_at && <span className="m-badge teal">Started {new Date(current.started_at).toLocaleDateString()}</span>}
            </div>
            {current ? (
              <div style={{ display: 'grid', gap: 14 }}>
                <ConnectionBridge
                  studentName={user.display_name}
                  studentMeta={current.student?.department || 'Maatram Student'}
                  mentorName={current.mentor?.alumni_name}
                  mentorMeta={`${current.mentor?.current_designation || 'Alumni Mentor'}${current.mentor?.current_company ? ` · ${current.mentor.current_company}` : ''}`}
                  score={current.match_score}
                  status={current.status}
                />
                <div className="m-chips">
                  {(current.mentor?.mentorship_expertise || []).map(x => <span key={x} className="m-badge teal">{x}</span>)}
                  {(current.match_reasons || []).map(r => <span key={r} className="m-badge ok">{r}</span>)}
                </div>
                <div className="m-item">
                  <div className="m-item-head"><b>Mentor Profile & Availability</b><span className="m-badge">{current.mentor?.mentorship_mode} · {current.mentor?.preferred_contact_method}</span></div>
                  <small>Domain: {current.mentor?.professional_domain} · Experience: {current.mentor?.years_experience ?? '—'} yrs · Location: {current.mentor?.location || 'Flexible'}</small>
                  <small>Available: {(current.mentor?.available_days || []).join(', ') || 'Flexible'} {(current.mentor?.available_time_slots || []).join(', ')}</small>
                  {current.mentor?.motivation && <div style={{ fontSize: 12 }}>{current.mentor.motivation}</div>}
                </div>
                <div className="m-item">
                  <b>Request Mentor Reassignment</b>
                  <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                    <input style={{ flex: 1, minWidth: 220, padding: '9px 11px', borderRadius: 10, border: '1px solid var(--m-border)', background: 'var(--m-surface)', color: 'var(--m-ink)' }} placeholder="Explain why you need a different mentor..." value={reassignReason} onChange={e => setReassignReason(e.target.value)}/>
                    <button type="button" className="m-btn" onClick={requestReassignment}>Request reassignment</button>
                  </div>
                </div>
              </div>
            ) : (
              <div className="m-empty">No mentor has been assigned yet. Submit a Private Support request if you need immediate guidance.</div>
            )}
          </div>

          <div className="mentor-two-col">
            <div className="mentor-card">
              <div className="mentor-card-head"><div><h3>Learning Goals & Pending Tasks</h3><p className="m-sub">From your active learning plans</p></div></div>
              {pendingTasks.length ? (
                <div style={{ display: 'grid', gap: 8 }}>
                  {pendingTasks.slice(0, 6).map(m => (
                    <div key={m.id} className="m-item">
                      <div className="m-item-head"><b>{m.title}</b><span className={`m-badge ${statusTone(m.status)}`}>{m.status}</span></div>
                      <small>{m.planTitle} · {m.task_type}{m.due_date ? ` · Due ${m.due_date}` : ''}</small>
                    </div>
                  ))}
                </div>
              ) : <div className="m-empty">No pending tasks yet.</div>}
            </div>
            <div className="mentor-card">
              <div className="mentor-card-head"><div><h3>Progress Timeline</h3><p className="m-sub">Recent mentorship activities</p></div></div>
              {activities.length ? (
                <div className="m-timeline">
                  {activities.slice(0, 8).map(act => (
                    <div key={act.id} className="m-timeline-item">
                      <div style={{ fontSize: 12, fontWeight: 700 }}>{act.summary}</div>
                      <small>{act.created_at ? new Date(act.created_at).toLocaleString() : ''}</small>
                    </div>
                  ))}
                </div>
              ) : <div className="m-empty">No activity recorded yet.</div>}
            </div>
          </div>
        </>
      )}

      {!loading && tab === 'Sessions' && (
        <div className="mentor-two-col">
          <div className="mentor-card">
            <div className="mentor-card-head"><div><h3>Request a Mentorship Session</h3><p className="m-sub">Conflicts and time ranges are validated automatically</p></div></div>
            <form className="m-form" onSubmit={requestSession}>
              <label className="span-2">Session Title<input required value={sessionForm.title} onChange={e => setSessionForm({ ...sessionForm, title: e.target.value })} placeholder="e.g., Resume review & internship roadmap"/></label>
              <label>Date<input type="date" required value={sessionForm.session_date} onChange={e => setSessionForm({ ...sessionForm, session_date: e.target.value })}/></label>
              <label>Mode<select value={sessionForm.session_mode} onChange={e => setSessionForm({ ...sessionForm, session_mode: e.target.value })}><option>Online</option><option>Offline</option><option>Hybrid</option></select></label>
              <label>Start Time<input type="time" required value={sessionForm.start_time} onChange={e => setSessionForm({ ...sessionForm, start_time: e.target.value })}/></label>
              <label>End Time<input type="time" required value={sessionForm.end_time} onChange={e => setSessionForm({ ...sessionForm, end_time: e.target.value })}/></label>
              <label className="span-2">Meeting Location or HTTPS Link (optional)<input value={sessionForm.meeting_location_or_link} onChange={e => setSessionForm({ ...sessionForm, meeting_location_or_link: e.target.value })} placeholder="Room / https://..."/></label>
              <label className="span-2">Discussion Topics<textarea rows={3} value={sessionForm.discussion_topics} onChange={e => setSessionForm({ ...sessionForm, discussion_topics: e.target.value })} placeholder="Questions or topics you want to cover"/></label>
              <div className="span-2"><button className="m-btn primary" disabled={!current || current.status !== 'Active'}><Plus size={14}/> Request session</button></div>
            </form>
          </div>
          <div className="mentor-card">
            <div className="mentor-card-head"><div><h3>Your Sessions</h3><p className="m-sub">Upcoming & completed guidance sessions</p></div></div>
            <div style={{ display: 'grid', gap: 10 }}>
              {sessions.map(s => (
                <div key={s.id} className="m-item">
                  <div className="m-item-head"><b>{s.title}</b><span className={`m-badge ${statusTone(s.status)}`}>{s.status}</span></div>
                  <small>{s.session_date} · {s.start_time}–{s.end_time} · {s.session_mode} · Mentor: {s.mentor_name}</small>
                  {s.discussion_topics && <div style={{ fontSize: 12 }}>{s.discussion_topics}</div>}
                  {s.session_notes && <div style={{ fontSize: 12 }}><b>Notes:</b> {s.session_notes}</div>}
                  {s.follow_up_actions && <div style={{ fontSize: 12 }}><b>Follow-up:</b> {s.follow_up_actions}</div>}
                </div>
              ))}
              {!sessions.length && <div className="m-empty">No sessions scheduled yet.</div>}
            </div>
          </div>
        </div>
      )}

      {!loading && tab === 'Learning Plans' && (
        <div style={{ display: 'grid', gap: 14 }}>
          {plans.map(p => (
            <div key={p.id} className="mentor-card">
              <div className="mentor-card-head">
                <div><h3>{p.title}</h3><p className="m-sub">{p.skill_domain} · Mentor: {p.mentor_name}{p.target_completion_date ? ` · Target: ${p.target_completion_date}` : ''}</p></div>
                <span className={`m-badge ${statusTone(p.status)}`}>{p.status} · {p.progress_percent}%</span>
              </div>
              <p style={{ fontSize: 12, marginTop: 0 }}>{p.objective}</p>
              <div className="m-progress" style={{ marginBottom: 12 }}><i style={{ width: `${p.progress_percent}%` }}/></div>
              <div className="m-chips" style={{ marginBottom: 12 }}>
                {(p.recommended_technologies || []).map(t => <span key={t} className="m-badge teal">{t}</span>)}
                {(p.learning_resources || []).map(r => { const safe = safeExternalUrl(r.url); return safe ? <a key={r.url} className="m-badge" href={safe} target="_blank" rel="noopener noreferrer">{r.title} ↗</a> : null; })}
              </div>
              <div style={{ display: 'grid', gap: 8 }}>
                {(p.milestones || []).map(m => (
                  <div key={m.id} className="m-item">
                    <div className="m-item-head"><b>{m.title}</b><span className={`m-badge ${statusTone(m.status)}`}>{m.task_type} · {m.status}</span></div>
                    {m.description && <div style={{ fontSize: 12 }}>{m.description}</div>}
                    {m.mentor_feedback && <small><b>Mentor feedback:</b> {m.mentor_feedback}</small>}
                    <div className="m-btn-row">
                      {m.status !== 'In Progress' && m.status !== 'Completed' && (
                        <button type="button" className="m-btn" onClick={() => updateMilestone(m.id, 'In Progress', m.student_submission)}>Start</button>
                      )}
                      {m.status !== 'Completed' && (
                        <button type="button" className="m-btn teal" onClick={() => updateMilestone(m.id, 'Completed', window.prompt('Optional completion note / submission link:', m.student_submission || '') || m.student_submission)}>
                          <CheckCircle2 size={14}/> Mark Completed
                        </button>
                      )}
                    </div>
                  </div>
                ))}
                {!(p.milestones || []).length && <div className="m-empty">Your mentor has not added milestones yet.</div>}
              </div>
            </div>
          ))}
          {!plans.length && <div className="mentor-card"><div className="m-empty">No learning plans created for you yet.</div></div>}
        </div>
      )}

      {!loading && tab === 'Private Support' && (
        <div className="mentor-two-col">
          <div className="mentor-card">
            <div className="mentor-card-head"><div><h3>Submit Private Support Request</h3><p className="m-sub">Strictly private — never shown in the public Alumni Community Feed</p></div></div>
            <form className="m-form" onSubmit={submitHelp}>
              <label className="span-2">Request Title<input required value={helpForm.title} onChange={e => setHelpForm({ ...helpForm, title: e.target.value })} placeholder="Concise summary of what you need help with"/></label>
              <label>Category<select value={helpForm.category} onChange={e => setHelpForm({ ...helpForm, category: e.target.value })}>{HELP_CATEGORIES.map(c => <option key={c}>{c}</option>)}</select></label>
              <label>Urgency<select value={helpForm.urgency_level} onChange={e => setHelpForm({ ...helpForm, urgency_level: e.target.value })}>{['Low', 'Medium', 'High', 'Urgent'].map(u => <option key={u}>{u}</option>)}</select></label>
              <label>Preferred Mode<select value={helpForm.preferred_support_mode} onChange={e => setHelpForm({ ...helpForm, preferred_support_mode: e.target.value })}>{['Online', 'Offline', 'Hybrid', 'In-app'].map(m => <option key={m}>{m}</option>)}</select></label>
              <label className="span-2">Description<textarea required minLength={10} rows={4} value={helpForm.description} onChange={e => setHelpForm({ ...helpForm, description: e.target.value })} placeholder="Describe your question, goal, or challenge privately..."/></label>
              <div className="span-2"><button className="m-btn primary"><LifeBuoy size={14}/> Submit private request</button></div>
            </form>
          </div>
          <div className="mentor-card">
            <div className="mentor-card-head"><div><h3>Your Private Requests</h3><p className="m-sub">Track review, assignment, and resolution</p></div></div>
            <div style={{ display: 'grid', gap: 10 }}>
              {helpRequests.map(h => (
                <div key={h.id} className="m-item">
                  <div className="m-item-head"><b>{h.title}</b><span className={`m-badge ${statusTone(h.status)}`}>{h.status}</span></div>
                  <small>{h.category} · Urgency: {h.urgency_level}{h.assigned_mentor_name ? ` · Mentor: ${h.assigned_mentor_name}` : ''}</small>
                  <div style={{ fontSize: 12 }}>{h.description}</div>
                  {h.resolution_note && <div style={{ fontSize: 12 }}><b>Response:</b> {h.resolution_note}</div>}
                  <div className="m-btn-row">
                    <label className="m-btn" style={{ cursor: 'pointer' }}>
                      <Upload size={13}/> Attach file
                      <input type="file" hidden accept=".png,.jpg,.jpeg,.webp,.pdf,.doc,.docx" onChange={e => uploadAttachment(h.id, e.target.files?.[0])}/>
                    </label>
                    {(h.attachments || []).map(a => (
                      <button key={a.id} type="button" className="m-btn" onClick={() => downloadAuthorizedFile(a.download_url, a.file_name).catch(err => setError(err.message))}>
                        <Download size={13}/> {a.file_name}
                      </button>
                    ))}
                  </div>
                </div>
              ))}
              {!helpRequests.length && <div className="m-empty">No private support requests submitted yet.</div>}
            </div>
          </div>
        </div>
      )}

      {!loading && tab === 'Messages' && (
        <ThreadPanel api={api} user={user} assignments={assignments} helpRequests={helpRequests} setMessage={setMessage} setError={setError}/>
      )}

      {!loading && tab === 'Feedback' && (
        <div className="mentor-two-col">
          <div className="mentor-card">
            <div className="mentor-card-head"><div><h3>Submit Mentor Feedback</h3><p className="m-sub">Private evaluation used only to improve mentorship quality</p></div></div>
            <form className="m-form" onSubmit={submitFeedback}>
              <div className="span-2" style={{ display: 'grid', gap: 10 }}>
                <StarPicker label="Mentor Guidance Quality" value={fbForm.ratings.guidance_quality} onChange={v => setFbForm({ ...fbForm, ratings: { ...fbForm.ratings, guidance_quality: v } })}/>
                <StarPicker label="Communication" value={fbForm.ratings.communication} onChange={v => setFbForm({ ...fbForm, ratings: { ...fbForm.ratings, communication: v } })}/>
                <StarPicker label="Helpfulness" value={fbForm.ratings.helpfulness} onChange={v => setFbForm({ ...fbForm, ratings: { ...fbForm.ratings, helpfulness: v } })}/>
                <StarPicker label="Learning Support" value={fbForm.ratings.learning_support} onChange={v => setFbForm({ ...fbForm, ratings: { ...fbForm.ratings, learning_support: v } })}/>
                <StarPicker label="Session Experience" value={fbForm.ratings.session_experience} onChange={v => setFbForm({ ...fbForm, ratings: { ...fbForm.ratings, session_experience: v } })}/>
              </div>
              <label className="span-2">Suggestions<textarea rows={3} value={fbForm.suggestions} onChange={e => setFbForm({ ...fbForm, suggestions: e.target.value })}/></label>
              <label className="span-2" style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <input type="checkbox" style={{ width: 'auto' }} checked={fbForm.is_anonymous} onChange={e => setFbForm({ ...fbForm, is_anonymous: e.target.checked })}/>
                Submit anonymously to mentor/reviewers
              </label>
              <div className="span-2"><button className="m-btn primary" disabled={!current}>Submit Feedback</button></div>
            </form>
          </div>
          <div className="mentor-card">
            <h3>Feedback History</h3>
            <div style={{ display: 'grid', gap: 10, marginTop: 12 }}>
              {feedbacks.map(f => (
                <div key={f.id} className="m-item">
                  <div className="m-item-head"><b>{f.author_name} → {f.subject_name}</b><span className="m-badge ok">{f.average_rating} / 5</span></div>
                  {f.suggestions && <div style={{ fontSize: 12 }}>{f.suggestions}</div>}
                  <small>{f.created_at ? new Date(f.created_at).toLocaleString() : ''}</small>
                </div>
              ))}
              {!feedbacks.length && <div className="m-empty">No mentorship feedback submitted yet.</div>}
            </div>
          </div>
        </div>
      )}
    </MentorshipShell>
  );
}

export function AlumniMentorshipDashboard({ api, user, setMessage, setError }) {
  const [tab, setTab] = useState('Mentor Profile');
  const [loading, setLoading] = useState(true);
  const [profileState, setProfileState] = useState({ registered: false, profile: null });
  const [form, setForm] = useState({
    professional_domain: '', current_company: '', current_designation: '', years_experience: '',
    technical_skills_text: '', mentorship_expertise: [], preferred_student_domains_text: '',
    max_students: 3, available_days: [], available_time_slots_text: '18:00-19:00',
    mentorship_mode: 'Online', preferred_contact_method: 'In-app', location: '', motivation: '',
    mentor_status: 'Available',
  });
  const [assignments, setAssignments] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [plans, setPlans] = useState([]);
  const [helpRequests, setHelpRequests] = useState([]);
  const [badges, setBadges] = useState([]);
  const [feedbacks, setFeedbacks] = useState([]);

  const [planForm, setPlanForm] = useState({ student_id: '', title: '', objective: '', skill_domain: '', tech_text: '', resource_title: '', resource_url: '', target_completion_date: '', mentor_notes: '' });
  const [milestoneForms, setMilestoneForms] = useState({});
  const [sessionForm, setSessionForm] = useState({ student_id: '', title: '', session_date: '', start_time: '18:00', end_time: '19:00', session_mode: 'Online', meeting_location_or_link: '', discussion_topics: '' });
  const [fbForm, setFbForm] = useState({ assignment_id: '', ratings: { student_engagement: 5, task_completion: 5, learning_progress: 5, mentorship_participation: 5 }, suggestions: '' });

  async function load() {
    setLoading(true);
    try {
      const [me, a, s, p, h, rec, fb] = await Promise.all([
        api('/mentorship/mentor/me'),
        api('/mentorship/assignments'),
        api('/mentorship/sessions'),
        api('/mentorship/learning-plans'),
        api('/mentorship/help-requests'),
        api('/mentorship/recognitions'),
        api('/mentorship/feedback'),
      ]);
      setProfileState(me);
      if (me.registered && me.profile) {
        const pr = me.profile;
        setForm({
          professional_domain: pr.professional_domain || '',
          current_company: pr.current_company || '',
          current_designation: pr.current_designation || '',
          years_experience: pr.years_experience ?? '',
          technical_skills_text: (pr.technical_skills || []).join(', '),
          mentorship_expertise: pr.mentorship_expertise || [],
          preferred_student_domains_text: (pr.preferred_student_domains || []).join(', '),
          max_students: pr.max_students || 3,
          available_days: pr.available_days || [],
          available_time_slots_text: (pr.available_time_slots || []).join(', '),
          mentorship_mode: pr.mentorship_mode || 'Online',
          preferred_contact_method: pr.preferred_contact_method || 'In-app',
          location: pr.location || '',
          motivation: pr.motivation || '',
          mentor_status: pr.mentor_status || 'Available',
        });
      } else if (me.prefill) {
        setForm(f => ({
          ...f,
          professional_domain: f.professional_domain || me.prefill.professional_domain || '',
          current_company: f.current_company || me.prefill.current_company || '',
          current_designation: f.current_designation || me.prefill.current_designation || '',
          years_experience: f.years_experience || me.prefill.years_experience || '',
          technical_skills_text: f.technical_skills_text || (me.prefill.technical_skills || []).join(', '),
          location: f.location || me.prefill.location || '',
        }));
      }
      setAssignments(a);
      setSessions(s);
      setPlans(p);
      setHelpRequests(h);
      setBadges(rec.filter(r => r.mentor_user_id === user.id));
      setFeedbacks(fb);
    } catch (e) { setError(e.message); }
    finally { setLoading(false); }
  }

  useEffect(() => { load(); }, []);

  function toggleChip(key, value) {
    setForm(f => ({
      ...f,
      [key]: f[key].includes(value) ? f[key].filter(v => v !== value) : [...f[key], value],
    }));
  }

  async function saveProfile(e) {
    e.preventDefault();
    if (!form.mentorship_expertise.length) return setError('Select at least one mentorship expertise area.');
    try {
      await api('/mentorship/mentor/me', {
        method: 'PUT',
        body: JSON.stringify({
          professional_domain: form.professional_domain,
          current_company: form.current_company,
          current_designation: form.current_designation,
          years_experience: form.years_experience === '' ? null : Number(form.years_experience),
          technical_skills: csvToList(form.technical_skills_text),
          mentorship_expertise: form.mentorship_expertise,
          preferred_student_domains: csvToList(form.preferred_student_domains_text),
          max_students: Number(form.max_students),
          available_days: form.available_days,
          available_time_slots: csvToList(form.available_time_slots_text),
          mentorship_mode: form.mentorship_mode,
          preferred_contact_method: form.preferred_contact_method,
          location: form.location,
          motivation: form.motivation,
          mentor_status: form.mentor_status,
        }),
      });
      setMessage('Mentor profile saved successfully.');
      await load();
    } catch (err) { setError(err.message); }
  }

  async function respondAssignment(id, decision) {
    const note = window.prompt(`Optional note for '${decision}':`, '') || '';
    try {
      await api(`/mentorship/assignments/${id}/respond`, { method: 'POST', body: JSON.stringify({ decision, note }) });
      setMessage(`Assignment updated (${decision}).`);
      await load();
    } catch (err) { setError(err.message); }
  }

  async function createPlan(e) {
    e.preventDefault();
    const resources = planForm.resource_title && planForm.resource_url ? [{ title: planForm.resource_title, url: planForm.resource_url }] : [];
    try {
      await api('/mentorship/learning-plans', {
        method: 'POST',
        body: JSON.stringify({
          student_id: Number(planForm.student_id),
          title: planForm.title,
          objective: planForm.objective,
          skill_domain: planForm.skill_domain,
          recommended_technologies: csvToList(planForm.tech_text),
          learning_resources: resources,
          target_completion_date: planForm.target_completion_date || null,
          mentor_notes: planForm.mentor_notes,
        }),
      });
      setPlanForm({ student_id: '', title: '', objective: '', skill_domain: '', tech_text: '', resource_title: '', resource_url: '', target_completion_date: '', mentor_notes: '' });
      setMessage('Learning plan created for student.');
      await load();
    } catch (err) { setError(err.message); }
  }

  async function addMilestone(planId) {
    const draft = milestoneForms[planId] || {};
    if (!draft.title) return setError('Enter a milestone title.');
    try {
      await api(`/mentorship/learning-plans/${planId}/milestones`, {
        method: 'POST',
        body: JSON.stringify({ title: draft.title, task_type: draft.task_type || 'Milestone', due_date: draft.due_date || null, description: draft.description || '' }),
      });
      setMilestoneForms(prev => ({ ...prev, [planId]: { title: '', description: '', due_date: '', task_type: 'Milestone' } }));
      setMessage('Milestone added.');
      await load();
    } catch (err) { setError(err.message); }
  }

  async function createSession(e) {
    e.preventDefault();
    try {
      await api('/mentorship/sessions', { method: 'POST', body: JSON.stringify({ ...sessionForm, student_id: Number(sessionForm.student_id) }) });
      setSessionForm({ student_id: '', title: '', session_date: '', start_time: '18:00', end_time: '19:00', session_mode: 'Online', meeting_location_or_link: '', discussion_topics: '' });
      setMessage('Session scheduled.');
      await load();
    } catch (err) { setError(err.message); }
  }

  async function updateSession(id, status) {
    const payload = { status };
    if (status === 'Completed') {
      payload.session_notes = window.prompt('Session notes:', '') || '';
      payload.follow_up_actions = window.prompt('Follow-up actions:', '') || '';
    }
    if (status === 'Rescheduled') {
      payload.proposed_date = window.prompt('Proposed date (YYYY-MM-DD):', '') || undefined;
      payload.proposed_start_time = window.prompt('Proposed start time (HH:MM):', '18:00') || undefined;
      payload.proposed_end_time = window.prompt('Proposed end time (HH:MM):', '19:00') || undefined;
    }
    try {
      await api(`/mentorship/sessions/${id}`, { method: 'PATCH', body: JSON.stringify(payload) });
      setMessage(`Session marked ${status}.`);
      await load();
    } catch (err) { setError(err.message); }
  }

  async function respondHelp(id, status) {
    const resolution_note = window.prompt('Your private guidance / response:', '');
    if (!resolution_note) return;
    try {
      await api(`/mentorship/help-requests/${id}/respond`, { method: 'PATCH', body: JSON.stringify({ status, resolution_note }) });
      setMessage(`Support request updated (${status}).`);
      await load();
    } catch (err) { setError(err.message); }
  }

  async function submitFeedback(e) {
    e.preventDefault();
    if (!fbForm.assignment_id) return setError('Select a student assignment.');
    try {
      await api('/mentorship/feedback', { method: 'POST', body: JSON.stringify({ assignment_id: Number(fbForm.assignment_id), ratings: fbForm.ratings, suggestions: fbForm.suggestions }) });
      setFbForm(f => ({ ...f, suggestions: '' }));
      setMessage('Student mentorship feedback submitted.');
      await load();
    } catch (err) { setError(err.message); }
  }

  const activeStudents = assignments.filter(a => a.status === 'Active');
  const tabs = [
    ['Mentor Profile', Sparkles], ['Assigned Students', Users], ['Sessions', CalendarClock],
    ['Learning Plans', Target], ['Support Requests', LifeBuoy], ['Messages', MessageSquare],
    ['Feedback & Badges', Award],
  ];

  return (
    <MentorshipShell
      eyebrow="ALUMNI MENTORSHIP PROGRAM"
      title="Guide the Next Generation"
      description="Register as a Maatram mentor, accept student assignments, create milestone-driven learning plans, host sessions, and respond to private support requests."
      icon={HeartHandshake}
    >
      <div className="mentor-tabs" role="tablist">
        {tabs.map(([label, Icon]) => (
          <button key={label} type="button" role="tab" aria-selected={tab === label} className={`mentor-tab ${tab === label ? 'is-active' : ''}`} onClick={() => setTab(label)}>
            <Icon size={15}/> {label}
          </button>
        ))}
        <button type="button" className="mentor-tab" style={{ marginLeft: 'auto' }} onClick={load}><RefreshCw size={14}/> Refresh</button>
      </div>

      {loading && <div className="mentor-card"><div className="m-empty">Loading your mentor dashboard...</div></div>}

      {!loading && tab === 'Mentor Profile' && (
        <div className="mentor-card">
          <div className="mentor-card-head">
            <div><h3>{profileState.registered ? 'Update Your Mentor Profile' : 'Register as an Alumni Mentor'}</h3><p className="m-sub">Profiles are prefilled from your existing Alumni account — no duplicate accounts created.</p></div>
            {profileState.registered && (
              <div className="m-btn-row">
                <span className={`m-badge ${statusTone(profileState.profile.approval_status)}`}>Approval: {profileState.profile.approval_status}</span>
                <span className={`m-badge ${statusTone(profileState.profile.mentor_status)}`}>{profileState.profile.mentor_status} ({profileState.profile.current_students_count}/{profileState.profile.max_students})</span>
              </div>
            )}
          </div>
          <form className="m-form" onSubmit={saveProfile}>
            <label>Professional Domain<input required value={form.professional_domain} onChange={e => setForm({ ...form, professional_domain: e.target.value })} placeholder="e.g., Software Engineering"/></label>
            <label>Current Company<input value={form.current_company} onChange={e => setForm({ ...form, current_company: e.target.value })}/></label>
            <label>Current Designation<input value={form.current_designation} onChange={e => setForm({ ...form, current_designation: e.target.value })}/></label>
            <label>Years of Experience<input type="number" step="0.5" min="0" max="60" value={form.years_experience} onChange={e => setForm({ ...form, years_experience: e.target.value })}/></label>
            <label>Technical Skills (comma-separated)<input value={form.technical_skills_text} onChange={e => setForm({ ...form, technical_skills_text: e.target.value })} placeholder="Python, SQL, React"/></label>
            <label>Preferred Student Domains (comma-separated)<input value={form.preferred_student_domains_text} onChange={e => setForm({ ...form, preferred_student_domains_text: e.target.value })} placeholder="Engineering, Data Science"/></label>
            <label>Max Students<input type="number" min="1" max="20" required value={form.max_students} onChange={e => setForm({ ...form, max_students: e.target.value })}/></label>
            <label>Mentor Status<select value={form.mentor_status} onChange={e => setForm({ ...form, mentor_status: e.target.value })}>{['Available', 'Active', 'Temporarily Unavailable', 'Full Capacity', 'Inactive'].map(s => <option key={s}>{s}</option>)}</select></label>
            <label>Mentorship Mode<select value={form.mentorship_mode} onChange={e => setForm({ ...form, mentorship_mode: e.target.value })}>{['Online', 'Offline', 'Hybrid'].map(m => <option key={m}>{m}</option>)}</select></label>
            <label>Preferred Contact<select value={form.preferred_contact_method} onChange={e => setForm({ ...form, preferred_contact_method: e.target.value })}>{['In-app', 'Email', 'Phone', 'LinkedIn'].map(c => <option key={c}>{c}</option>)}</select></label>
            <label>Location / City<input value={form.location} onChange={e => setForm({ ...form, location: e.target.value })}/></label>
            <label>Available Time Slots (comma-separated)<input value={form.available_time_slots_text} onChange={e => setForm({ ...form, available_time_slots_text: e.target.value })} placeholder="18:00-19:00, 10:00-11:30"/></label>
            <div className="span-2">
              <div className="m-muted" style={{ marginBottom: 6, fontWeight: 700 }}>Mentorship Expertise (choose at least 1)</div>
              <div className="m-chips">
                {EXPERTISE_DEFAULTS.map(exp => (
                  <button key={exp} type="button" className={`m-chip-btn ${form.mentorship_expertise.includes(exp) ? 'is-selected' : ''}`} onClick={() => toggleChip('mentorship_expertise', exp)}>{exp}</button>
                ))}
              </div>
            </div>
            <div className="span-2">
              <div className="m-muted" style={{ marginBottom: 6, fontWeight: 700 }}>Available Days</div>
              <div className="m-chips">
                {WEEKDAYS.map(d => (
                  <button key={d} type="button" className={`m-chip-btn ${form.available_days.includes(d) ? 'is-selected' : ''}`} onClick={() => toggleChip('available_days', d)}>{d}</button>
                ))}
              </div>
            </div>
            <label className="span-2">Mentorship Motivation<textarea rows={3} value={form.motivation} onChange={e => setForm({ ...form, motivation: e.target.value })} placeholder="Why do you want to mentor Maatram scholars?"/></label>
            <div className="span-2"><button className="m-btn primary"><CheckCircle2 size={14}/> {profileState.registered ? 'Update Mentor Profile' : 'Submit Mentor Registration'}</button></div>
          </form>
        </div>
      )}

      {!loading && tab === 'Assigned Students' && (
        <div style={{ display: 'grid', gap: 14 }}>
          {assignments.map(a => (
            <div key={a.id} className="mentor-card">
              <div className="mentor-card-head">
                <div><h3>{a.student?.full_name}</h3><p className="m-sub">{a.student?.college} · {a.student?.department} · CGPA {a.student?.current_cgpa || '—'}</p></div>
                <span className={`m-badge ${statusTone(a.status)}`}>{a.status} · Match {a.match_score}%</span>
              </div>
              <ConnectionBridge studentName={a.student?.full_name} studentMeta={a.student?.applied_domain} mentorName={user.display_name} mentorMeta="Mentor" score={a.match_score} status={a.status}/>
              <div className="m-chips" style={{ marginTop: 12 }}>
                {(a.match_reasons || []).map(r => <span key={r} className="m-badge ok">{r}</span>)}
              </div>
              <div style={{ fontSize: 12, marginTop: 10 }}>
                <b>Skills:</b> {a.student?.skills || '—'} · <b>Projects:</b> {a.student?.project_details || '—'} · <b>Self-learning:</b> {a.student?.self_learning_details || '—'}
              </div>
              <div className="m-btn-row" style={{ marginTop: 12 }}>
                {a.status === 'Pending Confirmation' && <>
                  <button type="button" className="m-btn teal" onClick={() => respondAssignment(a.id, 'Accept')}>Accept Student</button>
                  <button type="button" className="m-btn danger" onClick={() => respondAssignment(a.id, 'Decline')}>Decline</button>
                </>}
                {a.status === 'Active' && <>
                  <button type="button" className="m-btn" onClick={() => respondAssignment(a.id, 'Pause')}>Pause</button>
                  <button type="button" className="m-btn primary" onClick={() => respondAssignment(a.id, 'Complete')}>Mark Completed</button>
                </>}
                {a.status === 'Paused' && <button type="button" className="m-btn teal" onClick={() => respondAssignment(a.id, 'Accept')}>Resume</button>}
              </div>
            </div>
          ))}
          {!assignments.length && <div className="mentor-card"><div className="m-empty">No students are assigned to you yet.</div></div>}
        </div>
      )}

      {!loading && tab === 'Sessions' && (
        <div className="mentor-two-col">
          <div className="mentor-card">
            <h3>Schedule Guidance Session</h3>
            <form className="m-form" onSubmit={createSession} style={{ marginTop: 12 }}>
              <label className="span-2">Assigned Student<select required value={sessionForm.student_id} onChange={e => setSessionForm({ ...sessionForm, student_id: e.target.value })}><option value="">Select student</option>{activeStudents.map(a => <option key={a.id} value={a.student_id}>{a.student?.full_name}</option>)}</select></label>
              <label className="span-2">Title<input required value={sessionForm.title} onChange={e => setSessionForm({ ...sessionForm, title: e.target.value })}/></label>
              <label>Date<input type="date" required value={sessionForm.session_date} onChange={e => setSessionForm({ ...sessionForm, session_date: e.target.value })}/></label>
              <label>Mode<select value={sessionForm.session_mode} onChange={e => setSessionForm({ ...sessionForm, session_mode: e.target.value })}><option>Online</option><option>Offline</option><option>Hybrid</option></select></label>
              <label>Start<input type="time" required value={sessionForm.start_time} onChange={e => setSessionForm({ ...sessionForm, start_time: e.target.value })}/></label>
              <label>End<input type="time" required value={sessionForm.end_time} onChange={e => setSessionForm({ ...sessionForm, end_time: e.target.value })}/></label>
              <label className="span-2">Meeting Location / HTTPS Link<input value={sessionForm.meeting_location_or_link} onChange={e => setSessionForm({ ...sessionForm, meeting_location_or_link: e.target.value })}/></label>
              <label className="span-2">Topics<textarea rows={2} value={sessionForm.discussion_topics} onChange={e => setSessionForm({ ...sessionForm, discussion_topics: e.target.value })}/></label>
              <div className="span-2"><button className="m-btn primary" disabled={!activeStudents.length}>Schedule session</button></div>
            </form>
          </div>
          <div className="mentor-card">
            <h3>Sessions Queue & History</h3>
            <div style={{ display: 'grid', gap: 10, marginTop: 12 }}>
              {sessions.map(s => (
                <div key={s.id} className="m-item">
                  <div className="m-item-head"><b>{s.title}</b><span className={`m-badge ${statusTone(s.status)}`}>{s.status}</span></div>
                  <small>{s.student_name} · {s.session_date} {s.start_time}–{s.end_time} ({s.session_mode})</small>
                  <div className="m-btn-row">
                    {s.status === 'Requested' && <button type="button" className="m-btn teal" onClick={() => updateSession(s.id, 'Confirmed')}>Confirm</button>}
                    {['Requested', 'Scheduled', 'Confirmed'].includes(s.status) && <>
                      <button type="button" className="m-btn" onClick={() => updateSession(s.id, 'Rescheduled')}>Propose new time</button>
                      <button type="button" className="m-btn primary" onClick={() => updateSession(s.id, 'Completed')}>Complete</button>
                      <button type="button" className="m-btn danger" onClick={() => updateSession(s.id, 'Cancelled')}>Cancel</button>
                    </>}
                  </div>
                </div>
              ))}
              {!sessions.length && <div className="m-empty">No sessions yet.</div>}
            </div>
          </div>
        </div>
      )}

      {!loading && tab === 'Learning Plans' && (
        <div style={{ display: 'grid', gap: 16 }}>
          <div className="mentor-card">
            <h3>Create Personalized Learning Plan</h3>
            <form className="m-form" onSubmit={createPlan} style={{ marginTop: 12 }}>
              <label>Assigned Student<select required value={planForm.student_id} onChange={e => setPlanForm({ ...planForm, student_id: e.target.value })}><option value="">Select student</option>{activeStudents.map(a => <option key={a.id} value={a.student_id}>{a.student?.full_name}</option>)}</select></label>
              <label>Plan Title<input required value={planForm.title} onChange={e => setPlanForm({ ...planForm, title: e.target.value })}/></label>
              <label>Skill Domain<input value={planForm.skill_domain} onChange={e => setPlanForm({ ...planForm, skill_domain: e.target.value })}/></label>
              <label>Target Completion Date<input type="date" value={planForm.target_completion_date} onChange={e => setPlanForm({ ...planForm, target_completion_date: e.target.value })}/></label>
              <label className="span-2">Learning Objective<textarea required rows={2} value={planForm.objective} onChange={e => setPlanForm({ ...planForm, objective: e.target.value })}/></label>
              <label>Recommended Technologies (comma-separated)<input value={planForm.tech_text} onChange={e => setPlanForm({ ...planForm, tech_text: e.target.value })}/></label>
              <label>Resource Title (optional)<input value={planForm.resource_title} onChange={e => setPlanForm({ ...planForm, resource_title: e.target.value })}/></label>
              <label>Resource HTTPS URL (optional)<input value={planForm.resource_url} onChange={e => setPlanForm({ ...planForm, resource_url: e.target.value })} placeholder="https://..."/></label>
              <label>Mentor Notes<input value={planForm.mentor_notes} onChange={e => setPlanForm({ ...planForm, mentor_notes: e.target.value })}/></label>
              <div className="span-2"><button className="m-btn primary" disabled={!activeStudents.length}><Plus size={14}/> Create Plan</button></div>
            </form>
          </div>
          {plans.map(p => (
            <div key={p.id} className="mentor-card">
              <div className="mentor-card-head">
                <div><h3>{p.title}</h3><p className="m-sub">Student: {p.student_name} · {p.skill_domain}</p></div>
                <span className={`m-badge ${statusTone(p.status)}`}>{p.status} · {p.progress_percent}%</span>
              </div>
              <div className="m-progress" style={{ marginBottom: 12 }}><i style={{ width: `${p.progress_percent}%` }}/></div>
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 12 }}>
                <input style={{ flex: 1, minWidth: 180, padding: '8px 11px', borderRadius: 10, border: '1px solid var(--m-border)', background: 'var(--m-surface)', color: 'var(--m-ink)' }} placeholder="New milestone or task title" value={(milestoneForms[p.id] || {}).title || ''} onChange={e => setMilestoneForms(prev => ({ ...prev, [p.id]: { ...(prev[p.id] || {}), title: e.target.value } }))}/>
                <select style={{ padding: '8px 10px', borderRadius: 10, border: '1px solid var(--m-border)', background: 'var(--m-surface)', color: 'var(--m-ink)' }} value={(milestoneForms[p.id] || {}).task_type || 'Milestone'} onChange={e => setMilestoneForms(prev => ({ ...prev, [p.id]: { ...(prev[p.id] || {}), task_type: e.target.value } }))}><option>Milestone</option><option>Task</option></select>
                <input type="date" style={{ padding: '8px 10px', borderRadius: 10, border: '1px solid var(--m-border)', background: 'var(--m-surface)', color: 'var(--m-ink)' }} value={(milestoneForms[p.id] || {}).due_date || ''} onChange={e => setMilestoneForms(prev => ({ ...prev, [p.id]: { ...(prev[p.id] || {}), due_date: e.target.value } }))}/>
                <button type="button" className="m-btn teal" onClick={() => addMilestone(p.id)}><Plus size={14}/> Add</button>
              </div>
              <div style={{ display: 'grid', gap: 8 }}>
                {(p.milestones || []).map(m => (
                  <div key={m.id} className="m-item">
                    <div className="m-item-head"><b>{m.title}</b><span className={`m-badge ${statusTone(m.status)}`}>{m.task_type} · {m.status}</span></div>
                    {m.student_submission && <small><b>Student submission:</b> {m.student_submission}</small>}
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}

      {!loading && tab === 'Support Requests' && (
        <div className="mentor-card">
          <h3>Assigned Private Support Requests</h3>
          <div style={{ display: 'grid', gap: 10, marginTop: 12 }}>
            {helpRequests.map(h => (
              <div key={h.id} className="m-item">
                <div className="m-item-head"><b>{h.title}</b><span className={`m-badge ${statusTone(h.status)}`}>{h.status} · {h.urgency_level}</span></div>
                <small>{h.student_name} · {h.category}</small>
                <div style={{ fontSize: 12 }}>{h.description}</div>
                <div className="m-btn-row">
                  <button type="button" className="m-btn" onClick={() => respondHelp(h.id, 'In Progress')}>In Progress</button>
                  <button type="button" className="m-btn" onClick={() => respondHelp(h.id, 'Waiting for Student')}>Ask Follow-up</button>
                  <button type="button" className="m-btn teal" onClick={() => respondHelp(h.id, 'Resolved')}>Mark Resolved</button>
                  {(h.attachments || []).map(a => (
                    <button key={a.id} type="button" className="m-btn" onClick={() => downloadAuthorizedFile(a.download_url, a.file_name).catch(err => setError(err.message))}>
                      <Download size={13}/> {a.file_name}
                    </button>
                  ))}
                </div>
              </div>
            ))}
            {!helpRequests.length && <div className="m-empty">No private support requests assigned to you.</div>}
          </div>
        </div>
      )}

      {!loading && tab === 'Messages' && (
        <ThreadPanel api={api} user={user} assignments={assignments} helpRequests={helpRequests} setMessage={setMessage} setError={setError}/>
      )}

      {!loading && tab === 'Feedback & Badges' && (
        <div className="mentor-two-col">
          <div className="mentor-card">
            <h3>Submit Student Progress Feedback</h3>
            <form className="m-form" onSubmit={submitFeedback} style={{ marginTop: 12 }}>
              <label className="span-2">Student Assignment<select required value={fbForm.assignment_id} onChange={e => setFbForm({ ...fbForm, assignment_id: e.target.value })}><option value="">Select assignment</option>{assignments.map(a => <option key={a.id} value={a.id}>{a.student?.full_name} ({a.status})</option>)}</select></label>
              <div className="span-2" style={{ display: 'grid', gap: 10 }}>
                <StarPicker label="Student Engagement" value={fbForm.ratings.student_engagement} onChange={v => setFbForm({ ...fbForm, ratings: { ...fbForm.ratings, student_engagement: v } })}/>
                <StarPicker label="Task Completion" value={fbForm.ratings.task_completion} onChange={v => setFbForm({ ...fbForm, ratings: { ...fbForm.ratings, task_completion: v } })}/>
                <StarPicker label="Learning Progress" value={fbForm.ratings.learning_progress} onChange={v => setFbForm({ ...fbForm, ratings: { ...fbForm.ratings, learning_progress: v } })}/>
                <StarPicker label="Mentorship Participation" value={fbForm.ratings.mentorship_participation} onChange={v => setFbForm({ ...fbForm, ratings: { ...fbForm.ratings, mentorship_participation: v } })}/>
              </div>
              <label className="span-2">Suggestions<textarea rows={3} value={fbForm.suggestions} onChange={e => setFbForm({ ...fbForm, suggestions: e.target.value })}/></label>
              <div className="span-2"><button className="m-btn primary">Submit Feedback</button></div>
            </form>
          </div>
          <div className="mentor-card">
            <h3>Verified Recognitions & Received Feedback</h3>
            <div className="m-chips" style={{ margin: '12px 0' }}>
              {badges.map(b => <span key={b.id} className={`m-badge ${statusTone(b.status)}`}><Award size={12}/> {b.badge_title} ({b.status})</span>)}
              {!badges.length && <span className="m-muted">No mentor recognitions approved yet.</span>}
            </div>
            <div style={{ display: 'grid', gap: 8 }}>
              {feedbacks.map(f => (
                <div key={f.id} className="m-item">
                  <div className="m-item-head"><b>{f.author_name} → {f.subject_name}</b><span className="m-badge ok">{f.average_rating} / 5</span></div>
                  {f.suggestions && <div style={{ fontSize: 12 }}>{f.suggestions}</div>}
                </div>
              ))}
              {!feedbacks.length && <div className="m-empty">No feedback history yet.</div>}
            </div>
          </div>
        </div>
      )}
    </MentorshipShell>
  );
}

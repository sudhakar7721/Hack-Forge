import React, { useEffect, useState } from 'react';
import {
  Award,
  BarChart3,
  CalendarClock,
  CheckCircle2,
  GitBranch,
  History,
  LifeBuoy,
  MessageSquare,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Star,
  UserCheck,
  Users,
} from 'lucide-react';
import {
  ConnectionBridge,
  MentorshipShell,
  ThreadPanel,
  downloadAuthorizedFile,
  statusTone,
} from './MentorshipShared';

const BADGE_OPTIONS = [
  'Active Mentor',
  'Student Guidance Contributor',
  'Career Support Mentor',
  'Technical Mentor',
  'Project Mentor',
  'Outstanding Community Mentor',
];

export function AdminMentorshipManagement({ api, user, students = [], setMessage, setError }) {
  const [tab, setTab] = useState('Analytics');
  const [loading, setLoading] = useState(true);
  const [analytics, setAnalytics] = useState(null);
  const [filters, setFilters] = useState({ academic_year: '', department: '', zone: '', mentor_domain: '', student_domain: '', assignment_status: '' });
  const [mentors, setMentors] = useState([]);
  const [mentorFilter, setMentorFilter] = useState({ search: '', domain: '', skill: '', expertise: '', location: '', available_day: '', only_with_capacity: false });
  const [selectedStudentId, setSelectedStudentId] = useState('');
  const [recommendations, setRecommendations] = useState(null);
  const [assignNote, setAssignNote] = useState('');
  const [autoActivate, setAutoActivate] = useState(false);
  const [assignments, setAssignments] = useState([]);
  const [history, setHistory] = useState([]);
  const [reassignments, setReassignments] = useState([]);
  const [helpRequests, setHelpRequests] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [feedbacks, setFeedbacks] = useState([]);
  const [recognitions, setRecognitions] = useState([]);
  const [nomForm, setNomForm] = useState({ mentor_profile_id: '', badge_title: 'Active Mentor', reason: '' });

  async function loadAnalytics(customFilters = filters) {
    const qs = new URLSearchParams(Object.entries(customFilters).filter(([, v]) => String(v).trim())).toString();
    const data = await api(`/admin/mentorship/analytics${qs ? `?${qs}` : ''}`);
    setAnalytics(data);
  }

  async function loadMentors(custom = mentorFilter) {
    const params = new URLSearchParams();
    Object.entries(custom).forEach(([k, v]) => {
      if (v === true) params.set(k, 'true');
      else if (v && String(v).trim()) params.set(k, String(v).trim());
    });
    const data = await api(`/mentorship/mentors${params.toString() ? `?${params.toString()}` : ''}`);
    setMentors(data);
  }

  async function loadAll() {
    setLoading(true);
    try {
      const [, , a, h, rr, hr, s, fb, rec] = await Promise.all([
        loadAnalytics(),
        loadMentors(),
        api('/mentorship/assignments'),
        api('/admin/mentorship/assignments/history'),
        api('/mentorship/reassignment-requests'),
        api('/mentorship/help-requests'),
        api('/mentorship/sessions'),
        api('/mentorship/feedback'),
        api('/mentorship/recognitions'),
      ]);
      setAssignments(a);
      setHistory(h);
      setReassignments(rr);
      setHelpRequests(hr);
      setSessions(s);
      setFeedbacks(fb);
      setRecognitions(rec);
    } catch (e) { setError(e.message); }
    finally { setLoading(false); }
  }

  useEffect(() => { loadAll(); }, []);

  async function loadRecommendations(studentId) {
    setSelectedStudentId(studentId);
    if (!studentId) { setRecommendations(null); return; }
    try {
      const data = await api(`/admin/mentorship/students/${studentId}/recommendations`);
      setRecommendations(data);
    } catch (err) { setError(err.message); }
  }

  async function approveMentor(id, approval_status) {
    const approval_note = window.prompt(`Optional note for '${approval_status}':`, '') || '';
    try {
      await api(`/admin/mentorship/mentors/${id}/approval`, { method: 'PATCH', body: JSON.stringify({ approval_status, approval_note }) });
      setMessage(`Mentor profile marked ${approval_status}.`);
      await loadAll();
    } catch (err) { setError(err.message); }
  }

  async function assignMentor(mentorProfileId) {
    if (!selectedStudentId) return setError('Select a student first.');
    try {
      await api('/admin/mentorship/assignments', {
        method: 'POST',
        body: JSON.stringify({
          student_id: Number(selectedStudentId),
          mentor_profile_id: mentorProfileId,
          assignment_note: assignNote,
          auto_activate: autoActivate,
        }),
      });
      setAssignNote('');
      setMessage('Student assigned successfully and notifications delivered.');
      await loadAll();
      await loadRecommendations(selectedStudentId);
    } catch (err) { setError(err.message); }
  }

  async function reassignStudent(assignmentId) {
    const newId = window.prompt('Enter new Mentor Profile ID (see Mentors tab):');
    if (!newId) return;
    const reason = window.prompt('Reason for reassignment:');
    if (!reason) return;
    try {
      await api(`/admin/mentorship/assignments/${assignmentId}/reassign`, {
        method: 'POST',
        body: JSON.stringify({ new_mentor_profile_id: Number(newId), reason, auto_activate: false }),
      });
      setMessage('Student reassigned and history recorded.');
      await loadAll();
    } catch (err) { setError(err.message); }
  }

  async function reviewReassignment(reqId, status) {
    const review_note = window.prompt(`Note for ${status}:`, '') || '';
    try {
      await api(`/admin/mentorship/reassignment-requests/${reqId}`, { method: 'PATCH', body: JSON.stringify({ status, review_note }) });
      setMessage(`Reassignment request ${status}.`);
      await loadAll();
    } catch (err) { setError(err.message); }
  }

  async function updateHelpRequest(reqId, payload) {
    try {
      await api(`/admin/mentorship/help-requests/${reqId}`, { method: 'PATCH', body: JSON.stringify(payload) });
      setMessage('Help request updated.');
      await loadAll();
    } catch (err) { setError(err.message); }
  }

  async function nominateRecognition(e) {
    e.preventDefault();
    try {
      await api('/admin/mentorship/recognitions', {
        method: 'POST',
        body: JSON.stringify({
          mentor_profile_id: Number(nomForm.mentor_profile_id),
          badge_title: nomForm.badge_title,
          reason: nomForm.reason,
        }),
      });
      setNomForm({ mentor_profile_id: '', badge_title: 'Active Mentor', reason: '' });
      setMessage('Recognition nominated based on verified contributions.');
      await loadAll();
    } catch (err) { setError(err.message); }
  }

  async function decideRecognition(id, status) {
    try {
      await api(`/admin/mentorship/recognitions/${id}`, { method: 'PATCH', body: JSON.stringify({ status }) });
      setMessage(`Recognition ${status}.`);
      await loadAll();
    } catch (err) { setError(err.message); }
  }

  const tabs = [
    ['Analytics', BarChart3], ['Mentors', UserCheck], ['Assign Students', GitBranch],
    ['Active Mentorships', Users], ['Help Requests', LifeBuoy], ['Sessions', CalendarClock],
    ['Messages', MessageSquare], ['Feedback', Star], ['Recognitions', Award],
  ];

  const approvedMentors = mentors.filter(m => m.approval_status === 'Approved');

  return (
    <MentorshipShell
      eyebrow={`${user.role.toUpperCase()} MENTORSHIP COMMAND`}
      title="Mentorship Management & Impact"
      description="Approve Alumni mentors, run transparent rule-based student matching, track capacity & outcomes from MySQL, route confidential support, and recognize verified contributions."
      icon={ShieldCheck}
    >
      <div className="mentor-tabs" role="tablist">
        {tabs.map(([label, Icon]) => (
          <button key={label} type="button" role="tab" aria-selected={tab === label} className={`mentor-tab ${tab === label ? 'is-active' : ''}`} onClick={() => setTab(label)}>
            <Icon size={15}/> {label}
          </button>
        ))}
        <button type="button" className="mentor-tab" style={{ marginLeft: 'auto' }} onClick={loadAll}><RefreshCw size={14}/> Refresh</button>
      </div>

      {loading && <div className="mentor-card"><div className="m-empty">Loading mentorship analytics and records...</div></div>}

      {!loading && tab === 'Analytics' && analytics && (
        <>
          <div className="mentor-card">
            <div className="mentor-card-head"><div><h3>Filter Live Impact Metrics</h3><p className="m-sub">Every number is queried directly from MySQL — no fabricated estimates.</p></div></div>
            <div className="m-filter-row">
              <input placeholder="Academic year" value={filters.academic_year} onChange={e => setFilters({ ...filters, academic_year: e.target.value })}/>
              <input placeholder="Department" value={filters.department} onChange={e => setFilters({ ...filters, department: e.target.value })}/>
              <input placeholder="Zone" value={filters.zone} onChange={e => setFilters({ ...filters, zone: e.target.value })}/>
              <input placeholder="Mentor domain" value={filters.mentor_domain} onChange={e => setFilters({ ...filters, mentor_domain: e.target.value })}/>
              <input placeholder="Student domain" value={filters.student_domain} onChange={e => setFilters({ ...filters, student_domain: e.target.value })}/>
              <select value={filters.assignment_status} onChange={e => setFilters({ ...filters, assignment_status: e.target.value })}>
                <option value="">All statuses</option>
                {['Pending Confirmation', 'Active', 'Paused', 'Completed', 'Reassigned', 'Declined'].map(s => <option key={s}>{s}</option>)}
              </select>
              <button type="button" className="m-btn primary" onClick={() => loadAnalytics().catch(err => setError(err.message))}>Apply Filters</button>
            </div>
          </div>

          <div className="mentor-kpi-grid">
            <div className="mentor-kpi"><div className="mentor-kpi-top">Active Mentors</div><strong>{analytics.active_mentors}</strong><small>{analytics.available_mentors} available · {analytics.pending_mentor_approvals} pending approval</small></div>
            <div className="mentor-kpi"><div className="mentor-kpi-top">Students Assigned</div><strong>{analytics.students_assigned}</strong><small>{analytics.student_participation_percent}% of {analytics.total_students} students</small></div>
            <div className="mentor-kpi"><div className="mentor-kpi-top">Active Relationships</div><strong>{analytics.active_relationships}</strong><small>{analytics.pending_assignments} pending · {analytics.completed_relationships} completed</small></div>
            <div className="mentor-kpi"><div className="mentor-kpi-top">Capacity Utilization</div><strong>{analytics.capacity_utilization_percent}%</strong><small>{analytics.used_capacity} / {analytics.total_capacity} slots filled</small></div>
            <div className="mentor-kpi"><div className="mentor-kpi-top">Unresolved Requests</div><strong>{analytics.unresolved_support_requests}</strong><small>Private support queue</small></div>
            <div className="mentor-kpi"><div className="mentor-kpi-top">Completed Sessions</div><strong>{analytics.completed_sessions}</strong><small>Verified session logs</small></div>
            <div className="mentor-kpi"><div className="mentor-kpi-top">Learning Plans</div><strong>{analytics.learning_plans_created}</strong><small>{analytics.verified_completed_learning_plans} verified completed</small></div>
            <div className="mentor-kpi"><div className="mentor-kpi-top">Satisfaction Score</div><strong>{analytics.average_satisfaction != null ? `${analytics.average_satisfaction}/5` : '—'}</strong><small>From {analytics.feedback_count} submitted review{analytics.feedback_count === 1 ? '' : 's'}</small></div>
          </div>

          <div className="mentor-card">
            <h3>Mentor Capacity Utilization</h3>
            <div className="m-progress" style={{ marginTop: 10 }}><i style={{ width: `${analytics.capacity_utilization_percent}%` }}/></div>
            <small className="m-muted" style={{ display: 'block', marginTop: 8 }}>Student Participation Rate: {analytics.student_participation_percent}%</small>
            <div className="m-progress" style={{ marginTop: 6 }}><i style={{ width: `${analytics.student_participation_percent}%` }}/></div>
          </div>
        </>
      )}

      {!loading && tab === 'Mentors' && (
        <div className="mentor-card">
          <div className="mentor-card-head"><div><h3>Alumni Mentor Directory & Approvals</h3><p className="m-sub">Search, filter availability, capacity, domain, location, and approve applications</p></div></div>
          <div className="m-filter-row">
            <input placeholder="Search name, skill, company" value={mentorFilter.search} onChange={e => setMentorFilter({ ...mentorFilter, search: e.target.value })}/>
            <input placeholder="Domain" value={mentorFilter.domain} onChange={e => setMentorFilter({ ...mentorFilter, domain: e.target.value })}/>
            <input placeholder="Skill" value={mentorFilter.skill} onChange={e => setMentorFilter({ ...mentorFilter, skill: e.target.value })}/>
            <input placeholder="Expertise" value={mentorFilter.expertise} onChange={e => setMentorFilter({ ...mentorFilter, expertise: e.target.value })}/>
            <input placeholder="Location" value={mentorFilter.location} onChange={e => setMentorFilter({ ...mentorFilter, location: e.target.value })}/>
            <select value={mentorFilter.available_day} onChange={e => setMentorFilter({ ...mentorFilter, available_day: e.target.value })}>
              <option value="">Any day</option>
              {['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'].map(d => <option key={d}>{d}</option>)}
            </select>
            <button type="button" className="m-btn primary" onClick={() => loadMentors().catch(err => setError(err.message))}>Filter</button>
          </div>
          <div className="m-table-wrap">
            <table>
              <thead><tr><th>ID / MENTOR</th><th>DOMAIN & ROLE</th><th>SKILLS / EXPERTISE</th><th>CAPACITY</th><th>STATUS</th><th>ACTIONS</th></tr></thead>
              <tbody>
                {mentors.map(m => (
                  <tr key={m.id}>
                    <td><b>#{m.id} {m.alumni_name}</b><small>{m.location || '—'} · {m.mentorship_mode}</small></td>
                    <td>{m.professional_domain}<small>{m.current_designation} {m.current_company ? `@ ${m.current_company}` : ''} · {m.years_experience ?? '—'} yrs</small></td>
                    <td>{(m.mentorship_expertise || []).slice(0, 3).join(', ')}<small>{(m.technical_skills || []).slice(0, 4).join(', ')}</small></td>
                    <td><b>{m.current_students_count}/{m.max_students}</b><small>{m.available_slots} open</small></td>
                    <td><span className={`m-badge ${statusTone(m.approval_status)}`}>{m.approval_status}</span> <span className={`m-badge ${statusTone(m.mentor_status)}`}>{m.mentor_status}</span></td>
                    <td>
                      <div className="m-btn-row">
                        {m.approval_status !== 'Approved' && <button type="button" className="m-btn teal" onClick={() => approveMentor(m.id, 'Approved')}>Approve</button>}
                        {m.approval_status === 'Pending' && <button type="button" className="m-btn danger" onClick={() => approveMentor(m.id, 'Rejected')}>Reject</button>}
                        {m.approval_status === 'Approved' && <button type="button" className="m-btn" onClick={() => approveMentor(m.id, 'Paused')}>Pause</button>}
                      </div>
                    </td>
                  </tr>
                ))}
                {!mentors.length && <tr><td colSpan={6} className="empty">No mentors registered yet.</td></tr>}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {!loading && tab === 'Assign Students' && (
        <div className="mentor-card">
          <div className="mentor-card-head">
            <div><h3><Sparkles size={15} style={{ verticalAlign: '-2px' }}/> Student-to-Mentor Assignment</h3><p className="m-sub">Transparent rule-based recommendations based on real student & mentor profiles (not AI).</p></div>
          </div>
          <div className="m-form" style={{ marginBottom: 16 }}>
            <label>
              1. Select Student
              <select value={selectedStudentId} onChange={e => loadRecommendations(e.target.value)}>
                <option value="">Choose a student...</option>
                {students.map(s => <option key={s.id} value={s.id}>#{s.id} {s.full_name} — {s.applied_domain || s.department || 'General'} ({s.zone_name || 'No zone'})</option>)}
              </select>
            </label>
            <label>
              Assignment Note (optional)
              <input value={assignNote} onChange={e => setAssignNote(e.target.value)} placeholder="Focus areas or guidance goals"/>
            </label>
            <label className="span-2" style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <input type="checkbox" style={{ width: 'auto' }} checked={autoActivate} onChange={e => setAutoActivate(e.target.checked)}/>
              Activate immediately (leave unchecked to require mentor confirmation first)
            </label>
          </div>
          {recommendations && (
            <div style={{ display: 'grid', gap: 12 }}>
              <div className="m-badge teal">{recommendations.disclaimer}</div>
              <div className="mentor-grid-auto">
                {recommendations.recommendations.map(r => (
                  <div key={r.id} className="m-item">
                    <div className="m-item-head">
                      <b>#{r.id} {r.alumni_name}</b>
                      <span className={`m-badge ${r.eligible ? 'ok' : 'danger'}`}>{r.match_score}% match</span>
                    </div>
                    <small>{r.professional_domain} · {r.years_experience ?? '—'} yrs · {r.mentorship_mode}</small>
                    <small>Load: {r.current_students_count}/{r.max_students} ({r.available_slots} open) · {r.mentor_status}</small>
                    <div className="m-progress"><i style={{ width: `${r.match_score}%` }}/></div>
                    <div className="m-chips">
                      {(r.match_reasons || []).map(reason => <span key={reason} className="m-badge">{reason}</span>)}
                    </div>
                    <button type="button" className="m-btn primary" disabled={!r.eligible} onClick={() => assignMentor(r.id)}>
                      <CheckCircle2 size={14}/> {r.eligible ? 'Assign Mentor' : 'Unavailable / Full'}
                    </button>
                  </div>
                ))}
                {!recommendations.recommendations.length && <div className="m-empty">No approved mentors available yet. Approve a mentor in the Mentors tab first.</div>}
              </div>
            </div>
          )}
        </div>
      )}

      {!loading && tab === 'Active Mentorships' && (
        <div style={{ display: 'grid', gap: 16 }}>
          <div className="mentor-card">
            <h3>Active & Historical Assignments</h3>
            <div style={{ display: 'grid', gap: 12, marginTop: 12 }}>
              {assignments.map(a => (
                <div key={a.id} className="m-item">
                  <ConnectionBridge
                    studentName={a.student?.full_name}
                    studentMeta={a.student?.department}
                    mentorName={a.mentor?.alumni_name}
                    mentorMeta={a.mentor?.professional_domain}
                    score={a.match_score}
                    status={a.status}
                  />
                  {['Pending Confirmation', 'Active', 'Paused'].includes(a.status) && (
                    <div className="m-btn-row">
                      <button type="button" className="m-btn" onClick={() => reassignStudent(a.id)}><History size={13}/> Reassign Student</button>
                    </div>
                  )}
                </div>
              ))}
              {!assignments.length && <div className="m-empty">No mentorship assignments recorded yet.</div>}
            </div>
          </div>

          <div className="mentor-two-col">
            <div className="mentor-card">
              <h3>Reassignment Requests</h3>
              <div style={{ display: 'grid', gap: 8, marginTop: 10 }}>
                {reassignments.map(r => (
                  <div key={r.id} className="m-item">
                    <div className="m-item-head"><b>Assignment #{r.assignment_id}</b><span className={`m-badge ${statusTone(r.status)}`}>{r.status}</span></div>
                    <small>{r.requested_by_name} ({r.requested_by_role})</small>
                    <div style={{ fontSize: 12 }}>{r.reason}</div>
                    {r.status === 'Pending' && (
                      <div className="m-btn-row">
                        <button type="button" className="m-btn teal" onClick={() => reviewReassignment(r.id, 'Approved')}>Approve</button>
                        <button type="button" className="m-btn danger" onClick={() => reviewReassignment(r.id, 'Rejected')}>Reject</button>
                      </div>
                    )}
                  </div>
                ))}
                {!reassignments.length && <div className="m-empty">No reassignment requests.</div>}
              </div>
            </div>
            <div className="mentor-card">
              <h3>Assignment Audit History</h3>
              <div className="m-timeline" style={{ marginTop: 10 }}>
                {history.slice(0, 12).map(h => (
                  <div key={h.id} className="m-timeline-item">
                    <div style={{ fontSize: 12, fontWeight: 700 }}>{h.student_name}: {h.action.replaceAll('_', ' ')}</div>
                    <small>{h.previous_mentor_name ? `${h.previous_mentor_name} → ` : ''}{h.new_mentor_name} · by {h.actor_name}</small>
                    {h.reason && <div style={{ fontSize: 11 }}>{h.reason}</div>}
                  </div>
                ))}
                {!history.length && <div className="m-empty">No assignment history yet.</div>}
              </div>
            </div>
          </div>
        </div>
      )}

      {!loading && tab === 'Help Requests' && (
        <div className="mentor-card">
          <h3>Private Support Requests Queue</h3>
          <div style={{ display: 'grid', gap: 10, marginTop: 12 }}>
            {helpRequests.map(h => (
              <div key={h.id} className="m-item">
                <div className="m-item-head">
                  <b>#{h.id} {h.title}</b>
                  <div className="m-btn-row">
                    <span className={`m-badge ${statusTone(h.urgency_level)}`}>{h.urgency_level}</span>
                    <span className={`m-badge ${statusTone(h.status)}`}>{h.status}</span>
                    {h.escalated && <span className="m-badge danger">Escalated</span>}
                  </div>
                </div>
                <small>{h.student_name} ({h.student_department || '—'}) · {h.category}{h.assigned_mentor_name ? ` · Assigned: ${h.assigned_mentor_name}` : ''}</small>
                <div style={{ fontSize: 12 }}>{h.description}</div>
                <div className="m-btn-row">
                  <select
                    style={{ padding: '7px 10px', borderRadius: 10, border: '1px solid var(--m-border)', background: 'var(--m-surface)', color: 'var(--m-ink)' }}
                    defaultValue=""
                    onChange={e => e.target.value && updateHelpRequest(h.id, { assigned_mentor_user_id: Number(e.target.value) })}
                  >
                    <option value="">Assign Alumni mentor...</option>
                    {approvedMentors.map(m => <option key={m.id} value={m.user_id}>{m.alumni_name} ({m.professional_domain})</option>)}
                  </select>
                  <button type="button" className="m-btn" onClick={() => updateHelpRequest(h.id, { status: 'Under Review' })}>Review</button>
                  <button type="button" className="m-btn danger" onClick={() => updateHelpRequest(h.id, { escalated: !h.escalated })}>{h.escalated ? 'Clear Escalation' : 'Escalate'}</button>
                  <button type="button" className="m-btn teal" onClick={() => updateHelpRequest(h.id, { status: 'Resolved', resolution_note: window.prompt('Resolution note:', h.resolution_note || '') || h.resolution_note })}>Resolve</button>
                  {(h.attachments || []).map(a => (
                    <button key={a.id} type="button" className="m-btn" onClick={() => downloadAuthorizedFile(a.download_url, a.file_name).catch(err => setError(err.message))}>{a.file_name}</button>
                  ))}
                </div>
              </div>
            ))}
            {!helpRequests.length && <div className="m-empty">No private support requests submitted yet.</div>}
          </div>
        </div>
      )}

      {!loading && tab === 'Sessions' && (
        <div className="mentor-card">
          <h3>Mentorship Sessions Monitor</h3>
          <div className="m-table-wrap" style={{ marginTop: 12 }}>
            <table>
              <thead><tr><th>SESSION</th><th>STUDENT ↔ MENTOR</th><th>DATE / TIME</th><th>MODE</th><th>STATUS</th></tr></thead>
              <tbody>
                {sessions.map(s => (
                  <tr key={s.id}>
                    <td><b>{s.title}</b><small>{s.discussion_topics || ''}</small></td>
                    <td>{s.student_name} ↔ {s.mentor_name}</td>
                    <td>{s.session_date}<small>{s.start_time}–{s.end_time}</small></td>
                    <td>{s.session_mode}</td>
                    <td><span className={`m-badge ${statusTone(s.status)}`}>{s.status}</span></td>
                  </tr>
                ))}
                {!sessions.length && <tr><td colSpan={5} className="empty">No mentorship sessions scheduled yet.</td></tr>}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {!loading && tab === 'Messages' && (
        <ThreadPanel api={api} user={user} helpRequests={helpRequests} setMessage={setMessage} setError={setError}/>
      )}

      {!loading && tab === 'Feedback' && (
        <div className="mentor-card">
          <h3>Mentorship Quality & Satisfaction Reviews</h3>
          <p className="m-sub">Anonymous feedback hides author identity automatically.</p>
          <div style={{ display: 'grid', gap: 10, marginTop: 12 }}>
            {feedbacks.map(f => (
              <div key={f.id} className="m-item">
                <div className="m-item-head"><b>{f.author_name} ({f.author_role}) → {f.subject_name}</b><span className="m-badge ok">{f.average_rating} / 5</span></div>
                <div className="m-chips">{Object.entries(f.ratings || {}).map(([k, v]) => <span key={k} className="m-badge">{k.replaceAll('_', ' ')}: {v}/5</span>)}</div>
                {f.suggestions && <div style={{ fontSize: 12 }}>{f.suggestions}</div>}
              </div>
            ))}
            {!feedbacks.length && <div className="m-empty">No feedback submitted yet.</div>}
          </div>
        </div>
      )}

      {!loading && tab === 'Recognitions' && (
        <div className="mentor-two-col">
          <div className="mentor-card">
            <h3>Nominate Verified Mentor Recognition</h3>
            <p className="m-sub">Requires at least one real verified mentorship contribution in MySQL.</p>
            <form className="m-form" onSubmit={nominateRecognition} style={{ marginTop: 12 }}>
              <label className="span-2">Mentor<select required value={nomForm.mentor_profile_id} onChange={e => setNomForm({ ...nomForm, mentor_profile_id: e.target.value })}><option value="">Select approved mentor</option>{approvedMentors.map(m => <option key={m.id} value={m.id}>{m.alumni_name} ({m.verified_stats?.verified_sessions_count || 0} sessions, {m.verified_stats?.verified_students_count || 0} students)</option>)}</select></label>
              <label className="span-2">Recognition Badge<select value={nomForm.badge_title} onChange={e => setNomForm({ ...nomForm, badge_title: e.target.value })}>{BADGE_OPTIONS.map(b => <option key={b}>{b}</option>)}</select></label>
              <label className="span-2">Verified Contribution Summary<textarea required minLength={5} rows={3} value={nomForm.reason} onChange={e => setNomForm({ ...nomForm, reason: e.target.value })}/></label>
              <div className="span-2"><button className="m-btn primary"><Award size={14}/> Submit Nomination</button></div>
            </form>
          </div>
          <div className="mentor-card">
            <h3>Recognition History & Approvals</h3>
            <div style={{ display: 'grid', gap: 10, marginTop: 12 }}>
              {recognitions.map(r => (
                <div key={r.id} className="m-item">
                  <div className="m-item-head"><b>{r.mentor_name} — {r.badge_title}</b><span className={`m-badge ${statusTone(r.status)}`}>{r.status}</span></div>
                  <small>Verified: {r.verified_students_count} students · {r.verified_sessions_count} sessions · {r.verified_plans_count} plans</small>
                  <div style={{ fontSize: 12 }}>{r.reason}</div>
                  {user.role === 'admin' && (
                    <div className="m-btn-row">
                      {r.status !== 'Approved' && <button type="button" className="m-btn teal" onClick={() => decideRecognition(r.id, 'Approved')}>Approve</button>}
                      {r.status === 'Approved' && <button type="button" className="m-btn danger" onClick={() => decideRecognition(r.id, 'Revoked')}>Revoke</button>}
                    </div>
                  )}
                </div>
              ))}
              {!recognitions.length && <div className="m-empty">No mentor recognitions recorded yet.</div>}
            </div>
          </div>
        </div>
      )}
    </MentorshipShell>
  );
}

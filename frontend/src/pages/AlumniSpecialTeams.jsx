import React, { useEffect, useState } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { Award, ArrowRight, CalendarDays, CheckCircle2, Leaf, MapPin, Plus, Search, Send, ShieldCheck, Sprout, UsersRound, Upload } from 'lucide-react';

const EMPTY_CONTRIBUTION = {
  contribution_type: 'Community Contribution',
  title: '', description: '', activity_date: '', team_id: null, event_id: null,
  location: '', gps_coordinates: '', organization: '', participants: [],
  tree_count: 0, students_reached: 0, volunteers_participated: 0,
  hours_contributed: null, supporting_links: [], details: {},
};

export default function AlumniSpecialTeams({ api, setMessage, setError }) {
  const [tab, setTab] = useState('Teams');
  const [teams, setTeams] = useState([]);
  const [contributions, setContributions] = useState([]);
  const [events, setEvents] = useState([]);
  const [dashboard, setDashboard] = useState(null);
  const [certificates, setCertificates] = useState([]);
  const [form, setForm] = useState(EMPTY_CONTRIBUTION);
  const [busy, setBusy] = useState(true);
  const reducedMotion = useReducedMotion();

  async function load() {
    try {
      const [teamData, contributionData, eventData, dashboardData, certificateData] = await Promise.all([
        api('/alumni/special-teams'),
        api('/alumni/contributions'),
        api('/alumni/events'),
        api('/alumni/contribution-dashboard'),
        api('/alumni/certificates'),
      ]);
      setTeams(teamData);
      setContributions(contributionData.items || []);
      setEvents(eventData);
      setDashboard(dashboardData);
      setCertificates(certificateData);
    } catch (error) {
      setError(error.message);
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => { load(); }, []);

  async function apply(teamId) {
    const preferred_role = window.prompt('Preferred role', 'Member');
    if (!preferred_role) return;
    const skills = window.prompt('Relevant skills');
    if (!skills) return;
    const motivation = window.prompt('Why do you want to join this team?');
    if (!motivation) return;
    try {
      await api(`/alumni/special-teams/${teamId}/applications`, {
        method: 'POST',
        body: JSON.stringify({ preferred_role, skills, motivation }),
      });
      setMessage('Your team application was submitted.');
      await load();
    } catch (error) {
      setError(error.message);
    }
  }

  async function submitContribution(event) {
    event.preventDefault();
    try {
      const created = await api('/alumni/contributions', {
        method: 'POST',
        body: JSON.stringify({
          ...form,
          team_id: form.team_id || null,
          event_id: form.event_id || null,
          hours_contributed: form.hours_contributed === '' ? null : form.hours_contributed,
        }),
      });
      await api(`/alumni/contributions/${created.id}/submit`, { method: 'POST' });
      setForm(EMPTY_CONTRIBUTION);
      setMessage('Contribution submitted for authorized verification.');
      await load();
    } catch (error) {
      setError(error.message);
    }
  }

  async function uploadEvidence(contributionId, file) {
    if (!file) return;
    if (file.size > 10 * 1024 * 1024) {
      setError('Evidence must be 10 MB or smaller.');
      return;
    }
    const body = new FormData();
    body.append('file', file);
    try {
      await api(`/alumni/contributions/${contributionId}/evidence`, { method: 'POST', body });
      setMessage('Supporting evidence uploaded.');
      await load();
    } catch (error) {
      setError(error.message);
    }
  }

  async function register(eventId) {
    try {
      await api(`/alumni/events/${eventId}/register`, { method: 'POST' });
      setMessage('Event registration confirmed.');
      await load();
    } catch (error) {
      setError(error.message);
    }
  }

  async function cancelEvent(eventId) {
    try {
      await api(`/alumni/events/${eventId}/registration`, { method: 'DELETE' });
      setMessage('Event registration cancelled.');
      await load();
    } catch (error) {
      setError(error.message);
    }
  }

  async function downloadCertificate(certificate) {
    try {
      const token = window.localStorage.getItem('maatram_access_token') || '';
      const response = await fetch(certificate.download_url, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!response.ok) throw new Error('Certificate could not be downloaded');
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `${certificate.certificate_number}.pdf`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (error) {
      setError(error.message);
    }
  }

  const tabs = ['Teams', 'Contributions', 'Events', 'Impact', 'Certificates'];
  if (busy) return <div className="special-loading"><span />Loading verified contribution activity…</div>;

  return (
    <section className="special-platform">
      <header className="special-heading">
        <div>
          <span className="special-kicker"><Sprout size={13} /> OFFICIAL IMPACT NETWORK</span>
          <h2>Turn service into measurable impact.</h2>
          <p>Join teams, submit evidence, and build a contribution history that can be reviewed and verified.</p>
        </div>
        <div className="special-heading-emblem"><Leaf size={28} /></div>
      </header>
      <nav className="special-tabs" aria-label="Special team sections">
        {tabs.map(item => <button type="button" key={item} className={tab === item ? 'active' : ''} onClick={() => setTab(item)}>{item}</button>)}
      </nav>
      <AnimatePresence mode="wait" initial={false}>
        <motion.div key={tab} initial={reducedMotion ? false : { opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={reducedMotion ? undefined : { opacity: 0, y: -5 }} transition={{ duration: reducedMotion ? 0 : 0.22 }}>
          {tab === 'Teams' && (
            <div className="special-team-grid">
              {teams.map(team => (
                <article className="special-team-card" key={team.id}>
                  <div className="special-team-icon"><UsersRound size={20} /></div>
                  <small>{team.status} · {team.member_count} members</small>
                  <h3>{team.name}</h3>
                  <p>{team.description}</p>
                  {team.objectives && <b>Objectives</b>}
                  {team.objectives && <p className="special-team-objectives">{team.objectives}</p>}
                  {!!team.required_skills?.length && <div className="special-tags">{team.required_skills.map(skill => <span key={skill}>{skill}</span>)}</div>}
                  {team.membership ? (
                    <button type="button" className="special-connected" disabled><CheckCircle2 size={13} /> {team.membership.role}</button>
                  ) : team.application ? (
                    <button type="button" className="special-secondary" disabled>{team.application.status}</button>
                  ) : (
                    <button type="button" className="special-primary" onClick={() => apply(team.id)}>Apply to join <ArrowRight size={14} /></button>
                  )}
                </article>
              ))}
              {!teams.length && <div className="special-empty"><UsersRound /><b>No official teams are available</b><span>Admin or Core Team members can create and publish teams.</span></div>}
            </div>
          )}

          {tab === 'Contributions' && (
            <div className="special-contribution-layout">
              <form className="special-panel special-contribution-form" onSubmit={submitContribution}>
                <span className="special-kicker"><Plus size={13} /> SUBMIT IMPACT</span>
                <h3>Record a real contribution.</h3>
                <p className="special-muted">Your record stays pending until an authorized verifier approves it. Unverified counts do not enter impact totals.</p>
                <label><span>Contribution type</span><select value={form.contribution_type} onChange={event => setForm({ ...form, contribution_type: event.target.value })}><option>Tree Plantation</option><option>School Visit</option><option>Koodukal / Sittu Kuruvi</option><option>Technical Contribution</option><option>Event Participation</option><option>Community Contribution</option></select></label>
                <label><span>Title</span><input value={form.title} onChange={event => setForm({ ...form, title: event.target.value })} required maxLength={180} /></label>
                <label><span>Description</span><textarea value={form.description} onChange={event => setForm({ ...form, description: event.target.value })} required maxLength={5000} /></label>
                <div className="special-field-grid">
                  <label><span>Activity date</span><input type="date" value={form.activity_date} onChange={event => setForm({ ...form, activity_date: event.target.value })} required /></label>
                  <label><span>Team</span><select value={form.team_id || ''} onChange={event => setForm({ ...form, team_id: event.target.value ? Number(event.target.value) : null })}><option value="">No team</option>{teams.map(team => <option key={team.id} value={team.id}>{team.name}</option>)}</select></label>
                  <label><span>Location</span><input value={form.location} onChange={event => setForm({ ...form, location: event.target.value })} maxLength={255} /></label>
                  <label><span>GPS coordinates</span><input value={form.gps_coordinates} onChange={event => setForm({ ...form, gps_coordinates: event.target.value })} placeholder="Latitude, Longitude" maxLength={100} /></label>
                  {form.contribution_type === 'Tree Plantation' && <label><span>Trees planted</span><input type="number" min="0" value={form.tree_count} onChange={event => setForm({ ...form, tree_count: Number(event.target.value) })} /></label>}
                  {form.contribution_type === 'School Visit' && <><label><span>Students reached</span><input type="number" min="0" value={form.students_reached} onChange={event => setForm({ ...form, students_reached: Number(event.target.value) })} /></label><label><span>Volunteers participated</span><input type="number" min="0" value={form.volunteers_participated} onChange={event => setForm({ ...form, volunteers_participated: Number(event.target.value) })} /></label></>}
                  {form.contribution_type === 'Technical Contribution' && <label><span>Approved hours (submitted)</span><input type="number" min="0" step="0.5" value={form.hours_contributed ?? ''} onChange={event => setForm({ ...form, hours_contributed: event.target.value })} /></label>}
                  <label><span>Organization</span><input value={form.organization} onChange={event => setForm({ ...form, organization: event.target.value })} maxLength={180} /></label>
                </div>
                <button type="submit" className="special-primary">Submit for verification <Send size={14} /></button>
              </form>
              <section className="special-panel"><span className="special-kicker"><ShieldCheck size={13} /> CONTRIBUTION HISTORY</span><h3>Your records.</h3><div className="special-history">{contributions.map(item => (
                <article key={item.id}>
                  <div><small>{item.reference_code} · {item.contribution_type}</small><b>{item.title}</b><p>{item.description}</p><span className={`special-status ${item.status.toLowerCase().replaceAll(' ', '-')}`}>{item.status}</span></div>
                  {item.status === 'Draft' || item.status === 'Needs Correction' ? <label className="special-evidence"><Upload size={13} /> Evidence<input type="file" accept="application/pdf,image/png,image/jpeg,image/webp" onChange={event => uploadEvidence(item.id, event.target.files?.[0])} /></label> : null}
                  {item.verification_note && <small className="special-review-note">Verification: {item.verification_note}</small>}
                </article>
              ))}{!contributions.length && <div className="special-empty"><Sprout /><b>No contribution records yet</b><span>Your submitted and verified service history will appear here.</span></div>}</div></section>
            </div>
          )}

          {tab === 'Events' && (
            <section className="special-events">
              {events.map(event => (
                <article key={event.id}>
                  <div className="special-event-date"><CalendarDays size={16} /><b>{new Date(event.event_date).toLocaleDateString()}</b></div>
                  <div className="special-event-main"><small>{event.event_type} · {event.participation_mode}</small><h3>{event.title}</h3><p>{event.description}</p><span><MapPin size={12} /> {event.venue || 'Venue to be announced'}</span></div>
                  {event.registration ? <div className="special-event-actions">{event.registration.status !== 'Cancelled' ? <button type="button" className="special-secondary" onClick={() => cancelEvent(event.id)}>Cancel registration</button> : <button type="button" className="special-primary" onClick={() => register(event.id)}>Register again</button>}<small>{event.registration.attendance_status}</small></div> : <button type="button" className="special-primary" onClick={() => register(event.id)}>Register <ArrowRight size={13} /></button>}
                </article>
              ))}
              {!events.length && <div className="special-empty"><CalendarDays /><b>No upcoming community events</b><span>Published events and registrations will appear here.</span></div>}
            </section>
          )}

          {tab === 'Impact' && dashboard && (
            <section className="special-impact">
              <div className="special-impact-grid">
                {[['Verified contributions', dashboard.total_verified_contributions], ['Verified trees', dashboard.verified_tree_count], ['School visits', dashboard.verified_school_visits], ['Students reached', dashboard.verified_students_reached], ['Verified volunteers', dashboard.verified_volunteers], ['Technical contributions', dashboard.technical_contributions], ['Event participation', dashboard.event_participation], ['Active teams', dashboard.active_special_teams]].map(([label, value]) =>
                  <div key={label}><small>{label}</small><b>{value}</b></div>)}
              </div>
              <div className="special-impact-layout">
                <article className="special-panel"><span className="special-kicker"><Sprout size={13} /> CONTRIBUTION TIMELINE</span><h3>Verified activity over time.</h3><div className="special-timeline">{dashboard.contribution_timeline.map(item => <div key={item.month}><small>{item.month}</small><span><i style={{ width: `${Math.min(100, item.count * 20)}%` }} /></span><b>{item.count}</b></div>)}</div></article>
                <article className="special-panel"><span className="special-kicker"><UsersRound size={13} /> TEAM COMPARISON</span><h3>Verified team impact.</h3><div className="special-team-comparison">{dashboard.team_comparison.map(item => <div key={item.team}><b>{item.team}</b><span>{item.verified_contributions} contributions · {item.verified_trees} trees · {item.verified_students} students</span></div>)}</div></article>
              </div>
              {dashboard.pending_contributions > 0 && <p className="special-pending">There are {dashboard.pending_contributions} pending or correction-needed records. They are excluded from every verified impact total.</p>}
            </section>
          )}

          {tab === 'Certificates' && (
            <section className="special-panel"><span className="special-kicker"><Award size={13} /> OFFICIAL RECOGNITION</span><h3>Contribution certificates.</h3><div className="special-certificate-list">{certificates.map(certificate => <article key={certificate.id}><div className="special-certificate-preview"><Award size={28} /><span>MAATRAM</span></div><div><b>{certificate.certificate_number}</b><small>{certificate.status} · Issued {new Date(certificate.issued_at).toLocaleDateString()}</small><button type="button" className="special-secondary" onClick={() => downloadCertificate(certificate)}>Download certificate <ArrowRight size={12} /></button></div></article>)}</div>{!certificates.length && <div className="special-empty"><Award /><b>No certificates issued yet</b><span>Certificates appear only after a verified contribution is approved and issued by authorized staff.</span></div>}</section>
          )}
        </motion.div>
      </AnimatePresence>
    </section>
  );
}

export function SpecialTeamsManagement({ api, setMessage, setError }) {
  const [teams, setTeams] = useState([]);
  const [applications, setApplications] = useState([]);
  const [contributions, setContributions] = useState([]);
  const [events, setEvents] = useState([]);
  const [teamForm, setTeamForm] = useState({
    name: '', description: '', objectives: '', coordinator_id: null,
    required_skills: [], eligibility: '', opportunities: '',
    participation_guidelines: '', status: 'Active',
  });
  const [eventForm, setEventForm] = useState({
    title: '', event_type: 'Community Event', description: '', event_date: '',
    start_time: '', end_time: '', venue: '', participation_mode: 'Offline',
    eligibility: '', max_participants: null, registration_deadline: '',
    organizer: 'Maatram Foundation', status: 'Published', supporting_material: '',
  });
  const [tab, setTab] = useState('Teams');

  async function load() {
    try {
      const [teamData, applicationData, contributionData, eventData] = await Promise.all([
        api('/alumni/special-teams?status='),
        api('/admin/special-teams/applications'),
        api('/admin/contributions'),
        api('/alumni/events?status='),
      ]);
      setTeams(teamData);
      setApplications(applicationData);
      setContributions(contributionData);
      setEvents(eventData);
    } catch (error) {
      setError(error.message);
    }
  }

  useEffect(() => { load(); }, []);

  async function createTeam(event) {
    event.preventDefault();
    try {
      await api('/admin/special-teams', { method: 'POST', body: JSON.stringify(teamForm) });
      setTeamForm({ name: '', description: '', objectives: '', coordinator_id: null, required_skills: [], eligibility: '', opportunities: '', participation_guidelines: '', status: 'Active' });
      setMessage('Special team created.');
      await load();
    } catch (error) {
      setError(error.message);
    }
  }

  async function decideApplication(application, status) {
    const note = window.prompt('Review note', '') || '';
    try {
      await api(`/admin/special-teams/applications/${application.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ status, role: application.preferred_role, review_note: note }),
      });
      setMessage(`Application ${status.toLowerCase()}.`);
      await load();
    } catch (error) {
      setError(error.message);
    }
  }

  async function verifyContribution(contribution, status) {
    const note = window.prompt(`Verification note for ${contribution.title}`, '');
    if (!note) return;
    try {
      await api(`/admin/contributions/${contribution.id}/verification`, {
        method: 'PATCH',
        body: JSON.stringify({ status, verification_note: note }),
      });
      setMessage(`Contribution marked ${status.toLowerCase()}.`);
      await load();
    } catch (error) {
      setError(error.message);
    }
  }

  async function issueCertificate(contribution) {
    try {
      await api(`/admin/contributions/${contribution.id}/certificate`, {
        method: 'POST',
        body: JSON.stringify({ template_name: 'Maatram Official' }),
      });
      setMessage('Official contribution certificate issued.');
      await load();
    } catch (error) {
      setError(error.message);
    }
  }

  async function createEvent(event) {
    event.preventDefault();
    try {
      await api('/admin/community-events', {
        method: 'POST',
        body: JSON.stringify({
          ...eventForm,
          max_participants: eventForm.max_participants || null,
          registration_deadline: eventForm.registration_deadline || null,
        }),
      });
      setEventForm({ title: '', event_type: 'Community Event', description: '', event_date: '', start_time: '', end_time: '', venue: '', participation_mode: 'Offline', eligibility: '', max_participants: null, registration_deadline: '', organizer: 'Maatram Foundation', status: 'Published', supporting_material: '' });
      setMessage('Community event published.');
      await load();
    } catch (error) {
      setError(error.message);
    }
  }

  return (
    <section className="special-platform special-management">
      <header className="special-heading"><div><span className="special-kicker"><ShieldCheck size={13} /> ADMIN & CORE MANAGEMENT</span><h2>Manage teams and verified impact.</h2><p>Review applications, evidence, events, certificates, and authorized community activity.</p></div></header>
      <nav className="special-tabs">{['Teams', 'Applications', 'Verifications', 'Events'].map(item => <button type="button" key={item} className={tab === item ? 'active' : ''} onClick={() => setTab(item)}>{item}</button>)}</nav>
      {tab === 'Teams' && <form className="special-panel special-contribution-form" onSubmit={createTeam}><span className="special-kicker"><Plus size={13} /> CREATE SPECIAL TEAM</span><label><span>Team name</span><input value={teamForm.name} onChange={event => setTeamForm({ ...teamForm, name: event.target.value })} required /></label><label><span>Description</span><textarea value={teamForm.description} onChange={event => setTeamForm({ ...teamForm, description: event.target.value })} required /></label><label><span>Objectives</span><textarea value={teamForm.objectives} onChange={event => setTeamForm({ ...teamForm, objectives: event.target.value })} /></label><div className="special-field-grid"><label><span>Required skills</span><input value={teamForm.required_skills.join(', ')} onChange={event => setTeamForm({ ...teamForm, required_skills: [...new Set(event.target.value.split(',').map(item => item.trim()).filter(Boolean))] })} /></label><label><span>Status</span><select value={teamForm.status} onChange={event => setTeamForm({ ...teamForm, status: event.target.value })}><option>Active</option><option>Inactive</option><option>Archived</option></select></label><label><span>Eligibility</span><input value={teamForm.eligibility} onChange={event => setTeamForm({ ...teamForm, eligibility: event.target.value })} /></label><label><span>Opportunities</span><input value={teamForm.opportunities} onChange={event => setTeamForm({ ...teamForm, opportunities: event.target.value })} /></label></div><button type="submit" className="special-primary">Create team <Plus size={13} /></button></form>}
      {tab === 'Applications' && <section className="special-panel"><h3>Team applications</h3><div className="special-history">{applications.map(application => <article key={application.id}><div><small>{application.team_name}</small><b>{application.applicant_name} · {application.preferred_role}</b><p>{application.motivation}</p><span className="special-status">{application.status}</span></div>{application.status !== 'Approved' && application.status !== 'Rejected' && <div className="special-verification-actions"><button type="button" onClick={() => decideApplication(application, 'Approved')}>Approve</button><button type="button" onClick={() => decideApplication(application, 'Rejected')}>Reject</button><button type="button" onClick={() => decideApplication(application, 'Waitlisted')}>Waitlist</button></div>}</article>)}</div></section>}
      {tab === 'Verifications' && <section className="special-panel"><h3>Contribution verification</h3><div className="special-history">{contributions.map(contribution => <article key={contribution.id}><div><small>{contribution.reference_code} · {contribution.owner_name}</small><b>{contribution.title}</b><p>{contribution.description}</p><span className={`special-status ${contribution.status.toLowerCase().replaceAll(' ', '-')}`}>{contribution.status}</span></div><div className="special-verification-actions"><button type="button" onClick={() => verifyContribution(contribution, 'Under Review')}>Review</button><button type="button" onClick={() => verifyContribution(contribution, 'Verified')}>Verify</button><button type="button" onClick={() => verifyContribution(contribution, 'Rejected')}>Reject</button><button type="button" onClick={() => verifyContribution(contribution, 'Needs Correction')}>Correction</button>{contribution.status === 'Verified' && <button type="button" onClick={() => issueCertificate(contribution)}>Issue certificate</button>}</div></article>)}</div></section>}
      {tab === 'Events' && <form className="special-panel special-contribution-form" onSubmit={createEvent}><span className="special-kicker"><CalendarDays size={13} /> CREATE COMMUNITY EVENT</span><div className="special-field-grid"><label><span>Title</span><input value={eventForm.title} onChange={event => setEventForm({ ...eventForm, title: event.target.value })} required /></label><label><span>Event type</span><input value={eventForm.event_type} onChange={event => setEventForm({ ...eventForm, event_type: event.target.value })} required /></label><label><span>Event date</span><input type="date" value={eventForm.event_date} onChange={event => setEventForm({ ...eventForm, event_date: event.target.value })} required /></label><label><span>Registration deadline</span><input type="date" value={eventForm.registration_deadline} onChange={event => setEventForm({ ...eventForm, registration_deadline: event.target.value })} /></label><label><span>Venue</span><input value={eventForm.venue} onChange={event => setEventForm({ ...eventForm, venue: event.target.value })} /></label><label><span>Organizer</span><input value={eventForm.organizer} onChange={event => setEventForm({ ...eventForm, organizer: event.target.value })} required /></label><label><span>Mode</span><select value={eventForm.participation_mode} onChange={event => setEventForm({ ...eventForm, participation_mode: event.target.value })}><option>Offline</option><option>Online</option><option>Hybrid</option></select></label><label><span>Maximum participants</span><input type="number" min="1" value={eventForm.max_participants ?? ''} onChange={event => setEventForm({ ...eventForm, max_participants: event.target.value ? Number(event.target.value) : null })} /></label></div><label><span>Description</span><textarea value={eventForm.description} onChange={event => setEventForm({ ...eventForm, description: event.target.value })} required /></label><button type="submit" className="special-primary">Publish event <Send size={13} /></button></form>}
    </section>
  );
}

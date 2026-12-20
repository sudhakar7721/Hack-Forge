import React, { useEffect, useMemo, useState } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import {
  ArrowRight,
  Award,
  BadgeCheck,
  CalendarDays,
  Check,
  CheckCircle2,
  Clock3,
  HeartHandshake,
  MapPin,
  Plus,
  Search,
  Send,
  ShieldCheck,
  Sparkles,
  UsersRound,
} from 'lucide-react';

const interestOptions = [
  'Mentoring Juniors',
  'Mock Interviews',
  'Resume Review',
  'Guest Lecture',
  'Technical Workshop',
  'Event Organizing',
  'Placement Support',
  'Job Referrals',
  'Fundraising',
  'Sponsorship',
  'Student Career Guidance',
  'Project Management',
  'Community Development',
  'School Visit Programs',
  'Special Maatram Projects',
  'Other Volunteering Activities',
];

const badgeOptions = [
  { title: 'Registered Volunteer', icon: HeartHandshake, detail: 'Joined the Maatram volunteer community' },
  { title: 'Active Volunteer', icon: Sparkles, detail: 'Contribution verified by the Maatram team' },
  { title: 'Mentor', icon: UsersRound, detail: 'Verified mentoring contribution' },
  { title: 'Placement Supporter', icon: CheckCircle2, detail: 'Verified placement contribution' },
  { title: 'Guest Speaker', icon: Award, detail: 'Verified speaker contribution' },
  { title: 'Event Contributor', icon: CalendarDays, detail: 'Verified event contribution' },
  { title: 'Special Project Contributor', icon: BadgeCheck, detail: 'Verified special project contribution' },
  { title: 'Community Champion', icon: ShieldCheck, detail: 'Verified community contribution' },
];

const days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
const extraBadgeOptions = badgeOptions.slice(2);
const emptyProfile = {
  interests: [],
  other_interest: '',
  availability: 'When Needed',
  preferred_days: [],
  preferred_time: '',
  available_hours: '',
  preferred_location: '',
  participation_mode: 'Both',
  contribution_description: '',
};
const emptyOpportunity = {
  title: '',
  description: '',
  project_name: '',
  category: 'Mentoring Juniors',
  required_skills: [],
  location: '',
  participation_mode: 'Online',
  required_volunteers: 1,
  start_date: '',
  end_date: '',
  registration_deadline: '',
  contact_person: '',
  status: 'Open',
};
const emptyContribution = {
  opportunity_id: '',
  title: '',
  category: 'Mentoring Juniors',
  description: '',
  contribution_date: new Date().toISOString().slice(0, 10),
};

function BadgeWall({ badges = [] }) {
  const earned = new Set(badges.map(badge => badge.badge_type));
  return (
    <div className="volunteer-badge-wall">
      {badgeOptions.map(({ title, icon: Icon, detail }, index) => {
        const isEarned = earned.has(title);
        return (
          <motion.div
            className={`volunteer-badge ${isEarned ? 'earned' : 'locked'}`}
            key={title}
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: index * 0.045 }}
            title={isEarned ? `${title} — ${detail}` : `${title} — earned through verified participation`}
          >
            <span className="volunteer-badge-orbit"><Icon size={20} /></span>
            <b>{title}</b>
            <small>{isEarned ? 'Verified' : 'Not yet earned'}</small>
          </motion.div>
        );
      })}
    </div>
  );
}

function InterestForm({ value, onChange, onSubmit, saving }) {
  const toggle = (field, item) => {
    const current = value[field] || [];
    onChange({
      ...value,
      [field]: current.includes(item) ? current.filter(entry => entry !== item) : [...current, item],
    });
  };
  return (
    <form className="volunteer-editor" onSubmit={onSubmit}>
      <div className="volunteer-section-heading">
        <span className="volunteer-icon"><HeartHandshake size={18} /></span>
        <div><h3>Choose how you would like to contribute</h3><p>Your interests and availability can be updated at any time.</p></div>
      </div>
      <div className="volunteer-interest-list">
        {interestOptions.map((item, index) => (
          <motion.label
            className={`volunteer-interest ${value.interests.includes(item) ? 'selected' : ''}`}
            key={item}
            whileHover={{ y: -2 }}
            transition={{ duration: 0.15 }}
          >
            <input type="checkbox" checked={value.interests.includes(item)} onChange={() => toggle('interests', item)} />
            <span className="interest-check">{value.interests.includes(item) ? <Check size={14} /> : <Plus size={14} />}</span>
            <span>{item}</span>
            <small>0{index + 1}</small>
          </motion.label>
        ))}
      </div>
      {value.interests.includes('Other Volunteering Activities') && (
        <label className="volunteer-field wide"><span>Describe your other interest</span>
          <input required maxLength={500} value={value.other_interest} onChange={event => onChange({ ...value, other_interest: event.target.value })} placeholder="Tell us what you would like to help with" />
        </label>
      )}
      <div className="volunteer-section-heading availability-heading">
        <span className="volunteer-icon"><Clock3 size={18} /></span>
        <div><h3>Your availability</h3><p>Share a few preferences so the team can find a good fit.</p></div>
      </div>
      <div className="volunteer-form-grid">
        <label className="volunteer-field"><span>Availability</span>
          <select value={value.availability} onChange={event => onChange({ ...value, availability: event.target.value })}>
            {['Weekly', 'Monthly', 'Quarterly', 'Yearly', 'When Needed'].map(option => <option key={option}>{option}</option>)}
          </select>
        </label>
        <label className="volunteer-field"><span>Preferred time</span><input maxLength={120} value={value.preferred_time} onChange={event => onChange({ ...value, preferred_time: event.target.value })} placeholder="Weekday evenings, flexible…" /></label>
        <label className="volunteer-field"><span>Available hours</span><input type="number" min="0" max="168" step="0.5" value={value.available_hours} onChange={event => onChange({ ...value, available_hours: event.target.value })} placeholder="Hours per week / month" /></label>
        <label className="volunteer-field"><span>Preferred location</span><input maxLength={160} value={value.preferred_location} onChange={event => onChange({ ...value, preferred_location: event.target.value })} placeholder="City or area" /></label>
        <label className="volunteer-field"><span>Participation mode</span>
          <select value={value.participation_mode} onChange={event => onChange({ ...value, participation_mode: event.target.value })}>
            {['Online', 'Offline', 'Both'].map(option => <option key={option}>{option}</option>)}
          </select>
        </label>
      </div>
      <fieldset className="volunteer-days"><legend>Preferred days</legend>
        {days.map(day => <label key={day} className={value.preferred_days.includes(day) ? 'checked' : ''}><input type="checkbox" checked={value.preferred_days.includes(day)} onChange={() => toggle('preferred_days', day)} />{day.slice(0, 3)}</label>)}
      </fieldset>
      <label className="volunteer-field wide"><span>Short description of your contribution</span>
        <textarea maxLength={2000} rows="3" value={value.contribution_description} onChange={event => onChange({ ...value, contribution_description: event.target.value })} placeholder="Experience, topics you enjoy, or any preferences…" />
      </label>
      <button className="volunteer-primary" disabled={saving}>{saving ? 'Saving…' : 'Save my interests & availability'} <ArrowRight size={16} /></button>
    </form>
  );
}

function OpportunityCard({ opportunity, registration, onRegister, onCancel, busy, manager = false, onEdit, onStatus }) {
  const canCancel = registration && ['Pending', 'Approved'].includes(registration.status)
    && opportunity.start_date > new Date().toISOString().slice(0, 10);
  return (
    <article className="volunteer-opportunity">
      <div className="opportunity-topline"><span className="opportunity-category">{opportunity.category}</span><span className={`opportunity-status ${(opportunity.status || '').toLowerCase()}`}>{opportunity.status}</span></div>
      <h3>{opportunity.title}</h3>
      <p className="opportunity-project">{opportunity.project_name}</p>
      <p className="opportunity-description">{opportunity.description}</p>
      <div className="opportunity-meta">
        <span><MapPin size={14} />{opportunity.location}</span>
        <span><CalendarDays size={14} />{opportunity.start_date} – {opportunity.end_date}</span>
        <span><UsersRound size={14} />{opportunity.registration_count || 0}/{opportunity.required_volunteers} registered</span>
      </div>
      <div className="opportunity-tags">{(opportunity.required_skills || []).map(skill => <span key={skill}>{skill}</span>)}<span>{opportunity.participation_mode}</span></div>
      {manager ? (
        <div className="opportunity-actions">
          <button type="button" className="volunteer-quiet" onClick={() => onEdit(opportunity)}>Edit opportunity</button>
          <select aria-label="Opportunity status" value={opportunity.status} onChange={event => onStatus(opportunity, event.target.value)}>
            {['Open', 'Closed', 'Cancelled', 'Completed'].map(status => <option key={status}>{status}</option>)}
          </select>
        </div>
      ) : registration && !['Rejected', 'Cancelled'].includes(registration.status) ? (
        <div className="opportunity-actions"><span className={`registration-status ${(registration.status || '').toLowerCase()}`}>{registration.status}</span>
          {canCancel && <button type="button" className="volunteer-quiet" disabled={busy} onClick={() => onCancel(registration.id)}>Cancel registration</button>}
        </div>
      ) : (
        <button type="button" className="volunteer-join" disabled={busy || opportunity.status !== 'Open' || opportunity.remaining_slots < 1} onClick={() => onRegister(opportunity.id)}>
          {opportunity.remaining_slots < 1 ? 'Volunteer limit reached' : registration ? 'Register again' : 'Register for this opportunity'} <ArrowRight size={15} />
        </button>
      )}
      <small className="opportunity-deadline">Register by {opportunity.registration_deadline} · Contact: {opportunity.contact_person}</small>
    </article>
  );
}

function ContributionForm({ opportunities, value, setValue, onSubmit, saving }) {
  return (
    <form className="volunteer-editor contribution-editor" onSubmit={onSubmit}>
      <div className="volunteer-section-heading"><span className="volunteer-icon"><Award size={18} /></span><div><h3>Record a contribution</h3><p>Submitted contributions remain pending until verified by the Maatram team.</p></div></div>
      <div className="volunteer-form-grid">
        <label className="volunteer-field"><span>Contribution title</span><input required maxLength={180} value={value.title} onChange={event => setValue({ ...value, title: event.target.value })} /></label>
        <label className="volunteer-field"><span>Contribution area</span><select value={value.category} onChange={event => setValue({ ...value, category: event.target.value })}>{interestOptions.map(option => <option key={option}>{option}</option>)}</select></label>
        <label className="volunteer-field"><span>Contribution date</span><input type="date" max={new Date().toISOString().slice(0, 10)} required value={value.contribution_date} onChange={event => setValue({ ...value, contribution_date: event.target.value })} /></label>
        <label className="volunteer-field"><span>Related opportunity (optional)</span><select value={value.opportunity_id} onChange={event => setValue({ ...value, opportunity_id: event.target.value })}><option value="">Independent contribution</option>{opportunities.map(opportunity => <option value={opportunity.id} key={opportunity.id}>{opportunity.title}</option>)}</select></label>
        <label className="volunteer-field wide"><span>What did you contribute?</span><textarea required maxLength={3000} rows="3" value={value.description} onChange={event => setValue({ ...value, description: event.target.value })} /></label>
      </div>
      <button className="volunteer-primary" disabled={saving}>{saving ? 'Submitting…' : 'Submit contribution for review'} <Send size={15} /></button>
    </form>
  );
}

function AlumniDashboard({ api, setMessage, setError }) {
  const reducedMotion = useReducedMotion();
  const [dashboard, setDashboard] = useState({ profile: null, badges: [], registrations: [], contributions: [] });
  const [opportunities, setOpportunities] = useState([]);
  const [form, setForm] = useState(emptyProfile);
  const [contribution, setContribution] = useState(emptyContribution);
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('');
  const [mode, setMode] = useState('');
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [busyId, setBusyId] = useState(null);

  async function load() {
    try {
      const [current, listed] = await Promise.all([
        api('/alumni/volunteering/me'),
        api('/volunteering/opportunities'),
      ]);
      setDashboard(current);
      setOpportunities(listed);
      setForm({
        ...emptyProfile,
        ...(current.profile || {}),
        available_hours: current.profile?.available_hours ?? '',
      });
      setEditing(!current.profile);
    } catch (error) {
      setError(error.message);
    }
  }
  useEffect(() => { load(); }, []);

  const filteredOpportunities = useMemo(() => opportunities.filter(opportunity => (
    (!category || opportunity.category === category)
    && (!mode || opportunity.participation_mode === mode)
    && `${opportunity.title} ${opportunity.project_name} ${opportunity.description} ${opportunity.location}`.toLowerCase().includes(search.toLowerCase())
  )), [opportunities, category, mode, search]);
  const registrationsByOpportunity = new Map(dashboard.registrations.map(item => [item.opportunity_id, item]));
  const pendingCount = dashboard.registrations.filter(item => item.status === 'Pending').length;
  const completedCount = dashboard.contributions.filter(item => item.status === 'Verified').length;
  const upcomingEvents = opportunities
    .filter(opportunity => opportunity.start_date >= new Date().toISOString().slice(0, 10))
    .slice(0, 3);

  async function saveProfile(event) {
    event.preventDefault();
    setSaving(true);
    try {
      await api('/alumni/volunteering/profile', {
        method: 'PUT',
        body: JSON.stringify({
          ...form,
          available_hours: form.available_hours === '' ? null : Number(form.available_hours),
        }),
      });
      setMessage('Your volunteering interests and availability are saved.');
      setEditing(false);
      await load();
    } catch (error) {
      setError(error.message);
    } finally {
      setSaving(false);
    }
  }
  async function register(opportunityId) {
    setBusyId(opportunityId);
    try {
      await api(`/volunteering/opportunities/${opportunityId}/register`, { method: 'POST' });
      setMessage('Your volunteer registration has been sent for review.');
      await load();
    } catch (error) {
      setError(error.message);
    } finally {
      setBusyId(null);
    }
  }
  async function cancelRegistration(registrationId) {
    setBusyId(registrationId);
    try {
      await api(`/volunteering/registrations/${registrationId}`, { method: 'DELETE' });
      setMessage('Your registration has been cancelled.');
      await load();
    } catch (error) {
      setError(error.message);
    } finally {
      setBusyId(null);
    }
  }
  async function submitContribution(event) {
    event.preventDefault();
    setSaving(true);
    try {
      await api('/alumni/volunteering/contributions', {
        method: 'POST',
        body: JSON.stringify({ ...contribution, opportunity_id: contribution.opportunity_id ? Number(contribution.opportunity_id) : null }),
      });
      setContribution(emptyContribution);
      setMessage('Contribution submitted. Badges are awarded only after verification.');
      await load();
    } catch (error) {
      setError(error.message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="volunteer-page">
      <motion.section className="volunteer-hero" initial={reducedMotion ? false : { opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
        <div className="volunteer-hero-orbit orbit-a" /><div className="volunteer-hero-orbit orbit-b" />
        <div className="volunteer-hero-copy">
          <span className="volunteer-kicker"><Sparkles size={14} /> MAATRAM VOLUNTEER NETWORK</span>
          <h2>Make your experience<br /><em>matter for someone.</em></h2>
          <p>Share your time, skills and ideas. Every verified contribution helps students move forward.</p>
          <div className="volunteer-hero-actions"><a href="#volunteer-opportunities">Explore opportunities <ArrowRight size={15} /></a><a href="#my-volunteer-interests">{dashboard.profile ? 'Update interests & availability' : 'Register for volunteering'}</a><a href="#my-contributions">View my contributions</a><span><ShieldCheck size={15} /> Recognition is verified</span></div>
        </div>
        <div className="volunteer-hero-emblem"><div className="emblem-ring ring-one" /><div className="emblem-ring ring-two" /><span><HeartHandshake size={36} /></span><small>GIVE BACK</small></div>
      </motion.section>

      <section className="volunteer-summary">
        <div><span className="volunteer-summary-icon"><HeartHandshake /></span><b>{dashboard.profile?.interests?.length || 0}</b><small>Volunteering interests</small></div>
        <div><span className="volunteer-summary-icon"><Clock3 /></span><b>{dashboard.profile?.availability || 'Not set'}</b><small>Availability</small></div>
        <div><span className="volunteer-summary-icon"><CalendarDays /></span><b>{pendingCount}</b><small>Pending requests</small></div>
        <div><span className="volunteer-summary-icon"><Award /></span><b>{dashboard.badges.length}</b><small>Verified badges</small></div>
      </section>

      <section className="volunteer-block" id="my-volunteer-interests">
        <div className="volunteer-block-heading"><div><span className="volunteer-kicker">YOUR CONTRIBUTION PROFILE</span><h2>Interests & availability</h2></div>
          {!editing && <button className="volunteer-quiet" onClick={() => setEditing(true)}>Update my interests <ArrowRight size={15} /></button>}
        </div>
        {editing ? <InterestForm value={form} onChange={setForm} onSubmit={saveProfile} saving={saving} /> : (
          <motion.div className="volunteer-profile-summary" initial={reducedMotion ? false : { opacity: 0 }} animate={{ opacity: 1 }}>
            <div className="volunteer-summary-interests"><h3>My volunteering interests</h3><div className="opportunity-tags">{(dashboard.profile?.interests || []).map(item => <span key={item}>{item}</span>)}{dashboard.profile?.other_interest && <span>{dashboard.profile.other_interest}</span>}{!dashboard.profile?.interests?.length && <small>No interests added yet.</small>}</div>
              <p>{dashboard.profile?.contribution_description || 'Add a short introduction to help us match you with the right opportunity.'}</p>
            </div>
            <div className="volunteer-availability"><span className="availability-orb"><Clock3 size={19} /></span><div><b>{dashboard.profile?.availability}</b><small>{(dashboard.profile?.preferred_days || []).join(', ') || 'Flexible days'} · {dashboard.profile?.preferred_time || 'Flexible time'}</small><small>{dashboard.profile?.available_hours ?? 'Hours flexible'} hours · {dashboard.profile?.participation_mode} · {dashboard.profile?.preferred_location || 'Location flexible'}</small></div></div>
          </motion.div>
        )}
      </section>

      <section className="volunteer-block" id="volunteer-badges">
        <div className="volunteer-block-heading"><div><span className="volunteer-kicker">EARNED THROUGH IMPACT</span><h2>My volunteer badges</h2></div><p>Participation badges appear after the Maatram team verifies a contribution.</p></div>
        <BadgeWall badges={dashboard.badges} />
      </section>

      <section className="volunteer-block">
        <div className="volunteer-block-heading"><div><span className="volunteer-kicker">COMING UP</span><h2>Upcoming volunteering events</h2></div></div>
        <div className="volunteer-upcoming-list">{upcomingEvents.map(event => (
          <article key={event.id}><span className="upcoming-date"><CalendarDays size={16} />{event.start_date}</span><div><b>{event.title}</b><small>{event.project_name} · {event.location} · {event.participation_mode}</small></div><a href="#volunteer-opportunities">Explore <ArrowRight size={14} /></a></article>
        ))}{!upcomingEvents.length && <p className="volunteer-muted">Upcoming events will appear here when an opportunity is published.</p>}</div>
      </section>

      <section className="volunteer-block" id="volunteer-opportunities">
        <div className="volunteer-block-heading"><div><span className="volunteer-kicker">WAYS TO GET INVOLVED</span><h2>Active opportunities</h2></div><span className="volunteer-count">{opportunities.length} open</span></div>
        <div className="volunteer-filters"><label><Search size={16} /><input value={search} onChange={event => setSearch(event.target.value)} placeholder="Search opportunities, projects or locations" /></label>
          <select aria-label="Filter by category" value={category} onChange={event => setCategory(event.target.value)}><option value="">All categories</option>{interestOptions.map(item => <option key={item}>{item}</option>)}</select>
          <select aria-label="Filter by mode" value={mode} onChange={event => setMode(event.target.value)}><option value="">All modes</option>{['Online', 'Offline', 'Hybrid'].map(item => <option key={item}>{item}</option>)}</select>
        </div>
        <div className="volunteer-opportunity-grid">{filteredOpportunities.map((opportunity, index) => (
          <motion.div key={opportunity.id} initial={reducedMotion ? false : { opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: Math.min(index * 0.045, 0.3) }}>
            <OpportunityCard opportunity={opportunity} registration={registrationsByOpportunity.get(opportunity.id)} onRegister={register} onCancel={cancelRegistration} busy={busyId === (registrationsByOpportunity.get(opportunity.id)?.id || opportunity.id)} />
          </motion.div>
        ))}{!filteredOpportunities.length && <div className="volunteer-empty"><Sparkles /><h3>No matching opportunities yet</h3><p>Try a different search, or check back as new projects are added.</p></div>}</div>
      </section>

      <section className="volunteer-block" id="my-contributions">
        <div className="volunteer-block-heading"><div><span className="volunteer-kicker">YOUR COMMUNITY IMPACT</span><h2>My contributions</h2></div><span className="volunteer-count">{completedCount} verified</span></div>
        <ContributionForm opportunities={opportunities} value={contribution} setValue={setContribution} onSubmit={submitContribution} saving={saving} />
        <div className="volunteer-contribution-list">{dashboard.contributions.map(item => (
          <article className="volunteer-contribution" key={item.id}><span className={`contribution-state ${(item.status || '').toLowerCase()}`}>{item.status === 'Verified' ? <CheckCircle2 size={17} /> : <Clock3 size={17} />}</span><div><b>{item.title}</b><small>{item.category} · {item.contribution_date}{item.opportunity_title ? ` · ${item.opportunity_title}` : ''}</small><p>{item.description}</p>{item.verification_note && <small>Review: {item.verification_note}</small>}</div><span className={`registration-status ${(item.status || '').toLowerCase()}`}>{item.status}</span></article>
        ))}{!dashboard.contributions.length && <p className="volunteer-muted">No contributions reported yet.</p>}</div>
      </section>

      <section className="volunteer-block volunteer-registration-block" id="my-volunteer-requests">
        <div className="volunteer-block-heading"><div><span className="volunteer-kicker">KEEP TRACK</span><h2>My volunteer requests</h2></div><span className="volunteer-count">{pendingCount} pending</span></div>
        <div className="volunteer-registration-list">{dashboard.registrations.map(item => (
          <div className="volunteer-registration-row" key={item.id}><div><b>{item.opportunity_title}</b><small>{item.project_name}</small></div><span className={`registration-status ${(item.status || '').toLowerCase()}`}>{item.status}</span></div>
        ))}{!dashboard.registrations.length && <p className="volunteer-muted">Your opportunity registrations will appear here.</p>}</div>
      </section>
    </div>
  );
}

function ManagementDashboard({ api, setMessage, setError }) {
  const [management, setManagement] = useState({ stats: {}, profiles: [], opportunities: [], registrations: [], contributions: [], badges: [] });
  const [form, setForm] = useState(emptyOpportunity);
  const [editingId, setEditingId] = useState(null);
  const [search, setSearch] = useState('');
  const [saving, setSaving] = useState(false);
  const [reviewNotes, setReviewNotes] = useState({});
  const [selectedBadges, setSelectedBadges] = useState({});
  async function load() {
    try {
      const result = await api(`/volunteering/management${search ? `?search=${encodeURIComponent(search)}` : ''}`);
      setManagement(result);
    } catch (error) {
      setError(error.message);
    }
  }
  useEffect(() => { load(); }, [search]);

  function editOpportunity(opportunity) {
    setEditingId(opportunity.id);
    setForm({ ...opportunity, required_skills: opportunity.required_skills || [], required_volunteers: opportunity.required_volunteers || 1 });
    document.getElementById('volunteer-opportunity-form')?.scrollIntoView({ behavior: 'smooth', block: 'center' });
  }
  async function saveOpportunity(event) {
    event.preventDefault();
    setSaving(true);
    try {
      const payload = { ...form, required_volunteers: Number(form.required_volunteers) };
      await api(`/volunteering/opportunities${editingId ? `/${editingId}` : ''}`, {
        method: editingId ? 'PUT' : 'POST',
        body: JSON.stringify(payload),
      });
      setMessage(editingId ? 'Volunteering opportunity updated.' : 'Volunteering opportunity published.');
      setForm(emptyOpportunity);
      setEditingId(null);
      await load();
    } catch (error) {
      setError(error.message);
    } finally {
      setSaving(false);
    }
  }
  async function updateOpportunityStatus(opportunity, status) {
    try {
      await api(`/volunteering/opportunities/${opportunity.id}`, {
        method: 'PUT',
        body: JSON.stringify({ ...opportunity, status }),
      });
      setMessage(`Opportunity status changed to ${status}.`);
      await load();
    } catch (error) {
      setError(error.message);
    }
  }
  async function reviewRegistration(registration, status) {
    try {
      await api(`/volunteering/registrations/${registration.id}/status`, {
        method: 'PATCH',
        body: JSON.stringify({ status, note: reviewNotes[registration.id] || '' }),
      });
      setMessage(`Volunteer registration ${status.toLowerCase()}.`);
      await load();
    } catch (error) {
      setError(error.message);
    }
  }
  async function reviewContribution(contribution, status) {
    try {
      await api(`/volunteering/contributions/${contribution.id}/review`, {
        method: 'PATCH',
        body: JSON.stringify({
          status,
          note: reviewNotes[`contribution-${contribution.id}`] || '',
          badge_types: status === 'Verified' ? (selectedBadges[contribution.id] || []) : [],
        }),
      });
      setMessage(status === 'Verified' ? 'Contribution verified and eligible badges awarded.' : 'Contribution marked as not verified.');
      await load();
    } catch (error) {
      setError(error.message);
    }
  }
  function toggleBadge(contributionId, badgeType) {
    const selected = selectedBadges[contributionId] || [];
    setSelectedBadges({
      ...selectedBadges,
      [contributionId]: selected.includes(badgeType) ? selected.filter(item => item !== badgeType) : [...selected, badgeType],
    });
  }
  function changeSkillList(value) {
    setForm({ ...form, required_skills: value.split(',').map(item => item.trim()).filter(Boolean) });
  }

  return (
    <div className="volunteer-page volunteer-management">
      <section className="volunteer-hero manager-hero"><div className="volunteer-hero-copy"><span className="volunteer-kicker"><ShieldCheck size={14} /> VOLUNTEER PROGRAM MANAGEMENT</span><h2>Coordinate good work.<br /><em>Recognize real impact.</em></h2><p>Create opportunities, support volunteers and verify contributions before awarding recognition.</p></div><div className="volunteer-hero-emblem"><div className="emblem-ring ring-one" /><div className="emblem-ring ring-two" /><span><ShieldCheck size={36} /></span><small>TEAM PORTAL</small></div></section>
      <section className="volunteer-summary">
        {[
          ['Registered volunteers', management.stats.registered_volunteers || 0, UsersRound],
          ['Open opportunities', management.stats.open_opportunities || 0, HeartHandshake],
          ['Pending registrations', management.stats.pending_registrations || 0, Clock3],
          ['Contributions to verify', management.stats.pending_contributions || 0, Award],
        ].map(([label, value, Icon]) => <div key={label}><span className="volunteer-summary-icon"><Icon /></span><b>{value}</b><small>{label}</small></div>)}
      </section>
      <section className="volunteer-block" id="volunteer-opportunity-form">
        <div className="volunteer-block-heading"><div><span className="volunteer-kicker">PUBLISH AN OPPORTUNITY</span><h2>{editingId ? 'Update opportunity' : 'Create a volunteering opportunity'}</h2></div>{editingId && <button type="button" className="volunteer-quiet" onClick={() => { setEditingId(null); setForm(emptyOpportunity); }}>Cancel edit</button>}</div>
        <form className="volunteer-editor" onSubmit={saveOpportunity}>
          <div className="volunteer-form-grid">
            <label className="volunteer-field"><span>Opportunity title</span><input required maxLength={180} value={form.title} onChange={event => setForm({ ...form, title: event.target.value })} /></label>
            <label className="volunteer-field"><span>Project name</span><input required maxLength={180} value={form.project_name} onChange={event => setForm({ ...form, project_name: event.target.value })} /></label>
            <label className="volunteer-field"><span>Volunteering category</span><select value={form.category} onChange={event => setForm({ ...form, category: event.target.value })}>{interestOptions.map(item => <option key={item}>{item}</option>)}</select></label>
            <label className="volunteer-field"><span>Required skills (comma separated)</span><input value={form.required_skills.join(', ')} onChange={event => changeSkillList(event.target.value)} placeholder="Facilitation, Python, mentoring…" /></label>
            <label className="volunteer-field"><span>Location</span><input required maxLength={180} value={form.location} onChange={event => setForm({ ...form, location: event.target.value })} /></label>
            <label className="volunteer-field"><span>Online / Offline / Hybrid</span><select value={form.participation_mode} onChange={event => setForm({ ...form, participation_mode: event.target.value })}>{['Online', 'Offline', 'Hybrid'].map(item => <option key={item}>{item}</option>)}</select></label>
            <label className="volunteer-field"><span>Required volunteers</span><input required type="number" min="1" max="5000" value={form.required_volunteers} onChange={event => setForm({ ...form, required_volunteers: event.target.value })} /></label>
            <label className="volunteer-field"><span>Contact person</span><input required maxLength={160} value={form.contact_person} onChange={event => setForm({ ...form, contact_person: event.target.value })} /></label>
            <label className="volunteer-field"><span>Start date</span><input required type="date" value={form.start_date} onChange={event => setForm({ ...form, start_date: event.target.value })} /></label>
            <label className="volunteer-field"><span>End date</span><input required type="date" min={form.start_date || undefined} value={form.end_date} onChange={event => setForm({ ...form, end_date: event.target.value })} /></label>
            <label className="volunteer-field"><span>Registration deadline</span><input required type="date" max={form.start_date || undefined} value={form.registration_deadline} onChange={event => setForm({ ...form, registration_deadline: event.target.value })} /></label>
            <label className="volunteer-field"><span>Opportunity status</span><select value={form.status} onChange={event => setForm({ ...form, status: event.target.value })}>{['Open', 'Closed', 'Cancelled', 'Completed'].map(item => <option key={item}>{item}</option>)}</select></label>
            <label className="volunteer-field wide"><span>Description</span><textarea required rows="3" maxLength={5000} value={form.description} onChange={event => setForm({ ...form, description: event.target.value })} /></label>
          </div>
          <button className="volunteer-primary" disabled={saving}>{saving ? 'Saving…' : editingId ? 'Save opportunity changes' : 'Publish opportunity'} <ArrowRight size={16} /></button>
        </form>
      </section>

      <section className="volunteer-block">
        <div className="volunteer-block-heading"><div><span className="volunteer-kicker">ALUMNI NETWORK</span><h2>Registered volunteers</h2></div><label className="volunteer-manager-search"><Search size={15} /><input value={search} onChange={event => setSearch(event.target.value)} placeholder="Search alumni name or email" /></label></div>
        <div className="volunteer-member-grid">{management.profiles.map(profile => (
          <article className="volunteer-member" key={profile.user_id}><span className="member-avatar">{profile.alumni_name?.[0] || 'A'}</span><div><b>{profile.alumni_name}</b><small>{profile.availability} · {profile.participation_mode}</small><div className="opportunity-tags">{profile.interests.map(item => <span key={item}>{item}</span>)}</div></div></article>
        ))}{!management.profiles.length && <p className="volunteer-muted">No volunteers match this search.</p>}</div>
      </section>

      <section className="volunteer-block">
        <div className="volunteer-block-heading"><div><span className="volunteer-kicker">CURRENT PROJECTS</span><h2>Manage opportunities</h2></div></div>
        <div className="volunteer-opportunity-grid">{management.opportunities.map(opportunity => (
          <OpportunityCard key={opportunity.id} opportunity={opportunity} manager onEdit={editOpportunity} onStatus={updateOpportunityStatus} />
        ))}{!management.opportunities.length && <p className="volunteer-muted">No opportunities have been published yet.</p>}</div>
      </section>

      <section className="volunteer-block">
        <div className="volunteer-block-heading"><div><span className="volunteer-kicker">REVIEW REQUESTS</span><h2>Volunteer registrations</h2></div></div>
        <div className="volunteer-review-list">{management.registrations.map(registration => (
          <article className="volunteer-review-row" key={registration.id}><div><b>{registration.alumni_name}</b><small>{registration.opportunity_title} · {registration.registered_at ? new Date(registration.registered_at).toLocaleDateString() : ''}</small></div><span className={`registration-status ${(registration.status || '').toLowerCase()}`}>{registration.status}</span>
            {registration.status === 'Pending' && <><input aria-label={`Review note for ${registration.alumni_name}`} placeholder="Optional review note" value={reviewNotes[registration.id] || ''} onChange={event => setReviewNotes({ ...reviewNotes, [registration.id]: event.target.value })} /><button type="button" className="review-approve" onClick={() => reviewRegistration(registration, 'Approved')}>Approve</button><button type="button" className="review-reject" onClick={() => reviewRegistration(registration, 'Rejected')}>Reject</button></>}
          </article>
        ))}{!management.registrations.length && <p className="volunteer-muted">No volunteer registrations yet.</p>}</div>
      </section>

      <section className="volunteer-block">
        <div className="volunteer-block-heading"><div><span className="volunteer-kicker">VERIFY BEFORE RECOGNIZING</span><h2>Contributions & badges</h2></div></div>
        <div className="volunteer-review-list">{management.contributions.map(contribution => (
          <article className="volunteer-contribution-review" key={contribution.id}><div className="contribution-review-head"><div><b>{contribution.title}</b><small>{contribution.alumni_name} · {contribution.category} · {contribution.contribution_date}</small></div><span className={`registration-status ${(contribution.status || '').toLowerCase()}`}>{contribution.status}</span></div><p>{contribution.description}</p>
            {contribution.status === 'Pending' && <><label className="volunteer-field"><span>Verification note</span><input value={reviewNotes[`contribution-${contribution.id}`] || ''} onChange={event => setReviewNotes({ ...reviewNotes, [`contribution-${contribution.id}`]: event.target.value })} placeholder="How was participation confirmed?" /></label><fieldset className="volunteer-award-options"><legend>Additional badges (optional)</legend>{extraBadgeOptions.map(({ title }) => <label key={title}><input type="checkbox" checked={(selectedBadges[contribution.id] || []).includes(title)} onChange={() => toggleBadge(contribution.id, title)} />{title}</label>)}</fieldset><p className="volunteer-muted">Active Volunteer is added automatically after verification.</p><div className="volunteer-review-actions"><button type="button" className="review-approve" onClick={() => reviewContribution(contribution, 'Verified')}>Verify & award selected badges</button><button type="button" className="review-reject" onClick={() => reviewContribution(contribution, 'Rejected')}>Reject contribution</button></div></>}
            {contribution.verification_note && <small>Review note: {contribution.verification_note}</small>}
          </article>
        ))}{!management.contributions.length && <p className="volunteer-muted">No contributions submitted for review.</p>}</div>
      </section>
    </div>
  );
}

export default function AlumniVolunteering({ user, api, setMessage, setError }) {
  const manager = ['admin', 'core'].includes(user.role);
  return (
    <AnimatePresence mode="wait">
      <motion.div key={manager ? 'management' : 'alumni'} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
        {manager
          ? <ManagementDashboard api={api} setMessage={setMessage} setError={setError} />
          : <AlumniDashboard api={api} setMessage={setMessage} setError={setError} />}
      </motion.div>
    </AnimatePresence>
  );
}

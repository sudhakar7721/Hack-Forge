import React, { useEffect, useMemo, useState } from 'react';
import { safeExternalUrl } from '../utils/safeUrl';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import {
  ArrowRight, ArrowUpRight, Award, BookOpen, BriefcaseBusiness, CalendarDays,
  Check, CheckCircle2, Clock3, Compass, GraduationCap, HeartHandshake, Lightbulb,
  MapPin, Plus, Search, Send, Sparkles, Target, Trash2, Upload, X,
} from 'lucide-react';

const GOALS = [
  'Looking for a Job', 'Switching to a Better Job', 'Seeking Internship Opportunities',
  'Upskilling / Learning New Technologies', 'Preparing for Higher Studies',
  'Planning to Study Abroad', 'Starting a Business / Startup', 'Becoming a Freelancer',
  'Seeking Career Guidance', 'Exploring New Career Domains',
  'Not Looking for Opportunities Currently',
];
const OPPORTUNITY_TYPES = [
  'Job', 'Internship', 'Referral', 'Higher Studies', 'Scholarship',
  'Certification / Training', 'Startup / Business Support', 'Freelance Opportunity', 'Mentorship',
];
const EMPTY_PROFILE = {
  career_goals: [], current_career_status: '', current_job_education_status: '',
  current_domain: '', target_domain: '', current_designation: '', target_designation: '',
  current_company_institution: '', preferred_companies: [], preferred_job_roles: [],
  preferred_work_location: '', work_mode_preference: '', expected_salary_range: '',
  skills_to_improve: [], technologies_to_learn: [], certifications_planned: [],
  higher_studies_preferences: [], study_abroad_countries: [], business_startup_interests: '',
  career_challenges: '', guidance_or_mentorship_needed: '', preferred_contact_method: '',
  profile_visibility: 'Private Profile',
};
const EMPTY_SKILL = {
  skill_name: '', status: 'Planned', target_completion_date: '',
  resource_url: '', progress_percent: 0,
};
const EMPTY_GUIDANCE = {
  preferred_mentor_domain: '', guidance_type: 'Career Planning',
  availability: '', problem_description: '',
};
const EMPTY_OPPORTUNITY = {
  title: '', opportunity_type: 'Job', company_organization: '', description: '',
  required_skills: [], eligibility: '', location: '', work_mode: 'Remote',
  experience_requirement: '', application_deadline: '', external_application_url: '',
  contact_information: '', status: 'Pending Approval',
};
const LIST_FIELDS = new Set([
  'career_goals', 'preferred_companies', 'preferred_job_roles', 'skills_to_improve',
  'technologies_to_learn', 'certifications_planned', 'higher_studies_preferences',
  'study_abroad_countries', 'required_skills',
]);

function commaValue(value) {
  return Array.isArray(value) ? value.join(', ') : value || '';
}

function commaList(value) {
  return [...new Set(value.split(',').map(item => item.trim()).filter(Boolean))];
}

function Field({ label, value, onChange, type = 'text', placeholder = '', required = false, ...props }) {
  return (
    <label className="cg-field">
      <span>{label}{required && <i> *</i>}</span>
      <input type={type} value={value ?? ''} onChange={event => onChange(event.target.value)} placeholder={placeholder} required={required} {...props} />
    </label>
  );
}

function SelectField({ label, value, onChange, options, placeholder = 'Choose an option' }) {
  return (
    <label className="cg-field">
      <span>{label}</span>
      <select value={value || ''} onChange={event => onChange(event.target.value)}>
        <option value="">{placeholder}</option>
        {options.map(option => <option key={option} value={option}>{option}</option>)}
      </select>
    </label>
  );
}

function TextArea({ label, value, onChange, rows = 3, required = false, placeholder = '' }) {
  return (
    <label className="cg-field cg-field-wide">
      <span>{label}{required && <i> *</i>}</span>
      <textarea rows={rows} value={value || ''} onChange={event => onChange(event.target.value)} required={required} placeholder={placeholder} />
    </label>
  );
}

function CareerGrowthOverview({ dashboard, onEdit, onTab, reducedMotion }) {
  const completion = dashboard?.completion || { percentage: 0, missing_details: [], readiness_status: 'In progress' };
  const learning = dashboard?.learning_progress || { total: 0, completed: 0, average_percent: 0 };
  return (
    <div className="cg-overview">
      <section className="cg-hero">
        <div className="cg-hero-orbit cg-orbit-a" />
        <div className="cg-hero-orbit cg-orbit-b" />
        <motion.div
          className="cg-emblem"
          animate={reducedMotion ? undefined : { y: [0, -7, 0], rotate: [-2, 2, -2] }}
          transition={{ duration: 6, repeat: Infinity, ease: 'easeInOut' }}
        ><GraduationCap size={38} /><span>GROW</span></motion.div>
        <div className="cg-hero-copy">
          <span className="cg-kicker"><Sparkles size={14} /> YOUR NEXT CHAPTER</span>
          <h2>Make your next move<br /><em>with intention.</em></h2>
          <p>Set a direction, build new skills, and connect your experience with opportunities that fit.</p>
          <button type="button" className="cg-primary" onClick={onEdit}>Shape your career plan <ArrowRight size={16} /></button>
        </div>
        <div className="cg-completion-orb" style={{ '--cg-progress': `${completion.percentage}%` }} role="img" aria-label={`Career profile ${completion.percentage}% complete`}>
          <div><strong>{completion.percentage}<small>%</small></strong><span>PLAN BUILT</span></div>
        </div>
      </section>

      <div className="cg-stat-row">
        <div className="cg-stat"><span><Target size={17} /></span><small>Career readiness</small><b>{completion.readiness_status}</b></div>
        <div className="cg-stat"><span><BookOpen size={17} /></span><small>Learning plans</small><b>{learning.total} <i>·</i> {learning.completed} completed</b></div>
        <div className="cg-stat"><span><HeartHandshake size={17} /></span><small>Guidance requests</small><b>{dashboard?.guidance_requests?.filter(item => !['Completed', 'Rejected'].includes(item.status)).length || 0} active</b></div>
      </div>

      <div className="cg-content-grid">
        <section className="cg-panel cg-progress-panel">
          <div className="cg-panel-heading"><div><span className="cg-kicker"><Compass size={13} /> CAREER READINESS</span><h3>Your plan, at a glance.</h3></div><button type="button" className="cg-link-button" onClick={onEdit}>Update profile <ArrowUpRight size={14} /></button></div>
          <p className="cg-muted">{completion.readiness_rules}</p>
          <div className="cg-checklist">{completion.checklist?.map(item => (
            <div className="cg-check-item" key={item.key}>
              <span className={item.complete ? 'cg-check-done' : ''}>{item.complete ? <Check size={13} /> : <span />}</span>
              <div><b>{item.label}</b><small>{item.weight}% of profile completion</small></div>
              <strong>{item.complete ? 'Added' : 'To do'}</strong>
            </div>
          ))}</div>
          {completion.missing_details?.length > 0 && <p className="cg-missing">Next up: {completion.missing_details.slice(0, 2).join(' · ')}</p>}
        </section>

        <section className="cg-panel cg-learning-panel">
          <div className="cg-panel-heading"><div><span className="cg-kicker"><Lightbulb size={13} /> UPSKILLING</span><h3>Keep learning forward.</h3></div><button type="button" className="cg-icon-link" onClick={() => onTab('Upskilling')} aria-label="Open upskilling"><ArrowUpRight size={17} /></button></div>
          <div className="cg-learning-meter"><span style={{ '--cg-learning': `${learning.average_percent}%` }} /><b>{learning.average_percent}%</b></div>
          <p className="cg-muted">Average progress across {learning.total} learning {learning.total === 1 ? 'plan' : 'plans'}.</p>
          <button type="button" className="cg-secondary" onClick={() => onTab('Upskilling')}>View learning plans <ArrowRight size={14} /></button>
        </section>
      </div>

      <section className="cg-panel">
        <div className="cg-panel-heading"><div><span className="cg-kicker"><BriefcaseBusiness size={13} /> MATCHED TO YOUR PLAN</span><h3>Opportunities worth a look.</h3></div><button type="button" className="cg-link-button" onClick={() => onTab('Opportunities')}>Browse all <ArrowUpRight size={14} /></button></div>
        <div className="cg-opportunity-list">
          {dashboard?.matched_opportunities?.slice(0, 3).map(item => <article className="cg-opportunity-mini" key={item.id}>
            <span className="cg-op-icon"><BriefcaseBusiness size={17} /></span><div><small>{item.company_organization} · {item.opportunity_type}</small><b>{item.title}</b><span>{item.match_reasons?.join(' · ')}</span></div><ArrowUpRight size={15} />
          </article>)}
          {!dashboard?.matched_opportunities?.length && <div className="cg-empty-inline"><Sparkles size={17} /><span>Complete your career goals and skills to find opportunities matched to your interests.</span></div>}
        </div>
      </section>

      {!!dashboard?.announcements?.length && <section className="cg-panel cg-announcements">
        <span className="cg-kicker"><Award size={13} /> FROM MAATRAM</span>
        {dashboard.announcements.slice(0, 3).map(item => <article key={item.id}><b>{item.title}</b><p>{item.message}</p>{safeExternalUrl(item.link) && <a href={safeExternalUrl(item.link)} target="_blank" rel="noopener noreferrer">Learn more <ArrowUpRight size={13} /></a>}</article>)}
      </section>}

      {!!dashboard?.timeline?.length && <section className="cg-panel">
        <div className="cg-panel-heading"><div><span className="cg-kicker"><CalendarDays size={13} /> YOUR MOMENTUM</span><h3>Career development timeline.</h3></div><button type="button" className="cg-link-button" onClick={() => onTab('Upskilling')}>Add learning milestone <Plus size={14} /></button></div>
        <div className="cg-timeline">{dashboard.timeline.slice(0, 8).map((item, index) => <motion.div className="cg-timeline-item" key={`${item.type}-${item.title}-${index}`} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: reducedMotion ? 0 : index * 0.045 }}><span className="cg-timeline-dot" /><small>{item.date ? new Date(item.date).toLocaleDateString() : 'Recently'} · {item.status}</small><b>{item.title}</b></motion.div>)}</div>
      </section>}
    </div>
  );
}

function CareerProfileForm({ value, setValue, onSave, onCancel, saving }) {
  const update = (key, next) => setValue(current => ({ ...current, [key]: next }));
  const listField = (key, label) => (
    <Field key={key} label={label} value={commaValue(value[key])} onChange={input => update(key, commaList(input))} placeholder="Separate items with commas" />
  );
  return (
    <form className="cg-panel cg-form" onSubmit={onSave}>
      <div className="cg-panel-heading"><div><span className="cg-kicker"><Target size={13} /> CAREER DEVELOPMENT PROFILE</span><h3>Define what’s next for you.</h3><p className="cg-muted">Optional private details stay protected by your visibility setting.</p></div><button className="cg-icon-link" type="button" onClick={onCancel} aria-label="Close form"><X size={17} /></button></div>
      <div className="cg-form-section"><h4>Career direction</h4><div className="cg-goal-picker">{GOALS.map(goal => <label key={goal} className={value.career_goals.includes(goal) ? 'selected' : ''}><input type="checkbox" checked={value.career_goals.includes(goal)} onChange={event => update('career_goals', event.target.checked ? [...value.career_goals, goal] : value.career_goals.filter(item => item !== goal))} />{goal}</label>)}</div>
        <div className="cg-field-grid"><SelectField label="Current career status" value={value.current_career_status} onChange={next => update('current_career_status', next)} options={['Working', 'Higher Studies', 'Business', 'Preparing for Opportunities', 'Seeking Job', 'Other', 'Employed', 'Self-employed', 'Studying', 'Seeking opportunities', 'Not Looking for Opportunities Currently']} /><Field label="Current job / education status" value={value.current_job_education_status} onChange={next => update('current_job_education_status', next)} /><Field label="Current domain" value={value.current_domain} onChange={next => update('current_domain', next)} /><Field label="Target domain" value={value.target_domain} onChange={next => update('target_domain', next)} /><Field label="Current designation" value={value.current_designation} onChange={next => update('current_designation', next)} /><Field label="Target designation" value={value.target_designation} onChange={next => update('target_designation', next)} /><Field label="Current company / institution" value={value.current_company_institution} onChange={next => update('current_company_institution', next)} /></div>
      </div>
      <div className="cg-form-section"><h4>Preferences and skills</h4><div className="cg-field-grid">{listField('preferred_companies', 'Preferred companies')}{listField('preferred_job_roles', 'Preferred job roles')}<Field label="Preferred work location" value={value.preferred_work_location} onChange={next => update('preferred_work_location', next)} /><SelectField label="Work mode preference" value={value.work_mode_preference} onChange={next => update('work_mode_preference', next)} options={['Remote', 'Hybrid', 'On-site', 'Flexible']} />{listField('skills_to_improve', 'Skills to improve')}{listField('technologies_to_learn', 'Technologies to learn')}{listField('certifications_planned', 'Certifications planned')}{listField('higher_studies_preferences', 'Higher studies course preferences')}{listField('study_abroad_countries', 'Study abroad countries')}</div></div>
      <div className="cg-form-section"><h4>Your support plan</h4><div className="cg-field-grid"><TextArea label="Business / startup interests" value={value.business_startup_interests} onChange={next => update('business_startup_interests', next)} /><TextArea label="Career challenges" value={value.career_challenges} onChange={next => update('career_challenges', next)} /><TextArea label="Guidance or mentorship needed" value={value.guidance_or_mentorship_needed} onChange={next => update('guidance_or_mentorship_needed', next)} /><Field label="Expected salary range (optional)" value={value.expected_salary_range} onChange={next => update('expected_salary_range', next)} /><SelectField label="Preferred contact method" value={value.preferred_contact_method} onChange={next => update('preferred_contact_method', next)} options={['In-app', 'Email', 'Phone', 'LinkedIn', 'Other']} /><SelectField label="Profile visibility" value={value.profile_visibility} onChange={next => update('profile_visibility', next)} options={['Public to Alumni Community', 'Admin and Core Team Only', 'Private Profile']} /></div><p className="cg-privacy-note">Your expected salary, challenges, and contact preference are not shown in the Alumni Community directory.</p></div>
      <div className="cg-form-actions"><button type="button" className="cg-secondary" onClick={onCancel}>Cancel</button><button type="submit" className="cg-primary" disabled={saving}>{saving ? 'Saving…' : 'Save career plan'} <Check size={15} /></button></div>
    </form>
  );
}

function SkillPlans({ skills, api, onChanged, setError, setMessage }) {
  const [form, setForm] = useState(EMPTY_SKILL);
  const [editing, setEditing] = useState(null);
  const [busy, setBusy] = useState(false);
  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    try {
      const body = { ...form, progress_percent: Number(form.progress_percent) };
      if (body.status === 'Completed') body.progress_percent = 100;
      await api(editing ? `/alumni/career-growth/skills/${editing}` : '/alumni/career-growth/skills', {
        method: editing ? 'PUT' : 'POST',
        body: JSON.stringify(body),
      });
      setForm(EMPTY_SKILL);
      setEditing(null);
      setMessage('Learning plan saved.');
      await onChanged();
    } catch (error) { setError(error.message); }
    finally { setBusy(false); }
  }
  async function remove(id) {
    try { await api(`/alumni/career-growth/skills/${id}`, { method: 'DELETE' }); setMessage('Learning plan removed.'); await onChanged(); }
    catch (error) { setError(error.message); }
  }
  async function uploadCertificate(id, file) {
    if (!file) return;
    if (file.size > 5 * 1024 * 1024) { setError('Certificate must be 5 MB or smaller.'); return; }
    const body = new FormData();
    body.append('file', file);
    try { await api(`/alumni/career-growth/skills/${id}/certificate`, { method: 'POST', body }); setMessage('Certificate uploaded securely.'); await onChanged(); }
    catch (error) { setError(error.message); }
  }
  return (
    <div className="cg-subpage">
      <section className="cg-panel cg-subhero"><span className="cg-kicker"><Lightbulb size={13} /> SKILLS & UPSKILLING</span><h3>Turn curiosity into capability.</h3><p>Choose a skill, set a target date, and track your progress. Completion is based on the learning plans you record.</p></section>
      <form className="cg-panel cg-skill-form" onSubmit={submit}><div className="cg-panel-heading"><div><h3>{editing ? 'Update learning plan' : 'Add a learning plan'}</h3><p className="cg-muted">Add a resource link or attach a certificate after completion.</p></div></div><div className="cg-field-grid"><Field label="Skill or technology" required value={form.skill_name} onChange={next => setForm({ ...form, skill_name: next })} placeholder="e.g. Data visualization" /><SelectField label="Learning status" value={form.status} onChange={next => setForm({ ...form, status: next, progress_percent: next === 'Completed' ? 100 : form.progress_percent })} options={['Planned', 'Currently Learning', 'Completed', 'Paused']} /><Field label="Target completion date" type="date" value={form.target_completion_date} onChange={next => setForm({ ...form, target_completion_date: next })} /><Field label="Learning resource URL (HTTPS)" type="url" value={form.resource_url} onChange={next => setForm({ ...form, resource_url: next })} /><label className="cg-field cg-field-wide"><span>Progress · {form.progress_percent}%</span><input type="range" min="0" max="100" step="5" value={form.progress_percent} disabled={form.status === 'Completed'} onChange={event => setForm({ ...form, progress_percent: Number(event.target.value) })} /></label></div><div className="cg-form-actions">{editing && <button type="button" className="cg-secondary" onClick={() => { setEditing(null); setForm(EMPTY_SKILL); }}>Cancel edit</button>}<button type="submit" className="cg-primary" disabled={busy}>{busy ? 'Saving…' : editing ? 'Update plan' : 'Add to my plan'} <Plus size={15} /></button></div></form>
      <div className="cg-skill-list">{skills.map(skill => <article className="cg-skill-item" key={skill.id}><div className="cg-skill-mark"><BookOpen size={17} /></div><div className="cg-skill-main"><div className="cg-skill-title"><div><b>{skill.skill_name}</b><small>{skill.status}{skill.target_completion_date ? ` · target ${new Date(skill.target_completion_date).toLocaleDateString()}` : ''}</small></div><strong>{skill.progress_percent}%</strong></div><div className="cg-skill-progress" role="progressbar" aria-label={`${skill.skill_name} learning progress`} aria-valuemin="0" aria-valuemax="100" aria-valuenow={skill.progress_percent}><i style={{ width: `${skill.progress_percent}%` }} /></div><div className="cg-skill-links">{safeExternalUrl(skill.resource_url) && <a href={safeExternalUrl(skill.resource_url)} target="_blank" rel="noopener noreferrer">Learning resource <ArrowUpRight size={13} /></a>}{skill.has_certificate && safeExternalUrl(skill.certificate_url) && <a href={safeExternalUrl(skill.certificate_url)} target="_blank" rel="noopener noreferrer">View certificate <Award size={13} /></a>}<label className="cg-file-action"><Upload size={13} /> {skill.has_certificate ? 'Replace certificate' : 'Upload certificate'}<input type="file" accept="application/pdf,image/png,image/jpeg" onChange={event => uploadCertificate(skill.id, event.target.files?.[0])} /></label></div></div><div className="cg-skill-actions"><button type="button" onClick={() => { setEditing(skill.id); setForm({ skill_name: skill.skill_name, status: skill.status, target_completion_date: skill.target_completion_date || '', resource_url: skill.resource_url || '', progress_percent: skill.progress_percent }); window.scrollTo({ top: 0, behavior: 'smooth' }); }} aria-label={`Edit ${skill.skill_name}`}>Edit</button><button type="button" onClick={() => remove(skill.id)} aria-label={`Delete ${skill.skill_name}`}><Trash2 size={15} /></button></div></article>)}{!skills.length && <div className="cg-empty"><BookOpen size={22} /><b>No learning plans yet</b><span>Add one skill you want to practice next.</span></div>}</div>
    </div>
  );
}

function Guidance({ requests, api, onChanged, setError, setMessage }) {
  const [form, setForm] = useState(EMPTY_GUIDANCE);
  const [busy, setBusy] = useState(false);
  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    try {
      await api('/alumni/career-guidance', { method: 'POST', body: JSON.stringify(form) });
      setForm(EMPTY_GUIDANCE);
      setMessage('Your private guidance request was submitted.');
      await onChanged();
    } catch (error) { setError(error.message); }
    finally { setBusy(false); }
  }
  return (
    <div className="cg-subpage cg-guidance-layout">
      <form className="cg-panel cg-form" onSubmit={submit}><span className="cg-kicker"><HeartHandshake size={13} /> CAREER GUIDANCE</span><h3>Ask for a useful conversation.</h3><p className="cg-muted">Only you, your assigned mentor, Admin and Core Team can view this request.</p><div className="cg-field-grid"><Field label="Preferred mentor domain" required value={form.preferred_mentor_domain} onChange={next => setForm({ ...form, preferred_mentor_domain: next })} placeholder="e.g. Product design" /><SelectField label="Guidance type" value={form.guidance_type} onChange={next => setForm({ ...form, guidance_type: next })} options={['Career Planning', 'Job Search', 'Interview Preparation', 'Resume Review', 'Higher Studies', 'Study Abroad', 'Entrepreneurship', 'Domain Transition', 'Other']} /><TextArea label="Availability" required value={form.availability} onChange={next => setForm({ ...form, availability: next })} placeholder="Days and times that work for you" /><TextArea label="What would you like help with?" required value={form.problem_description} onChange={next => setForm({ ...form, problem_description: next })} rows={5} placeholder="Share the context and what a helpful outcome would look like." /></div><button type="submit" className="cg-primary" disabled={busy}>{busy ? 'Submitting…' : 'Send private request'} <Send size={14} /></button></form>
      <section className="cg-panel"><span className="cg-kicker"><Clock3 size={13} /> REQUEST HISTORY</span><h3>Your guidance journey.</h3><div className="cg-request-list">{requests.map(item => <article className="cg-request" key={item.id}><div><small>{item.guidance_type} · {item.preferred_mentor_domain}</small><b>{item.status}{item.mentor_name ? ` · ${item.mentor_name}` : ''}</b><p>{item.problem_description}</p></div><span>{new Date(item.updated_at).toLocaleDateString()}</span>{item.meeting_notes && <details><summary>Meeting notes</summary><p>{item.meeting_notes}</p></details>}</article>)}{!requests.length && <div className="cg-empty"><HeartHandshake size={22} /><b>No guidance requests</b><span>When you need support, your request and history will appear here.</span></div>}</div></section>
    </div>
  );
}

function OpportunityBoard({ items, api, onChanged, setError, setMessage }) {
  const [search, setSearch] = useState('');
  const [type, setType] = useState('');
  const [results, setResults] = useState(items);
  const [savedOnly, setSavedOnly] = useState(false);
  const [form, setForm] = useState(EMPTY_OPPORTUNITY);
  const [showForm, setShowForm] = useState(false);
  const [busy, setBusy] = useState(false);
  async function searchItems(event, showSaved = savedOnly) {
    event?.preventDefault();
    try {
      if (showSaved) {
        setResults(await api('/alumni/career-growth/saved'));
        return;
      }
      const params = new URLSearchParams({ search, opportunity_type: type, page_size: '30' });
      const response = await api(`/career-growth/opportunities?${params}`);
      setResults(response.items || []);
    } catch (error) { setError(error.message); }
  }
  useEffect(() => { if (!savedOnly) setResults(items); }, [items, savedOnly]);
  async function createOpportunity(event) {
    event.preventDefault();
    setBusy(true);
    try {
      await api('/career-growth/opportunities', { method: 'POST', body: JSON.stringify(form) });
      setForm(EMPTY_OPPORTUNITY);
      setShowForm(false);
      setMessage('Opportunity submitted. It will be visible after approval.');
      await onChanged();
    } catch (error) { setError(error.message); }
    finally { setBusy(false); }
  }
  async function toggleSave(item) {
    try {
      await api(`/career-growth/opportunities/${item.id}/save`, { method: item.is_saved ? 'DELETE' : 'POST' });
      setMessage(item.is_saved ? 'Opportunity removed from saved items.' : 'Opportunity saved.');
      await searchItems(undefined, savedOnly);
      await onChanged();
    } catch (error) { setError(error.message); }
  }
  async function setApplication(item, status) {
    try {
      await api(`/career-growth/opportunities/${item.id}/application`, { method: 'POST', body: JSON.stringify({ status, notes: item.application?.notes || '' }) });
      setMessage('Application tracker updated.');
      await searchItems(undefined, savedOnly);
      await onChanged();
    } catch (error) { setError(error.message); }
  }
  async function report(item) {
    const reason = window.prompt('Why are you reporting this opportunity? (Incorrect information, Expired opportunity, Suspicious or unsafe, Broken application link, Other)');
    if (!reason) return;
    const allowed = ['Incorrect information', 'Expired opportunity', 'Suspicious or unsafe', 'Broken application link', 'Other'];
    const selected = allowed.find(value => value.toLowerCase() === reason.trim().toLowerCase());
    if (!selected) { setError('Choose one of the listed report reasons.'); return; }
    try {
      await api(`/career-growth/opportunities/${item.id}/reports`, { method: 'POST', body: JSON.stringify({ reason: selected, details: '' }) });
      setMessage('Report sent to the Maatram team for review.');
    } catch (error) { setError(error.message); }
  }
  const visibleItems = useMemo(() => results, [results]);
  return (
    <div className="cg-subpage">
      <section className="cg-panel cg-subhero"><span className="cg-kicker"><BriefcaseBusiness size={13} /> OPPORTUNITIES</span><h3>Find a next step that fits.</h3><p>Only opportunities approved by Admin or Core Team are shown here. Alumni submissions are reviewed before they appear.</p><button type="button" className="cg-secondary" onClick={() => setShowForm(value => !value)}><Plus size={14} /> Share an opportunity</button></section>
      {showForm && <form className="cg-panel cg-form" onSubmit={createOpportunity}><div className="cg-panel-heading"><div><h3>Share an opportunity</h3><p className="cg-muted">Your submission will be reviewed before publication.</p></div><button type="button" className="cg-icon-link" onClick={() => setShowForm(false)} aria-label="Close"><X size={16} /></button></div><div className="cg-field-grid"><Field label="Title" required value={form.title} onChange={next => setForm({ ...form, title: next })} /><SelectField label="Opportunity type" value={form.opportunity_type} onChange={next => setForm({ ...form, opportunity_type: next })} options={OPPORTUNITY_TYPES} /><Field label="Company / organization" required value={form.company_organization} onChange={next => setForm({ ...form, company_organization: next })} /><Field label="Location" value={form.location} onChange={next => setForm({ ...form, location: next })} /><SelectField label="Work mode" value={form.work_mode} onChange={next => setForm({ ...form, work_mode: next })} options={['Remote', 'Hybrid', 'On-site', 'Online', 'Flexible']} /><Field label="Experience requirement" value={form.experience_requirement} onChange={next => setForm({ ...form, experience_requirement: next })} /><Field label="Required skills (comma separated)" value={commaValue(form.required_skills)} onChange={next => setForm({ ...form, required_skills: commaList(next) })} /><Field label="Application deadline" type="date" value={form.application_deadline} onChange={next => setForm({ ...form, application_deadline: next || null })} /><Field label="Application URL (HTTPS)" type="url" value={form.external_application_url} onChange={next => setForm({ ...form, external_application_url: next })} /><Field label="Contact information (optional)" value={form.contact_information} onChange={next => setForm({ ...form, contact_information: next })} /><TextArea label="Eligibility" value={form.eligibility} onChange={next => setForm({ ...form, eligibility: next })} /><TextArea label="Opportunity description" required value={form.description} onChange={next => setForm({ ...form, description: next })} /></div><div className="cg-form-actions"><button type="submit" className="cg-primary" disabled={busy}>{busy ? 'Submitting…' : 'Submit for approval'} <Send size={14} /></button></div></form>}
      <form className="cg-op-search" onSubmit={searchItems}><label><Search size={16} /><input value={search} onChange={event => setSearch(event.target.value)} placeholder="Search title, company, location…" /></label><select value={type} onChange={event => setType(event.target.value)}><option value="">All opportunity types</option>{OPPORTUNITY_TYPES.map(item => <option key={item}>{item}</option>)}</select><button type="submit" className="cg-secondary">Search</button><button type="button" className={`cg-secondary ${savedOnly ? 'cg-saved-active' : ''}`} onClick={() => { const next = !savedOnly; setSavedOnly(next); searchItems(undefined, next); }}>{savedOnly ? 'Show all' : 'Saved opportunities'}</button></form>
      <div className="cg-opportunity-grid">{visibleItems.map(item => <article className="cg-opportunity-card" key={item.id}><div className="cg-op-card-top"><span className="cg-op-icon"><BriefcaseBusiness size={17} /></span><span className="cg-op-type">{item.opportunity_type}</span><button type="button" className="cg-icon-link" onClick={() => toggleSave(item)} aria-label={item.is_saved ? 'Unsave opportunity' : 'Save opportunity'}><Award size={16} fill={item.is_saved ? 'currentColor' : 'none'} /></button></div><small>{item.company_organization}</small><h3>{item.title}</h3><p>{item.description}</p><div className="cg-op-meta"><span><MapPin size={13} />{item.location || 'Location flexible'}</span><span><Compass size={13} />{item.work_mode}</span>{item.application_deadline && <span><CalendarDays size={13} />Apply by {new Date(item.application_deadline).toLocaleDateString()}</span>}</div>{!!item.required_skills?.length && <div className="cg-op-tags">{item.required_skills.slice(0, 5).map(skill => <span key={skill}>{skill}</span>)}</div>}<div className="cg-op-actions">{item.application ? <label className="cg-application-status">Application status<select value={item.application.status} onChange={event => setApplication(item, event.target.value)}><option>Interested</option><option>Applied</option><option>Interviewing</option><option>Offer</option><option>Rejected</option><option>Withdrawn</option></select></label> : <button type="button" className="cg-primary" onClick={() => setApplication(item, 'Applied')}>Track as applied <ArrowRight size={14} /></button>}{safeExternalUrl(item.external_application_url) && <a href={safeExternalUrl(item.external_application_url)} target="_blank" rel="noopener noreferrer">Apply externally <ArrowUpRight size={14} /></a>}<button type="button" className="cg-report-link" onClick={() => report(item)}>Report</button></div></article>)}{!visibleItems.length && <div className="cg-empty"><Search size={22} /><b>{savedOnly ? 'No saved opportunities yet' : 'No published opportunities found'}</b><span>{savedOnly ? 'Save a role from the board to keep it here.' : 'Try a different search, or check back as new roles are approved.'}</span></div>}</div>
    </div>
  );
}

export default function AlumniCareerGrowth({ api, setMessage, setError }) {
  const [dashboard, setDashboard] = useState(null);
  const [tab, setTab] = useState('Overview');
  const [profile, setProfile] = useState(EMPTY_PROFILE);
  const [editingProfile, setEditingProfile] = useState(false);
  const [saving, setSaving] = useState(false);
  const [busy, setBusy] = useState(true);
  const reducedMotion = useReducedMotion();
  async function load() {
    try {
      const data = await api('/alumni/career-growth/dashboard');
      setDashboard(data);
      setProfile({ ...EMPTY_PROFILE, ...(data.profile || {}) });
    } catch (error) { setError(error.message); }
    finally { setBusy(false); }
  }
  useEffect(() => { load(); }, []);
  async function saveProfile(event) {
    event.preventDefault();
    setSaving(true);
    try {
      const data = await api('/alumni/career-growth/profile', { method: 'PUT', body: JSON.stringify(profile) });
      setProfile({ ...EMPTY_PROFILE, ...data });
      setEditingProfile(false);
      setMessage('Career development profile saved.');
      await load();
    } catch (error) { setError(error.message); }
    finally { setSaving(false); }
  }
  const tabs = ['Overview', 'Career Plan', 'Upskilling', 'Guidance', 'Opportunities'];
  return (
    <section className="cg-workspace">
      <header className="cg-heading"><div><span className="cg-kicker"><Sparkles size={13} /> CAREER GROWTH STUDIO</span><h2>Build your next chapter.</h2><p>A practical space for career goals, new skills, guidance, and opportunities.</p></div><div className="cg-heading-mark"><Target size={22} /></div></header>
      <nav className="cg-tabs" aria-label="Career growth sections">{tabs.map(item => <button key={item} type="button" className={tab === item ? 'active' : ''} onClick={() => setTab(item)}>{item}</button>)}</nav>
      {busy ? <div className="cg-loading"><span />Loading your career dashboard…</div> : <AnimatePresence mode="wait" initial={false}><motion.div key={tab} initial={reducedMotion ? false : { opacity: 0, y: 9 }} animate={{ opacity: 1, y: 0 }} exit={reducedMotion ? undefined : { opacity: 0, y: -5 }} transition={{ duration: reducedMotion ? 0 : 0.22 }}>
        {tab === 'Overview' && <CareerGrowthOverview dashboard={dashboard} onEdit={() => { setTab('Career Plan'); setEditingProfile(true); }} onTab={setTab} reducedMotion={reducedMotion} />}
        {tab === 'Career Plan' && (editingProfile ? <CareerProfileForm value={profile} setValue={setProfile} onSave={saveProfile} onCancel={() => setEditingProfile(false)} saving={saving} /> : <section className="cg-panel cg-profile-summary"><div className="cg-panel-heading"><div><span className="cg-kicker"><Target size={13} /> YOUR CAREER PLAN</span><h3>{profile.career_goals?.length ? 'Your goals are set.' : 'Start with what matters to you.'}</h3></div><button type="button" className="cg-primary" onClick={() => setEditingProfile(true)}>{profile.career_goals?.length ? 'Edit career plan' : 'Create career plan'} <ArrowRight size={14} /></button></div><div className="cg-goal-list">{profile.career_goals?.map(goal => <span key={goal}><CheckCircle2 size={14} />{goal}</span>)}</div><div className="cg-profile-summary-grid"><div><small>Current direction</small><b>{profile.current_domain || 'Add a current domain'}</b></div><div><small>Target direction</small><b>{profile.target_domain || 'Add a target domain'}</b></div><div><small>Preferred location</small><b>{profile.preferred_work_location || 'Not added'}</b></div><div><small>Visibility</small><b>{profile.profile_visibility}</b></div></div><button type="button" className="cg-secondary" onClick={() => setEditingProfile(true)}>Complete your career profile <ArrowRight size={14} /></button></section>)}
        {tab === 'Upskilling' && <SkillPlans skills={dashboard?.skills || []} api={api} onChanged={load} setError={setError} setMessage={setMessage} />}
        {tab === 'Guidance' && <Guidance requests={dashboard?.guidance_requests || []} api={api} onChanged={load} setError={setError} setMessage={setMessage} />}
        {tab === 'Opportunities' && <OpportunityBoard items={dashboard?.upcoming_opportunities || []} api={api} onChanged={load} setError={setError} setMessage={setMessage} />}
      </motion.div></AnimatePresence>}
    </section>
  );
}

export function CareerGrowthManagement({ api, setMessage, setError }) {
  const [data, setData] = useState(null);
  const [mentors, setMentors] = useState([]);
  const [tab, setTab] = useState('Profiles');
  const [search, setSearch] = useState('');
  const [profileFilters, setProfileFilters] = useState({ domain: '', goal: '', location: '', skill: '', career_status: '' });
  const [announcement, setAnnouncement] = useState({ title: '', message: '', link: '' });
  const [busy, setBusy] = useState(false);
  async function load() {
    try {
      const params = new URLSearchParams({ search, ...profileFilters });
      const [management, mentorOptions] = await Promise.all([
        api(`/admin/career-growth?${params}`),
        api('/admin/career-guidance/mentors'),
      ]);
      setData(management);
      setMentors(mentorOptions);
    } catch (error) { setError(error.message); }
  }
  useEffect(() => { load(); }, []);
  async function moderateOpportunity(item, status) {
    try { await api(`/admin/career-growth/opportunities/${item.id}/status`, { method: 'PATCH', body: JSON.stringify({ status, note: '' }) }); setMessage(`Opportunity ${status.toLowerCase()}.`); await load(); }
    catch (error) { setError(error.message); }
  }
  async function assignMentor(request, mentorId) {
    if (!mentorId) return;
    try { await api(`/admin/career-guidance/${request.id}/assign`, { method: 'POST', body: JSON.stringify({ mentor_user_id: Number(mentorId), note: '' }) }); setMessage('Mentor assigned.'); await load(); }
    catch (error) { setError(error.message); }
  }
  async function updateGuidance(request, status) {
    try { await api(`/admin/career-guidance/${request.id}/status`, { method: 'PATCH', body: JSON.stringify({ status, meeting_notes: request.meeting_notes || '', note: '' }) }); setMessage(`Guidance request marked ${status.toLowerCase()}.`); await load(); }
    catch (error) { setError(error.message); }
  }
  async function resolveReport(report, status) {
    try { await api(`/admin/career-growth/reports/${report.id}`, { method: 'PATCH', body: JSON.stringify({ status, note: '' }) }); setMessage('Report reviewed.'); await load(); }
    catch (error) { setError(error.message); }
  }
  async function publishAnnouncement(event) {
    event.preventDefault();
    setBusy(true);
    try { await api('/admin/career-growth/announcements', { method: 'POST', body: JSON.stringify(announcement) }); setAnnouncement({ title: '', message: '', link: '' }); setMessage('Career announcement sent to Alumni.'); await load(); }
    catch (error) { setError(error.message); }
    finally { setBusy(false); }
  }
  const tabs = ['Profiles', 'Guidance', 'Opportunities', 'Reports', 'Announcements'];
  return (
    <section className="cg-workspace cg-management">
      <header className="cg-heading"><div><span className="cg-kicker"><BriefcaseBusiness size={13} /> ADMIN & CORE TEAM</span><h2>Career growth management.</h2><p>Support private guidance, review submitted opportunities, and share official updates.</p></div></header>
      <div className="cg-management-stats">{Object.entries(data?.stats || {}).map(([key, value]) => <div key={key}><small>{key.replaceAll('_', ' ')}</small><b>{value}</b></div>)}</div>
      <nav className="cg-tabs" aria-label="Career management sections">{tabs.map(item => <button key={item} type="button" className={tab === item ? 'active' : ''} onClick={() => setTab(item)}>{item}</button>)}</nav>
      {tab === 'Profiles' && <section className="cg-panel"><form className="cg-manager-filter-form" onSubmit={event => { event.preventDefault(); load(); }}><Field label="Name, batch, company" value={search} onChange={setSearch} placeholder="Search career profiles" /><Field label="Domain" value={profileFilters.domain} onChange={next => setProfileFilters({ ...profileFilters, domain: next })} /><Field label="Career goal" value={profileFilters.goal} onChange={next => setProfileFilters({ ...profileFilters, goal: next })} placeholder="Exact goal" /><Field label="Location" value={profileFilters.location} onChange={next => setProfileFilters({ ...profileFilters, location: next })} /><Field label="Skill" value={profileFilters.skill} onChange={next => setProfileFilters({ ...profileFilters, skill: next })} /><Field label="Career status" value={profileFilters.career_status} onChange={next => setProfileFilters({ ...profileFilters, career_status: next })} /><button className="cg-secondary"><Search size={14} /> Search profiles</button></form><div className="cg-management-list">{data?.profiles?.map(item => <article className="cg-manager-profile" key={item.alumni_id}><div><b>{item.full_name}</b><small>{item.batch} · {item.department} · {item.career_status || 'Status not added'}</small><p>{item.career_profile?.current_domain || 'Domain not added'} → {item.career_profile?.target_domain || 'No target domain'}</p><small>Visibility: {item.career_profile?.profile_visibility} · Completion: {item.profile_completion_percentage}% · {item.readiness_status}</small></div><div className="cg-manager-tags">{item.career_profile?.career_goals?.slice(0, 2).map(goal => <span key={goal}>{goal}</span>)}</div></article>)}{!data?.profiles?.length && <div className="cg-empty">No career profiles match this search.</div>}</div></section>}
      {tab === 'Guidance' && <section className="cg-panel"><span className="cg-kicker"><HeartHandshake size={13} /> PRIVATE REQUESTS</span><div className="cg-management-list">{data?.guidance_requests?.map(request => <article className="cg-manager-request" key={request.id}><div><b>{request.requester_name} · {request.guidance_type}</b><small>{request.preferred_mentor_domain} · {request.status}{request.mentor_name ? ` · Mentor: ${request.mentor_name}` : ''}</small><p>{request.problem_description}</p>{request.meeting_notes && <details><summary>Meeting notes</summary><p>{request.meeting_notes}</p></details>}</div><div className="cg-manager-actions">{!['Completed', 'Rejected'].includes(request.status) && <><select value="" onChange={event => assignMentor(request, event.target.value)}><option value="">Assign mentor…</option>{mentors.filter(mentor => mentor.id !== request.requester_id).map(mentor => <option key={mentor.id} value={mentor.id}>{mentor.name} · {mentor.role}</option>)}</select><button type="button" onClick={() => updateGuidance(request, 'Under Review')}>Review</button><button type="button" onClick={() => updateGuidance(request, 'Completed')}>Complete</button><button type="button" onClick={() => updateGuidance(request, 'Rejected')}>Reject</button></>}</div></article>)}{!data?.guidance_requests?.length && <div className="cg-empty">No guidance requests have been submitted.</div>}</div></section>}
      {tab === 'Opportunities' && <section className="cg-panel"><span className="cg-kicker"><BriefcaseBusiness size={13} /> OPPORTUNITY APPROVAL</span><div className="cg-management-list">{data?.opportunities?.map(item => <article className="cg-manager-request" key={item.id}><div><b>{item.title} · {item.company_organization}</b><small>{item.opportunity_type} · {item.status} · by {item.published_by}</small><p>{item.description}</p>{item.required_skills?.length > 0 && <small>Skills: {item.required_skills.join(', ')}</small>}</div><div className="cg-manager-actions">{item.status !== 'Published' && <button type="button" onClick={() => moderateOpportunity(item, 'Published')}>Publish</button>}{item.status !== 'Rejected' && <button type="button" onClick={() => moderateOpportunity(item, 'Rejected')}>Reject</button>}{item.status === 'Published' && <button type="button" onClick={() => moderateOpportunity(item, 'Closed')}>Close</button>}</div></article>)}{!data?.opportunities?.length && <div className="cg-empty">No opportunities to review.</div>}</div></section>}
      {tab === 'Reports' && <section className="cg-panel"><span className="cg-kicker"><Search size={13} /> OPPORTUNITY REPORTS</span><div className="cg-management-list">{data?.reports?.map(report => <article className="cg-manager-request" key={report.id}><div><b>{report.opportunity_title} · {report.reason}</b><small>Reported by {report.reporter_name} · {report.status}</small><p>{report.details || 'No additional details.'}</p></div><div className="cg-manager-actions">{report.status === 'Pending' && <><button type="button" onClick={() => resolveReport(report, 'Resolved')}>Resolve</button><button type="button" onClick={() => resolveReport(report, 'Dismissed')}>Dismiss</button></>}</div></article>)}{!data?.reports?.length && <div className="cg-empty">No reports received.</div>}</div></section>}
      {tab === 'Announcements' && <form className="cg-panel cg-form" onSubmit={publishAnnouncement}><span className="cg-kicker"><Send size={13} /> OFFICIAL UPDATES</span><h3>Publish a career announcement.</h3><p className="cg-muted">The announcement and an in-app notification will be stored for Alumni.</p><div className="cg-field-grid"><Field label="Title" required value={announcement.title} onChange={next => setAnnouncement({ ...announcement, title: next })} /><Field label="Optional HTTPS link" type="url" value={announcement.link} onChange={next => setAnnouncement({ ...announcement, link: next })} /><TextArea label="Announcement" required value={announcement.message} onChange={next => setAnnouncement({ ...announcement, message: next })} rows={5} /></div><button className="cg-primary" disabled={busy}>{busy ? 'Publishing…' : 'Publish announcement'} <Send size={14} /></button></form>}
    </section>
  );
}

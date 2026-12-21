import React, { useEffect, useMemo, useState } from 'react';
import { safeExternalUrl } from '../utils/safeUrl';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import {
  ArrowDown,
  ArrowRight,
  ArrowUpRight,
  Award,
  BriefcaseBusiness,
  Building2,
  CalendarDays,
  Check,
  CheckCircle2,
  Clock3,
  Download,
  Github,
  GraduationCap,
  HeartHandshake,
  Link as LinkIcon,
  MapPin,
  Pencil,
  Plus,
  Shield,
  Sparkles,
  Trash2,
  Upload,
  UsersRound,
  X,
} from 'lucide-react';
import { API } from '../api';

const emptyPersonal = {
  full_name: '',
  batch: '',
  department: '',
  passing_year: '',
  phone: '',
  personal_email: '',
  current_city: '',
  linkedin_profile: '',
  career_status: 'Other',
  other_ngo_volunteering: '',
  extracurricular_activities: '',
  event_emcee: '',
  volunteering_management: '',
  other_programs: '',
  community_contributions: '',
  profile_visibility: 'Private Profile',
};

const emptyProfessional = {
  current_company: '',
  designation: '',
  industry: '',
  years_experience: '',
  professional_skills: [],
  work_location: '',
  previous_company: '',
  previous_job_role: '',
  career_summary: '',
  github_profile: '',
  portfolio_website: '',
  certifications: '',
  professional_achievements: '',
};

const eventTypes = [
  'Graduation',
  'First Job',
  'Internship',
  'Career Change',
  'Promotion',
  'Higher Studies',
  'Certification',
  'Business Launch',
  'Major Achievement',
];

const emptyEvent = {
  event_type: 'Graduation',
  title: '',
  organization: '',
  description: '',
  event_date: '',
  visibility: 'Private',
};

const personalFields = [
  ['full_name', 'Full name', 'text'],
  ['batch', 'Batch', 'text'],
  ['department', 'Department', 'text'],
  ['passing_year', 'Year of passing', 'number'],
  ['phone', 'Phone number', 'tel'],
  ['personal_email', 'Personal email', 'email'],
  ['current_city', 'Current city / location', 'text'],
];

const activityFields = [
  ['other_ngo_volunteering', 'Other NGO volunteering'],
  ['extracurricular_activities', 'Extracurricular activities'],
  ['event_emcee', 'Event emcee experience'],
  ['volunteering_management', 'Volunteering management'],
  ['other_programs', 'Participation in other programs'],
  ['community_contributions', 'Other community contributions'],
];

const careerFields = [
  ['current_company', 'Current company / organization'],
  ['designation', 'Designation / job role'],
  ['industry', 'Industry / domain'],
  ['years_experience', 'Years of experience'],
  ['previous_company', 'Previous company'],
  ['previous_job_role', 'Previous job role'],
];

function getToken() {
  return window.localStorage.getItem('maatram_access_token') || '';
}

function CareerHero({ profile, reducedMotion, onEdit, imageUrl }) {
  const completion = profile?.profile_completion || { percentage: 0 };
  const professional = profile?.professional || emptyProfessional;
  const skills = professional.professional_skills || [];

  return (
    <section className="career-hero">
      <div className="career-hero-glow career-glow-a" />
      <div className="career-hero-glow career-glow-b" />
      <div className="career-identity">
        <div className="career-avatar-stage">
          <div className="career-avatar-orbit orbit-outer" />
          <div className="career-avatar-orbit orbit-inner" />
          <motion.div
            className="career-avatar"
            animate={reducedMotion ? undefined : { y: [0, -6, 0], rotate: [-2, 1, -2] }}
            transition={{ duration: 5.5, repeat: Infinity, ease: 'easeInOut' }}
          >
            {imageUrl ? <img src={imageUrl} alt={`${profile.full_name} profile`} /> : <span>{profile?.full_name?.trim()?.[0]?.toUpperCase() || 'A'}</span>}
          </motion.div>
          <span className="career-avatar-spark"><Sparkles size={15} /></span>
        </div>
        <div className="career-name-block">
          <span className="career-eyebrow"><UsersRound size={14} /> YOUR ALUMNI STORY</span>
          <h2>{profile?.full_name || 'Your Alumni Profile'}</h2>
          <p>{[profile?.designation || professional.designation, professional.current_company].filter(Boolean).join(' · ') || 'Add your career chapter to introduce yourself to the community.'}</p>
          <div className="career-meta">
            {profile?.department && <span><GraduationCap size={14} /> {profile.department}</span>}
            {profile?.batch && <span><CalendarDays size={13} /> {profile.batch}</span>}
            {profile?.current_city && <span><MapPin size={13} /> {profile.current_city}</span>}
          </div>
          {!!profile?.volunteer_badges?.length && <div className="career-volunteer-badges">{profile.volunteer_badges.map(badge => <span key={badge.badge_type}><Award size={13} />{badge.badge_type}</span>)}</div>}
          <button type="button" className="career-edit-button" onClick={onEdit}><Pencil size={14} /> Edit profile <ArrowUpRight size={14} /></button>
        </div>
      </div>
      <div className="career-hero-side">
        <div className="career-completion-orb" style={{ '--career-progress': `${completion.percentage || 0}%` }}>
          <div><strong>{completion.percentage || 0}<small>%</small></strong><span>PROFILE COMPLETE</span></div>
        </div>
        {completion.is_complete ? (
          <span className="career-complete-badge"><CheckCircle2 size={15} /> Profile complete</span>
        ) : (
          <span className="career-completion-message">{completion.message}</span>
        )}
        {skills.length > 0 && (
          <div className="career-floating-skills" aria-label="Professional skills">
            {skills.slice(0, 5).map((skill, index) => (
              <motion.span
                key={skill}
                animate={reducedMotion ? undefined : { y: [0, index % 2 ? -4 : 4, 0] }}
                transition={{ duration: 4 + index, repeat: Infinity, ease: 'easeInOut' }}
              >{skill}</motion.span>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}

function CompletionPanel({ completion, onComplete, reducedMotion }) {
  return (
    <section className="career-completion-panel">
      <div className="career-panel-heading">
        <div><span className="career-eyebrow"><Sparkles size={14} /> YOUR PROFILE PROGRESS</span><h3>Make your experience easy to discover.</h3></div>
        {!completion.is_complete && <button type="button" className="career-light-button" onClick={onComplete}>Complete your profile <ArrowRight size={15} /></button>}
      </div>
      <div className="career-progress-categories">
        {completion.categories.map((category, index) => (
          <div className="career-progress-category" key={category.section}>
            <div><span>{category.section}</span><b>{category.percentage}% <small>of {category.weight}%</small></b></div>
            <div className="career-progress-track" role="progressbar" aria-label={`${category.section} completion`} aria-valuemin="0" aria-valuemax={category.weight} aria-valuenow={category.percentage}>
              <motion.i initial={{ width: 0 }} animate={{ width: `${category.percentage / category.weight * 100}%` }} transition={{ duration: reducedMotion ? 0 : 0.8, ease: 'easeOut', delay: index * 0.08 }} />
            </div>
          </div>
        ))}
      </div>
      {completion.missing_details.length > 0 ? (
        <div className="career-missing">
          <b><ArrowDown size={14} /> Still to add</b>
          <div>{completion.missing_details.slice(0, 8).map(item => <span key={item}>{item}</span>)}
            {completion.missing_details.length > 8 && <span>+{completion.missing_details.length - 8} more</span>}
          </div>
        </div>
      ) : (
        <div className="career-all-complete"><Award size={17} /> Your profile is complete — thank you for sharing your journey.</div>
      )}
    </section>
  );
}

function PersonalForm({ value, setValue, onSubmit, saving, photoBusy, onPhotoUpload, onEditProfessional }) {
  return (
    <form className="career-form" onSubmit={onSubmit}>
      <div className="career-form-intro"><span className="career-eyebrow"><UsersRound size={14} /> PERSONAL PROFILE</span><h3>Your story, your way.</h3><p>Your phone number and personal email are kept private and never appear in the alumni directory.</p></div>
      <div className="career-photo-upload">
        <label className="career-photo-control"><Upload size={15} /> {photoBusy ? 'Uploading photo…' : 'Update profile photo'}<input type="file" accept="image/png,image/jpeg,image/webp,.png,.jpg,.jpeg,.webp" onChange={onPhotoUpload} disabled={photoBusy} /></label>
        <small>PNG, JPG or WebP · 5 MB maximum</small>
      </div>
      <div className="career-form-grid">
        {personalFields.filter(([key]) => !['phone', 'personal_email'].includes(key)).map(([key, label, type]) => (
          <label className="career-field" key={key}><span>{label}{['full_name', 'batch', 'department'].includes(key) && <i> *</i>}</span>
            <input
              type={type}
              required={['full_name', 'batch', 'department'].includes(key)}
              min={type === 'number' ? 1900 : undefined}
              max={type === 'number' ? 2100 : undefined}
              value={value[key] ?? ''}
              onChange={event => setValue(current => ({ ...current, [key]: event.target.value }))}
            />
          </label>
        ))}
        <label className="career-field"><span>Career status <i>*</i></span>
          <select required value={value.career_status || 'Other'} onChange={event => setValue(current => ({ ...current, career_status: event.target.value }))}>
            {['Working', 'Higher Studies', 'Business', 'Preparing for Opportunities', 'Seeking Job', 'Other'].map(option => <option key={option}>{option}</option>)}
          </select>
        </label>
        <label className="career-field"><span>LinkedIn profile</span><input type="url" placeholder="https://www.linkedin.com/in/…" value={value.linkedin_profile || ''} onChange={event => setValue(current => ({ ...current, linkedin_profile: event.target.value }))} /></label>
        {personalFields.filter(([key]) => ['phone', 'personal_email'].includes(key)).map(([key, label, type]) => (
          <label className="career-field" key={`private-${key}`}><span>{label} <small>Private</small></span><input type={type} value={value[key] || ''} onChange={event => setValue(current => ({ ...current, [key]: event.target.value }))} /></label>
        ))}
        <label className="career-field"><span>Profile visibility</span>
          <select value={value.profile_visibility || 'Private Profile'} onChange={event => setValue(current => ({ ...current, profile_visibility: event.target.value }))}>
            <option>Public to Alumni Community</option><option>Admin and Core Team Only</option><option>Private Profile</option>
          </select>
        </label>
      </div>
      <div className="career-privacy-note"><Shield size={16} /><span><b>Contact details stay private.</b> Only you can view phone and personal email. The community directory shows professional details only when you choose Public.</span></div>
      <div className="career-activity-fields">
        <h4>Activities & community contribution</h4>
        <div className="career-form-grid">
          {activityFields.map(([key, label]) => (
            <label className="career-field career-field-wide" key={key}><span>{label}</span><textarea rows="2" maxLength="5000" value={value[key] || ''} onChange={event => setValue(current => ({ ...current, [key]: event.target.value }))} /></label>
          ))}
        </div>
      </div>
      <div className="career-form-actions"><button className="career-submit" disabled={saving}>{saving ? 'Saving profile…' : 'Save personal profile'} <ArrowRight size={15} /></button><button type="button" className="career-link-button" onClick={onEditProfessional}>Continue to professional profile <ArrowRight size={14} /></button></div>
    </form>
  );
}

function ProfessionalForm({ value, setValue, onSubmit, saving, resumeBusy, onResumeUpload, onDownloadResume }) {
  function updateSkills(raw) {
    setValue(current => ({ ...current, professional_skills: raw.split(',').map(skill => skill.trim()).filter(Boolean) }));
  }

  return (
    <form className="career-form" onSubmit={onSubmit}>
      <div className="career-form-intro"><span className="career-eyebrow"><BriefcaseBusiness size={14} /> PROFESSIONAL PROFILE</span><h3>Bring your career into view.</h3><p>Share the work, skills and milestones you want your fellow alumni to know about.</p></div>
      <div className="career-form-grid">
        {careerFields.map(([key, label]) => (
          <label className="career-field" key={key}><span>{label}</span><input type={key === 'years_experience' ? 'number' : 'text'} min={key === 'years_experience' ? '0' : undefined} max={key === 'years_experience' ? '80' : undefined} step={key === 'years_experience' ? '0.5' : undefined} value={value[key] ?? ''} onChange={event => setValue(current => ({ ...current, [key]: event.target.value }))} /></label>
        ))}
        <label className="career-field"><span>Work location</span><select value={value.work_location || ''} onChange={event => setValue(current => ({ ...current, work_location: event.target.value }))}><option value="">Select location</option><option>Remote</option><option>On-site</option><option>Hybrid</option></select></label>
        <label className="career-field"><span>Professional skills <small>Separate with commas</small></span><input value={(value.professional_skills || []).join(', ')} onChange={event => updateSkills(event.target.value)} placeholder="e.g. Product design, Python, mentoring" /></label>
        <label className="career-field"><span>GitHub profile</span><input type="url" placeholder="https://github.com/…" value={value.github_profile || ''} onChange={event => setValue(current => ({ ...current, github_profile: event.target.value }))} /></label>
        <label className="career-field"><span>Portfolio website</span><input type="url" placeholder="https://…" value={value.portfolio_website || ''} onChange={event => setValue(current => ({ ...current, portfolio_website: event.target.value }))} /></label>
        {[
          ['career_summary', 'Career summary'],
          ['certifications', 'Certifications'],
          ['professional_achievements', 'Professional achievements'],
        ].map(([key, label]) => <label className="career-field career-field-wide" key={key}><span>{label}</span><textarea rows="3" maxLength="5000" value={value[key] || ''} onChange={event => setValue(current => ({ ...current, [key]: event.target.value }))} /></label>)}
      </div>
      <div className="career-resume-control">
        <div><span className="career-resume-icon"><Download size={18} /></span><div><b>{value.resume_filename || (value.has_resume ? 'Resume on file' : 'Resume')}</b><small>PDF, DOC or DOCX · 5 MB maximum</small></div></div>
        <label className="career-photo-control"><Upload size={15} /> {resumeBusy ? 'Uploading…' : 'Upload / replace resume'}<input type="file" accept=".pdf,.doc,.docx,application/pdf,application/msword,application/vnd.openxmlformats-officedocument.wordprocessingml.document" onChange={onResumeUpload} disabled={resumeBusy} /></label>
        {value.has_resume && <button type="button" className="career-icon-action" onClick={onDownloadResume} aria-label="Download your resume"><Download size={16} /></button>}
      </div>
      <div className="career-form-actions"><button className="career-submit" disabled={saving}>{saving ? 'Saving career profile…' : 'Save professional profile'} <ArrowRight size={15} /></button></div>
    </form>
  );
}

function TimelineForm({ event, setEvent, onSubmit, onCancel, saving }) {
  return (
    <form className="career-timeline-form" onSubmit={onSubmit}>
      <h4>{event.id ? 'Edit timeline event' : 'Add a career milestone'}</h4>
      <div className="career-form-grid">
        <label className="career-field"><span>Event type</span><select value={event.event_type} onChange={e => setEvent(current => ({ ...current, event_type: e.target.value }))}>{eventTypes.map(type => <option key={type}>{type}</option>)}</select></label>
        <label className="career-field"><span>Date</span><input type="date" required value={event.event_date} onChange={e => setEvent(current => ({ ...current, event_date: e.target.value }))} /></label>
        <label className="career-field"><span>Title</span><input required maxLength="180" value={event.title} onChange={e => setEvent(current => ({ ...current, title: e.target.value }))} placeholder="e.g. Joined as Senior Designer" /></label>
        <label className="career-field"><span>Company / institution</span><input maxLength="200" value={event.organization} onChange={e => setEvent(current => ({ ...current, organization: e.target.value }))} /></label>
        <label className="career-field career-field-wide"><span>What happened?</span><textarea rows="2" maxLength="3000" value={event.description} onChange={e => setEvent(current => ({ ...current, description: e.target.value }))} /></label>
        <label className="career-field"><span>Visibility</span><select value={event.visibility} onChange={e => setEvent(current => ({ ...current, visibility: e.target.value }))}><option>Private</option><option>Public</option></select></label>
      </div>
      <div className="career-form-actions"><button className="career-submit" disabled={saving}>{saving ? 'Saving…' : event.id ? 'Save changes' : 'Add milestone'} <Check size={15} /></button><button type="button" className="career-link-button" onClick={onCancel}>Cancel</button></div>
    </form>
  );
}

function TimelinePanel({ events, onEdit, onDelete, onAdd }) {
  return (
    <section className="career-timeline">
      <div className="career-section-title"><div><span className="career-eyebrow"><Clock3 size={14} /> YOUR CAREER JOURNEY</span><h3>Milestones that made you.</h3><p>Build a timeline from graduation through your next big chapter.</p></div><button className="career-submit" onClick={onAdd}><Plus size={15} /> Add timeline event</button></div>
      {events.length ? (
        <div className="career-timeline-list">
          {events.map((event, index) => (
            <motion.article className="career-timeline-event" key={event.id} initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: Math.min(index * 0.04, 0.3) }}>
              <span className="career-timeline-node">{event.event_type === 'Graduation' ? <GraduationCap size={16} /> : event.event_type === 'First Job' || event.event_type === 'Promotion' ? <BriefcaseBusiness size={15} /> : <Award size={15} />}</span>
              <div className="career-timeline-date">{new Date(`${event.event_date}T00:00:00`).toLocaleDateString(undefined, { year: 'numeric', month: 'short' })}</div>
              <div className="career-timeline-copy"><span className="career-event-type">{event.event_type} <i className={event.visibility.toLowerCase()}>{event.visibility}</i></span><h4>{event.title}</h4>{event.organization && <b>{event.organization}</b>}{event.description && <p>{event.description}</p>}</div>
              <div className="career-timeline-actions"><button type="button" aria-label={`Edit ${event.title}`} onClick={() => onEdit(event)}><Pencil size={14} /></button><button type="button" aria-label={`Delete ${event.title}`} onClick={() => onDelete(event)}><Trash2 size={14} /></button></div>
            </motion.article>
          ))}
        </div>
      ) : (
        <div className="career-timeline-empty"><CalendarDays size={25} /><b>Your career story starts with a milestone.</b><span>Add graduation, a first role, certification or another moment worth remembering.</span><button className="career-light-button" onClick={onAdd}>Add your first milestone <ArrowRight size={14} /></button></div>
      )}
    </section>
  );
}

export function AlumniCareerDashboard({ api, user, setUser, setMessage, setError, initialSection = 'overview' }) {
  const reducedMotion = useReducedMotion();
  const [profile, setProfile] = useState(null);
  const [personal, setPersonal] = useState(emptyPersonal);
  const [professional, setProfessional] = useState(emptyProfessional);
  const [events, setEvents] = useState([]);
  const [section, setSection] = useState(initialSection);
  const [saving, setSaving] = useState(false);
  const [photoBusy, setPhotoBusy] = useState(false);
  const [resumeBusy, setResumeBusy] = useState(false);
  const [timelineEvent, setTimelineEvent] = useState(emptyEvent);
  const [timelineFormOpen, setTimelineFormOpen] = useState(false);
  const [timelineSaving, setTimelineSaving] = useState(false);
  const [photoUrl, setPhotoUrl] = useState('');

  useEffect(() => { setSection(initialSection); }, [initialSection]);

  async function load() {
    const [savedProfile, savedEvents] = await Promise.all([
      api('/alumni/profile/me'),
      api('/alumni/timeline/me'),
    ]);
    setProfile(savedProfile);
    setPersonal({ ...emptyPersonal, ...savedProfile, passing_year: savedProfile.passing_year || '' });
    setProfessional({ ...emptyProfessional, ...(savedProfile.professional || {}) });
    setEvents(savedEvents);
  }

  useEffect(() => {
    let active = true;
    Promise.all([api('/alumni/profile/me'), api('/alumni/timeline/me')])
      .then(([savedProfile, savedEvents]) => {
        if (!active) return;
        setProfile(savedProfile);
        setPersonal({ ...emptyPersonal, ...savedProfile, passing_year: savedProfile.passing_year || '' });
        setProfessional({ ...emptyProfessional, ...(savedProfile.professional || {}) });
        setEvents(savedEvents);
      })
      .catch(error => { if (active) setError(error.message); });
    return () => { active = false; };
  }, [api, setError]);

  useEffect(() => {
    let active = true;
    let objectUrl = '';
    if (!profile?.profile_photo_url) {
      setPhotoUrl('');
      return undefined;
    }
    fetch(API + profile.profile_photo_url, { headers: { Authorization: `Bearer ${getToken()}` } })
      .then(response => {
        if (!response.ok) throw new Error('Unable to load your profile photo');
        return response.blob();
      })
      .then(blob => {
        if (!active) return;
        objectUrl = URL.createObjectURL(blob);
        setPhotoUrl(objectUrl);
      })
      .catch(error => setError(error.message));
    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [profile?.profile_photo_url, setError]);

  async function savePersonal(event) {
    event.preventDefault();
    setSaving(true);
    try {
      const response = await api('/alumni/profile/me', {
        method: 'PUT',
        body: JSON.stringify({ ...personal, passing_year: personal.passing_year ? Number(personal.passing_year) : null }),
      });
      setProfile(current => ({ ...current, ...response.profile }));
      setPersonal(current => ({ ...current, ...response.profile }));
      if (setUser) setUser(current => ({ ...current, display_name: response.profile.full_name }));
      setMessage(response.profile.profile_completion.message);
    } catch (error) {
      setError(error.message);
    } finally {
      setSaving(false);
    }
  }

  async function saveProfessional(event) {
    event.preventDefault();
    setSaving(true);
    try {
      const response = await api('/alumni/profile/professional', {
        method: 'PUT',
        body: JSON.stringify({
          ...professional,
          years_experience: professional.years_experience === '' ? null : Number(professional.years_experience),
        }),
      });
      setProfile(current => ({
        ...current,
        professional: response.professional,
        profile_completion: response.profile_completion,
      }));
      setProfessional(current => ({ ...current, ...response.professional }));
      setMessage(response.profile_completion.message);
    } catch (error) {
      setError(error.message);
    } finally {
      setSaving(false);
    }
  }

  async function uploadFile(file, path, setBusy, responseKey) {
    if (!file) return;
    setBusy(true);
    try {
      const formData = new FormData();
      formData.append('file', file);
      const response = await api(path, { method: 'POST', body: formData });
      if (response.profile) {
        setProfile(current => ({ ...current, ...response.profile }));
        setPersonal(current => ({ ...current, ...response.profile }));
        if (setUser) setUser(current => ({ ...current, display_name: response.profile.full_name }));
      } else {
        setProfessional(current => ({ ...current, ...response.professional }));
        setProfile(current => ({
          ...current,
          professional: response.professional,
          profile_completion: response.profile_completion,
        }));
      }
      setMessage(responseKey === 'profile_photo_url' ? 'Profile photo updated.' : 'Resume uploaded securely.');
    } catch (error) {
      setError(error.message);
    } finally {
      setBusy(false);
    }
  }

  async function downloadResume() {
    const url = profile?.professional?.resume_url;
    if (!url) return;
    try {
      const response = await fetch(API + url, { headers: { Authorization: `Bearer ${getToken()}` } });
      if (!response.ok) throw new Error('Unable to download your resume');
      const blob = await response.blob();
      const objectUrl = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = objectUrl;
      link.download = profile.professional.resume_filename || 'resume';
      link.click();
      URL.revokeObjectURL(objectUrl);
    } catch (error) {
      setError(error.message);
    }
  }

  async function saveTimeline(event) {
    event.preventDefault();
    setTimelineSaving(true);
    try {
      const endpoint = timelineEvent.id ? `/alumni/timeline/${timelineEvent.id}` : '/alumni/timeline';
      const response = await api(endpoint, {
        method: timelineEvent.id ? 'PUT' : 'POST',
        body: JSON.stringify(timelineEvent),
      });
      setEvents(current => {
        const next = timelineEvent.id ? current.map(item => item.id === response.id ? response : item) : [...current, response];
        return next.sort((a, b) => a.event_date.localeCompare(b.event_date));
      });
      setTimelineEvent(emptyEvent);
      setTimelineFormOpen(false);
      setMessage(timelineEvent.id ? 'Timeline milestone updated.' : 'Timeline milestone added.');
    } catch (error) {
      setError(error.message);
    } finally {
      setTimelineSaving(false);
    }
  }

  async function deleteTimeline(event) {
    if (!window.confirm(`Delete "${event.title}" from your timeline?`)) return;
    try {
      await api(`/alumni/timeline/${event.id}`, { method: 'DELETE' });
      setEvents(current => current.filter(item => item.id !== event.id));
      setMessage('Timeline milestone deleted.');
    } catch (error) {
      setError(error.message);
    }
  }

  const orderedEvents = useMemo(() => [...events].sort((a, b) => a.event_date.localeCompare(b.event_date)), [events]);
  const loaded = profile !== null;
  const completion = profile?.profile_completion || { percentage: 0, categories: [], missing_details: [], is_complete: false, message: '' };
  const sections = [
    { key: 'overview', label: 'Overview', icon: Sparkles },
    { key: 'personal', label: 'Personal profile', icon: UsersRound },
    { key: 'professional', label: 'Professional career', icon: BriefcaseBusiness },
    { key: 'timeline', label: 'Career timeline', icon: Clock3 },
  ];

  return (
    <div className="career-dashboard">
      {!loaded ? <div className="career-loading"><Sparkles size={18} /> Loading your saved profile…</div> : (
        <>
          <CareerHero profile={profile} reducedMotion={reducedMotion} imageUrl={photoUrl} onEdit={() => setSection('personal')} />
          <div className="career-section-nav" role="tablist" aria-label="Alumni profile sections">
            {sections.map(item => {
              const Icon = item.icon;
              return <button type="button" role="tab" aria-selected={section === item.key} className={section === item.key ? 'active' : ''} key={item.key} onClick={() => setSection(item.key)}><Icon size={15} /> {item.label}</button>;
            })}
          </div>
          <AnimatePresence mode="wait">
            {section === 'overview' && (
              <motion.div className="career-overview" key="overview" initial={reducedMotion ? false : { opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -5 }}>
                <CompletionPanel completion={completion} onComplete={() => setSection(completion.missing_details.some(item => personalFields.some(([key, label]) => label === item) || item === 'LinkedIn profile') ? 'personal' : 'professional')} reducedMotion={reducedMotion} />
                <div className="career-overview-grid">
                  <section className="career-snapshot">
                    <span className="career-eyebrow"><Building2 size={14} /> PROFESSIONAL SNAPSHOT</span>
                    <h3>{profile.professional?.current_company || 'Your next role starts here.'}</h3>
                    <p>{[profile.professional?.designation, profile.professional?.industry].filter(Boolean).join(' · ') || 'Add your company, role and area of expertise.'}</p>
                    <div className="career-snapshot-facts">
                      <span><BriefcaseBusiness size={14} /> {profile.professional?.years_experience ? `${profile.professional.years_experience} years’ experience` : 'Experience not added'}</span>
                      <span><MapPin size={14} /> {profile.professional?.work_location || 'Work location not added'}</span>
                    </div>
                    <button className="career-link-button" onClick={() => setSection('professional')}>Edit career details <ArrowRight size={14} /></button>
                  </section>
                  <section className="career-links-panel">
                    <span className="career-eyebrow"><LinkIcon size={14} /> CAREER LINKS</span>
                    {[
                      ['LinkedIn', profile.linkedin_profile, <LinkIcon size={15} />],
                      ['GitHub', profile.professional?.github_profile, <Github size={15} />],
                      ['Portfolio', profile.professional?.portfolio_website, <ArrowUpRight size={15} />],
                    ].map(([label, url, icon]) => { const safe = safeExternalUrl(url); return safe ? <a key={label} href={safe} target="_blank" rel="noopener noreferrer">{icon}<span>{label}</span><ArrowUpRight size={13} /></a> : <span className="career-link-empty" key={label}>{icon}<span>{label} · not added</span></span>; })}
                    <button className="career-light-button" onClick={() => setSection('professional')}>Manage career links <ArrowRight size={14} /></button>
                  </section>
                </div>
                <TimelinePanel
                  events={orderedEvents.slice(-3)}
                  onEdit={event => { setTimelineEvent(event); setTimelineFormOpen(true); setSection('timeline'); }}
                  onDelete={deleteTimeline}
                  onAdd={() => { setTimelineEvent(emptyEvent); setTimelineFormOpen(true); setSection('timeline'); }}
                />
              </motion.div>
            )}
            {section === 'personal' && (
              <motion.div key="personal" initial={reducedMotion ? false : { opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -5 }}>
                <PersonalForm
                  value={personal}
                  setValue={setPersonal}
                  onSubmit={savePersonal}
                  saving={saving}
                  photoBusy={photoBusy}
                  onPhotoUpload={event => {
                    const file = event.target.files?.[0];
                    if (file) uploadFile(file, '/alumni/profile/photo', setPhotoBusy, 'profile_photo_url');
                    event.target.value = '';
                  }}
                  onEditProfessional={() => setSection('professional')}
                />
              </motion.div>
            )}
            {section === 'professional' && (
              <motion.div key="professional" initial={reducedMotion ? false : { opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -5 }}>
                <ProfessionalForm
                  value={professional}
                  setValue={setProfessional}
                  onSubmit={saveProfessional}
                  saving={saving}
                  resumeBusy={resumeBusy}
                  onResumeUpload={event => {
                    const file = event.target.files?.[0];
                    if (file) uploadFile(file, '/alumni/profile/resume', setResumeBusy, 'resume_url');
                    event.target.value = '';
                  }}
                  onDownloadResume={downloadResume}
                />
              </motion.div>
            )}
            {section === 'timeline' && (
              <motion.div key="timeline" initial={reducedMotion ? false : { opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -5 }}>
                {timelineFormOpen ? (
                  <section className="career-form"><TimelineForm event={timelineEvent} setEvent={setTimelineEvent} onSubmit={saveTimeline} onCancel={() => { setTimelineFormOpen(false); setTimelineEvent(emptyEvent); }} saving={timelineSaving} /></section>
                ) : (
                  <TimelinePanel
                    events={orderedEvents}
                    onEdit={event => { setTimelineEvent(event); setTimelineFormOpen(true); }}
                    onDelete={deleteTimeline}
                    onAdd={() => { setTimelineEvent(emptyEvent); setTimelineFormOpen(true); }}
                  />
                )}
              </motion.div>
            )}
          </AnimatePresence>
        </>
      )}
    </div>
  );
}

export function AdminAlumniCareerProfiles({ api, setError }) {
  const [search, setSearch] = useState('');
  const [profiles, setProfiles] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    const timer = window.setTimeout(async () => {
      setLoading(true);
      try {
        const result = await api(`/admin/alumni-profiles${search ? `?search=${encodeURIComponent(search)}` : ''}`);
        if (active) setProfiles(result);
      } catch (error) {
        if (active) setError(error.message);
      } finally {
        if (active) setLoading(false);
      }
    }, 180);
    return () => { active = false; window.clearTimeout(timer); };
  }, [api, search, setError]);

  return (
    <section className="career-admin">
      <div className="career-admin-hero"><div><span className="career-eyebrow"><Shield size={14} /> ADMIN ALUMNI DIRECTORY</span><h2>Professional journeys, at a glance.</h2><p>Search career information and identify alumni open to job opportunities. Personal phone and email stay hidden.</p></div><span className="career-admin-mark"><UsersRound size={35} /></span></div>
      <label className="career-admin-search"><BriefcaseBusiness size={16} /><input type="search" value={search} onChange={event => setSearch(event.target.value)} placeholder="Search name, batch, department, location, company or skills" /></label>
      <div className="career-admin-list">
        {profiles.map(profile => (
          <article className="career-admin-person" key={profile.id}>
            <div className="career-admin-avatar">{profile.full_name?.[0] || 'A'}</div>
            <div className="career-admin-person-main"><h3>{profile.full_name}</h3><p>{[profile.department, profile.batch, profile.passing_year].filter(Boolean).join(' · ') || 'Education details not added'}</p><small>{[profile.professional.current_company, profile.professional.designation, profile.professional.industry].filter(Boolean).join(' · ') || 'Professional details not added'}</small><div className="career-admin-skills">{profile.professional.professional_skills.map(skill => <span key={skill}>{skill}</span>)}</div><div className="career-volunteer-badges">{(profile.volunteer_badges || []).map(badge => <span key={badge.badge_type}><Award size={12} />{badge.badge_type}</span>)}</div></div>
            <div className="career-admin-person-side"><span className="career-admin-progress"><i style={{ width: `${profile.profile_completion.percentage}%` }} /></span><b>{profile.profile_completion.percentage}% profile</b>{profile.seeking_opportunities && <span className="career-seeking-badge"><HeartHandshake size={13} /> Seeking opportunities</span>}<small>{profile.profile_visibility}</small></div>
          </article>
        ))}
        {!loading && !profiles.length && <div className="career-admin-empty"><UsersRound size={23} /><b>No alumni profiles found</b><span>Try a different search, or alumni can add details from their career dashboard.</span></div>}
        {loading && <div className="career-admin-empty">Loading alumni profiles…</div>}
      </div>
      <p className="career-admin-privacy"><Shield size={14} /> Personal contact details and resumes are excluded from this directory.</p>
    </section>
  );
}

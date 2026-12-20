import React, { useEffect, useState } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import {
  ArrowDown,
  ArrowRight,
  ArrowUpRight,
  BadgeCheck,
  BriefcaseBusiness,
  Building2,
  CalendarDays,
  Check,
  CheckCircle2,
  GraduationCap,
  HeartHandshake,
  MapPin,
  Mic2,
  Network,
  Search,
  Sparkles,
  UsersRound,
  X,
} from 'lucide-react';

const emptyProfile = {
  full_name: '',
  batch: '',
  department: '',
  passing_year: '',
  phone: '',
  personal_email: '',
  current_city: '',
  linkedin_profile: '',
  career_status: 'Other',
  volunteering_interests: [],
  career_support_interests: [],
};

const benefitIcons = [UsersRound, HeartHandshake, CalendarDays, Mic2, BriefcaseBusiness, GraduationCap, Sparkles];
const highlightIcons = [UsersRound, HeartHandshake, BriefcaseBusiness, Sparkles, GraduationCap];

function BenefitStory({ highlights, reducedMotion }) {
  return (
    <div className="association-story">
      <div className="association-story-copy">
        <span className="association-eyebrow"><Sparkles size={15} /> A COMMUNITY THAT KEEPS GROWING</span>
        <h2>One community.<br /><em>Countless ways to grow.</em></h2>
        <p>Every Maatram story matters. Connect with the people who shaped your journey, and help someone else shape theirs.</p>
        <div className="association-story-actions">
          <a className="association-join-button" href="#association-benefits">Explore the benefits <ArrowDown size={16} /></a>
          <span><BadgeCheck size={17} /> Built around belonging and contribution</span>
        </div>
      </div>
      <div className="association-orbit-scene" aria-label="Alumni, students, mentors and careers connected as one community">
        <div className="association-orbit association-orbit-a" />
        <div className="association-orbit association-orbit-b" />
        <div className="association-orbit association-orbit-c" />
        <motion.div
          className="association-emblem"
          animate={reducedMotion ? undefined : { y: [0, -9, 0], rotateY: [-8, 8, -8], rotateX: [6, 12, 6] }}
          transition={{ duration: 7, repeat: Infinity, ease: 'easeInOut' }}
        >
          <div className="association-emblem-core"><UsersRound size={36} /><span>MAATRAM</span><small>ALUMNI ASSOCIATION</small></div>
        </motion.div>
        {[
          { label: 'Alumni', icon: UsersRound, className: 'node-alumni' },
          { label: 'Students', icon: GraduationCap, className: 'node-students' },
          { label: 'Mentors', icon: HeartHandshake, className: 'node-mentors' },
          { label: 'Careers', icon: BriefcaseBusiness, className: 'node-careers' },
        ].map((node, index) => {
          const Icon = node.icon;
          return (
            <motion.div
              className={`association-node ${node.className}`}
              key={node.label}
              animate={reducedMotion ? undefined : { y: [0, index % 2 ? -7 : 7, 0] }}
              transition={{ duration: 5 + index, repeat: Infinity, ease: 'easeInOut', delay: index * 0.18 }}
            >
              <span><Icon size={16} /></span>{node.label}
            </motion.div>
          );
        })}
        <span className="association-particle particle-a" />
        <span className="association-particle particle-b" />
        <span className="association-particle particle-c" />
        <span className="association-scene-caption">{highlights?.[0] || 'Connected for life'}</span>
      </div>
    </div>
  );
}

function AssociationVideo({ videoUrl, highlights, reducedMotion }) {
  const [videoFile, setVideoFile] = useState(null);
  const [localVideoUrl, setLocalVideoUrl] = useState('');
  const [fileError, setFileError] = useState('');

  useEffect(() => {
    if (!videoFile) {
      setLocalVideoUrl('');
      return undefined;
    }
    const objectUrl = URL.createObjectURL(videoFile);
    setLocalVideoUrl(objectUrl);
    return () => URL.revokeObjectURL(objectUrl);
  }, [videoFile]);

  function selectVideo(event) {
    const file = event.target.files?.[0];
    setFileError('');
    if (!file) return;
    if (!['video/mp4', 'video/webm'].includes(file.type)) {
      setFileError('Choose an MP4 or WebM video file.');
      event.target.value = '';
      return;
    }
    if (file.size > 50 * 1024 * 1024) {
      setFileError('Choose a video smaller than 50 MB for local preview.');
      event.target.value = '';
      return;
    }
    setVideoFile(file);
  }

  const source = localVideoUrl || videoUrl;

  return (
    <section className="association-intro" aria-labelledby="association-intro-title">
      <div className="association-section-heading">
        <span className="association-eyebrow"><Sparkles size={14} /> A ONE-MINUTE INTRODUCTION</span>
        <h2 id="association-intro-title">Why join Maatram Alumni Association?</h2>
        <p>See the many ways a connected alumni community can create lasting opportunity.</p>
      </div>
      {source ? (
        <div className="association-video-shell">
          <video className="association-video" src={source} controls preload="metadata" aria-label="Maatram Alumni Association introduction video">
            Your browser does not support video playback.
          </video>
          {localVideoUrl && <button className="association-video-clear" type="button" onClick={() => setVideoFile(null)}>Clear local preview <X size={14} /></button>}
        </div>
      ) : (
        <div className="association-infographic" aria-label="Animated highlights of the Maatram Alumni Association">
          <div className="infographic-orbit infographic-orbit-one" />
          <div className="infographic-orbit infographic-orbit-two" />
          <motion.div
            className="infographic-sun"
            animate={reducedMotion ? undefined : { scale: [1, 1.035, 1], rotate: [0, 3, 0] }}
            transition={{ duration: 6, repeat: Infinity, ease: 'easeInOut' }}
          ><UsersRound size={34} /><b>MAATRAM</b><small>ALUMNI COMMUNITY</small></motion.div>
          <div className="infographic-highlights">
            {(highlights || []).slice(0, 5).map((text, index) => {
              const Icon = highlightIcons[index];
              return (
                <motion.div
                  className={`infographic-highlight highlight-${index + 1}`}
                  key={text}
                  initial={reducedMotion ? false : { opacity: 0, y: 12 }}
                  whileInView={{ opacity: 1, y: 0 }}
                  viewport={{ once: true, amount: 0.4 }}
                  transition={{ duration: 0.45, delay: reducedMotion ? 0 : index * 0.09 }}
                >
                  <span><Icon size={17} /></span><b>{text}</b>
                </motion.div>
              );
            })}
          </div>
        </div>
      )}
      <div className="association-video-foot">
        <label className="association-upload">
          <input type="file" accept="video/mp4,video/webm" onChange={selectVideo} />
          <span>{source ? 'Preview another video' : 'Preview a video from your device'}</span>
          <ArrowUpRight size={15} />
        </label>
        <p>{videoUrl ? 'A hosted association introduction is configured.' : 'No hosted video is configured. The animated overview is shown instead; a selected file is previewed on this device only.'}</p>
        {fileError && <p className="association-file-error" role="alert">{fileError}</p>}
      </div>
    </section>
  );
}

function ProfileForm({ form, setForm, options, onSubmit, onCancel, busy, isUpdate }) {
  function toggleInterest(field, option) {
    setForm(current => {
      const selected = current[field] || [];
      return {
        ...current,
        [field]: selected.includes(option) ? selected.filter(value => value !== option) : [...selected, option],
      };
    });
  }

  const fields = [
    { key: 'full_name', label: 'Full name', autoComplete: 'name' },
    { key: 'batch', label: 'Batch', placeholder: 'e.g. 2019–2022' },
    { key: 'department', label: 'Department', placeholder: 'e.g. Computer Science' },
    { key: 'passing_year', label: 'Year of passing', type: 'number', min: 1900, max: new Date().getFullYear() + 10 },
    { key: 'phone', label: 'Phone number', type: 'tel', autoComplete: 'tel' },
    { key: 'personal_email', label: 'Personal email', type: 'email', autoComplete: 'email' },
    { key: 'current_city', label: 'Current city', autoComplete: 'address-level2' },
  ];

  return (
    <form className="association-form" onSubmit={onSubmit}>
      <div className="association-form-heading">
        <span className="association-eyebrow"><HeartHandshake size={14} /> YOUR PLACE IN THE COMMUNITY</span>
        <h3>{isUpdate ? 'Update your membership profile' : 'Join the Maatram community'}</h3>
        <p>Share a few details so the association can connect you with the right people and opportunities.</p>
      </div>
      <div className="association-form-grid">
        {fields.map(field => (
          <label className="association-field" key={field.key}>
            <span>{field.label} <i aria-hidden="true">*</i></span>
            <input
              required
              type={field.type || 'text'}
              min={field.min}
              max={field.max}
              autoComplete={field.autoComplete}
              placeholder={field.placeholder || ''}
              value={form[field.key] || ''}
              onChange={event => setForm(current => ({ ...current, [field.key]: event.target.value }))}
            />
          </label>
        ))}
        <label className="association-field">
          <span>LinkedIn profile</span>
          <input type="url" placeholder="https://www.linkedin.com/in/…" value={form.linkedin_profile || ''} onChange={event => setForm(current => ({ ...current, linkedin_profile: event.target.value }))} />
        </label>
        <label className="association-field">
          <span>Current employment / career status <i aria-hidden="true">*</i></span>
          <select required value={form.career_status || 'Other'} onChange={event => setForm(current => ({ ...current, career_status: event.target.value }))}>
            {['Working', 'Higher Studies', 'Business', 'Preparing for Opportunities', 'Seeking Job', 'Other', 'Employed', 'Self-employed', 'Studying', 'Seeking opportunities'].map(option => <option key={option}>{option}</option>)}
          </select>
        </label>
      </div>
      <fieldset className="association-interest-group">
        <legend>How would you like to contribute?</legend>
        <div className="association-interest-options">
          {(options.volunteering_interest_options || []).map(option => (
            <label key={option} className={(form.volunteering_interests || []).includes(option) ? 'selected' : ''}>
              <input type="checkbox" checked={(form.volunteering_interests || []).includes(option)} onChange={() => toggleInterest('volunteering_interests', option)} />
              <Check size={13} /> {option}
            </label>
          ))}
        </div>
      </fieldset>
      <fieldset className="association-interest-group">
        <legend>What career support interests you?</legend>
        <div className="association-interest-options">
          {(options.career_support_interest_options || []).map(option => (
            <label key={option} className={(form.career_support_interests || []).includes(option) ? 'selected' : ''}>
              <input type="checkbox" checked={(form.career_support_interests || []).includes(option)} onChange={() => toggleInterest('career_support_interests', option)} />
              <Check size={13} /> {option}
            </label>
          ))}
        </div>
      </fieldset>
      <div className="association-form-actions">
        <button className="association-submit" type="submit" disabled={busy}>{busy ? 'Saving…' : isUpdate ? 'Save membership profile' : 'Submit membership'} <ArrowRight size={16} /></button>
        <button className="association-cancel" type="button" onClick={onCancel}>Cancel</button>
      </div>
    </form>
  );
}

export function AlumniAssociationMembership({ api, setPage, setError, setMessage }) {
  const reducedMotion = useReducedMotion();
  const [benefits, setBenefits] = useState({ benefits: [], highlights: [], volunteering_interest_options: [], career_support_interest_options: [], intro_video_url: null });
  const [membership, setMembership] = useState(null);
  const [form, setForm] = useState(emptyProfile);
  const [formOpen, setFormOpen] = useState(false);
  const [successOpen, setSuccessOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    Promise.all([api('/alumni/membership/benefits'), api('/alumni/membership/me')])
      .then(([benefitData, membershipData]) => {
        if (!active) return;
        setBenefits(benefitData);
        setMembership(membershipData);
        setForm({ ...emptyProfile, ...membershipData, passing_year: membershipData.passing_year || '' });
      })
      .catch(error => { if (active) setError(error.message); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [api, setError]);

  async function submitMembership(event) {
    event.preventDefault();
    setBusy(true);
    try {
      const isJoin = membership?.membership_status === 'Not Joined';
      const response = await api(isJoin ? '/alumni/membership' : '/alumni/membership/me', {
        method: isJoin ? 'POST' : 'PUT',
        body: JSON.stringify({ ...form, passing_year: Number(form.passing_year) }),
      });
      setMembership(response.membership);
      setForm({ ...emptyProfile, ...response.membership });
      setFormOpen(false);
      if (isJoin) setSuccessOpen(true);
      else setMessage('Your membership profile has been updated');
    } catch (error) {
      setError(error.message);
    } finally {
      setBusy(false);
    }
  }

  const joined = !!membership && membership.membership_status !== 'Not Joined';
  const statusClass = (membership?.membership_status || 'not-joined').toLowerCase().replaceAll(' ', '-');

  return (
    <div className="association-page">
      <BenefitStory highlights={benefits.highlights} reducedMotion={reducedMotion} />
      <section className="association-status-ribbon" aria-label="Your membership status">
        <div className="association-status-copy">
          <span className={`association-status-badge ${statusClass}`}><span /> {membership?.membership_status || 'Loading status'}</span>
          <div><b>{joined ? 'Your community connection is underway.' : 'Your alumni community is waiting for you.'}</b><small>{membership?.membership_status === 'Active' ? 'Your membership is active.' : membership?.membership_status === 'Pending' ? 'Your registration is with the Maatram team for review.' : 'Join to connect, contribute and grow together.'}</small></div>
        </div>
        <div className="association-progress" aria-label={`Alumni profile ${membership?.profile_completion_percentage || 0}% complete`}>
          <span className="association-progress-ring" style={{ '--profile-progress': `${membership?.profile_completion_percentage || 0}%` }}><b>{membership?.profile_completion_percentage || 0}%</b></span>
          <span><b>Alumni profile</b><small>Complete your profile at your pace</small></span>
        </div>
        <div className="association-status-actions">
          {!loading && !joined && <button type="button" className="association-submit" onClick={() => setFormOpen(true)}>Join the Community <ArrowRight size={16} /></button>}
          {!loading && joined && <button type="button" className="association-submit" onClick={() => setFormOpen(true)}>Update membership details <ArrowRight size={16} /></button>}
          <button type="button" className="association-profile-link" onClick={() => setPage('Alumni Onboarding')}>Complete My Alumni Profile <ArrowUpRight size={15} /></button>
        </div>
      </section>

      <AssociationVideo videoUrl={benefits.intro_video_url} highlights={benefits.highlights} reducedMotion={reducedMotion} />

      <section className="association-benefits-section" id="association-benefits">
        <div className="association-section-heading">
          <span className="association-eyebrow"><Network size={14} /> WHY JOIN US?</span>
          <h2>Belong to something that moves everyone forward.</h2>
          <p>Membership is a simple way to stay close, share what you know and be part of the next Maatram story.</p>
        </div>
        <div className="association-benefits-list">
          {(benefits.benefits || []).map((benefit, index) => {
            const Icon = benefitIcons[index] || Sparkles;
            return (
              <motion.article
                className="association-benefit"
                key={benefit.title}
                initial={reducedMotion ? false : { opacity: 0, y: 16 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true, amount: 0.35 }}
                transition={{ duration: 0.45, delay: reducedMotion ? 0 : (index % 3) * 0.08 }}
              >
                <span className="association-benefit-icon"><Icon size={20} /></span>
                <div><h3>{benefit.title}</h3><p>{benefit.description}</p></div>
                <span className="association-benefit-number">0{index + 1}</span>
              </motion.article>
            );
          })}
        </div>
      </section>

      <section className="association-closing">
        <div className="association-closing-mark"><HeartHandshake size={27} /></div>
        <div><span className="association-eyebrow">YOUR JOURNEY IS STILL CONNECTED</span><h2>Make room for your next chapter.</h2><p>Join the community and help create opportunity across generations.</p></div>
        {!joined && <button type="button" className="association-submit" onClick={() => setFormOpen(true)}>Join now <ArrowRight size={16} /></button>}
        {joined && <span className="association-closing-active"><CheckCircle2 size={17} /> {membership?.membership_status} member</span>}
      </section>

      <AnimatePresence>
        {formOpen && (
          <motion.div className="association-dialog-backdrop" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onMouseDown={event => { if (event.target === event.currentTarget) setFormOpen(false); }}>
            <motion.div className="association-dialog" role="dialog" aria-modal="true" aria-labelledby="association-form-title" initial={reducedMotion ? false : { opacity: 0, y: 18, scale: 0.98 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, y: 10 }} transition={{ duration: 0.2 }}>
              <button className="association-dialog-close" type="button" aria-label="Close membership form" onClick={() => setFormOpen(false)}><X size={19} /></button>
              <h2 id="association-form-title" className="sr-only">Alumni Association membership form</h2>
              <ProfileForm form={form} setForm={setForm} options={benefits} onSubmit={submitMembership} onCancel={() => setFormOpen(false)} busy={busy} isUpdate={joined} />
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      <AnimatePresence>
        {successOpen && (
          <motion.div className="association-dialog-backdrop" role="presentation" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
            <motion.div className="association-success-dialog" role="dialog" aria-modal="true" aria-labelledby="association-success-title" initial={reducedMotion ? false : { opacity: 0, y: 20, scale: 0.96 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, y: 12 }}>
              <button className="association-dialog-close" type="button" aria-label="Close confirmation" onClick={() => setSuccessOpen(false)}><X size={19} /></button>
              <span className="association-success-icon"><CheckCircle2 size={30} /></span>
              <span className="association-eyebrow">WELCOME TO THE COMMUNITY</span>
              <h2 id="association-success-title">Your next chapter starts here.</h2>
              <p>Your membership registration is saved and pending review. A notification is waiting in your Maatram inbox.</p>
              <button className="association-submit" type="button" onClick={() => setSuccessOpen(false)}>Continue exploring <ArrowRight size={16} /></button>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

export function AlumniMembershipAdmin({ api, setMessage, setError }) {
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('All');
  const [data, setData] = useState({ summary: {}, members: [] });
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState(null);

  async function load(query = search) {
    setLoading(true);
    try {
      const result = await api(`/admin/alumni-memberships${query ? `?search=${encodeURIComponent(query)}` : ''}`);
      setData(result);
    } catch (error) {
      setError(error.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    const timer = window.setTimeout(() => load(search), 220);
    return () => window.clearTimeout(timer);
  }, [search]);

  async function changeStatus(member, membership_status) {
    if (membership_status === member.membership_status) return;
    setBusyId(member.user_id);
    try {
      await api(`/admin/alumni-memberships/${member.user_id}/status`, {
        method: 'PUT',
        body: JSON.stringify({ membership_status }),
      });
      setMessage(`Membership status updated to ${membership_status}`);
      await load();
    } catch (error) {
      setError(error.message);
    } finally {
      setBusyId(null);
    }
  }

  const visibleMembers = data.members.filter(member => statusFilter === 'All' || member.membership_status === statusFilter);
  const summary = data.summary || {};

  return (
    <section className="association-admin">
      <div className="association-admin-hero">
        <div><span className="association-eyebrow"><Building2 size={14} /> ADMINISTRATION</span><h2>Membership, with a human touch.</h2><p>Review registrations, follow up on profile completion and help each alumnus find their place in the community.</p></div>
        <span className="association-admin-emblem"><UsersRound size={43} /></span>
      </div>
      <div className="association-admin-stats">
        <div><span>Total alumni</span><b>{summary.total_alumni || 0}</b><small>Active alumni accounts</small></div>
        <div><span>Association members</span><b>{summary.total_members || 0}</b><small>Pending and active registrations</small></div>
        <div><span>Pending review</span><b>{summary.pending_members || 0}</b><small>Awaiting an admin decision</small></div>
        <div><span>Active members</span><b>{summary.active_members || 0}</b><small>Currently part of the association</small></div>
      </div>
      <div className="association-admin-controls">
        <label className="association-search"><Search size={17} /><input type="search" value={search} onChange={event => setSearch(event.target.value)} placeholder="Search name, batch, department or city" aria-label="Search alumni members" /></label>
        <label className="association-filter"><span>Status</span><select value={statusFilter} onChange={event => setStatusFilter(event.target.value)}><option>All</option><option>Not Joined</option><option>Pending</option><option>Active</option></select></label>
      </div>
      <div className="association-admin-table-wrap">
        <table className="association-admin-table">
          <thead><tr><th>ALUMNI</th><th>BATCH / DEPARTMENT</th><th>LOCATION / CONTACT</th><th>PROFILE</th><th>INTERESTS</th><th>MEMBERSHIP</th></tr></thead>
          <tbody>
            {visibleMembers.map(member => (
              <tr key={member.user_id}>
                <td><b>{member.full_name || 'Alumni'}</b><small>Passed {member.passing_year || 'year not provided'}</small></td>
                <td>{member.batch || '—'}<small>{member.department || 'Department not provided'}</small></td>
                <td><span><MapPin size={13} /> {member.current_city || '—'}</span><small>{member.phone || member.personal_email || 'Contact not provided'}</small></td>
                <td><span className="association-admin-progress"><i style={{ width: `${member.profile_completion_percentage}%` }} /></span><small>{member.profile_completion_percentage}% complete</small></td>
                <td><small>{[...(member.volunteering_interests || []), ...(member.career_support_interests || [])].slice(0, 3).join(' · ') || 'No interests selected'}</small></td>
                <td>
                  <label className="sr-only" htmlFor={`membership-status-${member.user_id}`}>Membership status for {member.full_name || 'alumni'}</label>
                  <select
                    id={`membership-status-${member.user_id}`}
                    className={`association-admin-status ${member.membership_status.toLowerCase().replaceAll(' ', '-')}`}
                    value={member.membership_status}
                    disabled={busyId === member.user_id}
                    onChange={event => changeStatus(member, event.target.value)}
                  >
                    <option value="Not Joined">Not Joined</option>
                    <option value="Pending" disabled={member.membership_status === 'Not Joined'}>Pending</option>
                    <option value="Active" disabled={member.membership_status === 'Not Joined'}>Active</option>
                  </select>
                </td>
              </tr>
            ))}
            {!loading && !visibleMembers.length && <tr><td className="association-admin-empty" colSpan="6">No alumni match the current search or status filter.</td></tr>}
          </tbody>
        </table>
        {loading && <div className="association-admin-loading">Loading membership records…</div>}
      </div>
      <p className="association-admin-note"><BadgeCheck size={15} /> Only administrators can change membership status. Personal details remain within the protected admin workspace.</p>
    </section>
  );
}

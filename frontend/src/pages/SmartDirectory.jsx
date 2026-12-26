import React, { useEffect, useState } from 'react';
import { safeExternalUrl } from '../utils/safeUrl';
import {
  Award,
  Building2,
  Compass,
  Filter,
  Globe2,
  History,
  MapPin,
  RefreshCw,
  Search,
  ShieldCheck,
  Sparkles,
  UserCheck,
  Users,
  X,
} from 'lucide-react';
import { MentorshipShell, statusTone } from './MentorshipShared';

const EMPTY_FILTERS = {
  q: '', department: '', graduation_year: '', batch: '', zone: '',
  company: '', designation: '', domain: '', skill: '', mentor_expertise: '',
  special_team: '', volunteering_interest: '', contribution_type: '',
  membership_status: '', availability: '', sort_by: 'name_asc',
};

export function SmartAlumniDirectory({ api, user, setError }) {
  const [filters, setFilters] = useState(EMPTY_FILTERS);
  const [options, setOptions] = useState({ departments: [], graduation_years: [], batches: [], zones: [], special_teams: [], domains: [] });
  const [data, setData] = useState({ total: 0, page: 1, total_pages: 1, items: [] });
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [selectedLifecycle, setSelectedLifecycle] = useState(null);

  async function load(nextPage = page, nextFilters = filters) {
    setLoading(true);
    try {
      const params = new URLSearchParams({ page: String(nextPage), page_size: '12' });
      Object.entries(nextFilters).forEach(([k, v]) => {
        if (v && String(v).trim()) params.set(k, String(v).trim());
      });
      const res = await api(`/directory/alumni?${params.toString()}`);
      setData(res);
      setPage(res.page);
    } catch (e) { setError(e.message); }
    finally { setLoading(false); }
  }

  useEffect(() => {
    api('/directory/filters').then(setOptions).catch(() => {});
    load(1, EMPTY_FILTERS);
  }, []);

  function resetFilters() {
    setFilters(EMPTY_FILTERS);
    load(1, EMPTY_FILTERS);
  }

  async function openLifecycle(userId) {
    if (!userId) return;
    try {
      const lc = await api(`/lifecycle/users/${userId}`);
      setSelectedLifecycle(lc);
    } catch (e) { setError(e.message); }
  }

  const isManager = ['admin', 'core'].includes(user.role);

  return (
    <MentorshipShell
      eyebrow="SMART ALUMNI DIRECTORY"
      title="Discover the Maatram Network"
      description="Real database-backed search, multi-facet filtering, pagination, and privacy-respecting profiles across every graduation batch and zone."
      icon={Globe2}
    >
      <div className="mentor-card">
        <div className="m-filter-row" style={{ gridTemplateColumns: '2fr repeat(3, minmax(130px, 1fr)) auto auto' }}>
          <input placeholder="Search name, ID, company, skills, domain..." value={filters.q} onChange={e => setFilters({ ...filters, q: e.target.value })}/>
          <select value={filters.zone} onChange={e => setFilters({ ...filters, zone: e.target.value })}>
            <option value="">All Zones</option>
            {options.zones.map(z => <option key={z}>{z}</option>)}
          </select>
          <select value={filters.graduation_year} onChange={e => setFilters({ ...filters, graduation_year: e.target.value })}>
            <option value="">All Grad Years</option>
            {options.graduation_years.map(y => <option key={y}>{y}</option>)}
          </select>
          <select value={filters.availability} onChange={e => setFilters({ ...filters, availability: e.target.value })}>
            <option value="">All Alumni</option>
            <option value="active">Active Alumni</option>
            <option value="inactive">Inactive Alumni</option>
            <option value="verified">Verified Members</option>
            <option value="mentors">Mentor Alumni</option>
            <option value="seeking_opportunities">Seeking Opportunities</option>
            <option value="volunteers">Available for Volunteering</option>
            <option value="special_teams">In Special Teams</option>
            <option value="verified_contributors">Verified Contributors</option>
          </select>
          <button type="button" className="m-btn" onClick={() => setShowAdvanced(v => !v)}><Filter size={14}/> {showAdvanced ? 'Less' : 'More'}</button>
          <button type="button" className="m-btn primary" onClick={() => load(1, filters)}><Search size={14}/> Search</button>
        </div>

        {showAdvanced && (
          <div className="m-filter-row">
            <select value={filters.department} onChange={e => setFilters({ ...filters, department: e.target.value })}>
              <option value="">All Departments</option>
              {options.departments.map(d => <option key={d}>{d}</option>)}
            </select>
            <select value={filters.batch} onChange={e => setFilters({ ...filters, batch: e.target.value })}>
              <option value="">All Batches</option>
              {options.batches.map(b => <option key={b}>{b}</option>)}
            </select>
            <input placeholder="Company" value={filters.company} onChange={e => setFilters({ ...filters, company: e.target.value })}/>
            <input placeholder="Designation" value={filters.designation} onChange={e => setFilters({ ...filters, designation: e.target.value })}/>
            <input placeholder="Domain / Industry" value={filters.domain} onChange={e => setFilters({ ...filters, domain: e.target.value })}/>
            <input placeholder="Skill" value={filters.skill} onChange={e => setFilters({ ...filters, skill: e.target.value })}/>
            <input placeholder="Mentor expertise" value={filters.mentor_expertise} onChange={e => setFilters({ ...filters, mentor_expertise: e.target.value })}/>
            <select value={filters.special_team} onChange={e => setFilters({ ...filters, special_team: e.target.value })}>
              <option value="">All Special Teams</option>
              {options.special_teams.map(t => <option key={t}>{t}</option>)}
            </select>
            <select value={filters.sort_by} onChange={e => setFilters({ ...filters, sort_by: e.target.value })}>
              <option value="name_asc">Name (A–Z)</option>
              <option value="name_desc">Name (Z–A)</option>
              <option value="year_desc">Grad Year (Newest)</option>
              <option value="year_asc">Grad Year (Oldest)</option>
              <option value="completion_desc">Profile Completion</option>
              <option value="contributions_desc">Verified Contributions</option>
            </select>
            <button type="button" className="m-btn" onClick={resetFilters}><RefreshCw size={13}/> Reset</button>
          </div>
        )}

        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14, flexWrap: 'wrap', gap: 8 }}>
          <small className="m-muted">{data.total} authorized alumni profile{data.total === 1 ? '' : 's'} matched · Page {data.page} of {data.total_pages}</small>
          <span className="m-badge teal"><ShieldCheck size={12}/> Privacy-filtered directory</span>
        </div>

        {loading ? (
          <div className="m-empty">Searching alumni directory...</div>
        ) : !data.items.length ? (
          <div className="m-empty">No matching public alumni profiles found. Try clearing filters.</div>
        ) : (
          <div className="mentor-grid-auto">
            {data.items.map(a => (
              <div key={a.alumni_id} className="m-item">
                <div className="m-item-head">
                  <div>
                    <b>{a.full_name}</b>
                    <small style={{ display: 'block' }}>#{a.alumni_id} · {a.department || '—'} {a.graduation_year ? `· ${a.graduation_year}` : ''}</small>
                  </div>
                  {a.is_verified_alumni && <span className="m-badge ok"><UserCheck size={11}/> Verified</span>}
                </div>
                <div style={{ fontSize: 12 }}>
                  <Building2 size={12} style={{ verticalAlign: '-2px', marginRight: 5 }}/>
                  {a.designation || '—'}{a.current_company ? ` @ ${a.current_company}` : ''}
                </div>
                <small><MapPin size={11} style={{ verticalAlign: '-2px', marginRight: 4 }}/>{a.zone || a.work_location || 'Location not shared'} · Domain: {a.professional_domain || '—'}</small>
                <div className="m-chips">
                  {a.mentor_available && <span className="m-badge ok">Mentor Available</span>}
                  {a.seeking_opportunities && <span className="m-badge warn">Seeking Opportunities</span>}
                  {a.available_for_volunteering && <span className="m-badge teal">Volunteer</span>}
                  {a.verified_contributions_count > 0 && <span className="m-badge ok"><Award size={11}/> {a.verified_contributions_count} verified</span>}
                  {(a.skills || []).slice(0, 4).map(s => <span key={s} className="m-badge">{s}</span>)}
                </div>
                <div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12, fontWeight: 600, color: '#3A352A', marginBottom: 4 }}>
                    <span className="m-muted">Profile Completion</span><b>{a.profile_completion_percent}%</b>
                  </div>
                  <div className="m-progress"><i style={{ width: `${a.profile_completion_percent}%` }}/></div>
                </div>
                <div className="m-btn-row">
                  {safeExternalUrl(a.linkedin_profile) && <a className="m-btn" href={safeExternalUrl(a.linkedin_profile)} target="_blank" rel="noopener noreferrer">LinkedIn ↗</a>}
                  {isManager && a.user_id && <button type="button" className="m-btn teal" onClick={() => openLifecycle(a.user_id)}><History size={13}/> Lifecycle</button>}
                </div>
              </div>
            ))}
          </div>
        )}

        {data.total_pages > 1 && (
          <div className="m-btn-row" style={{ justifyContent: 'center', marginTop: 18 }}>
            <button type="button" className="m-btn" disabled={page <= 1} onClick={() => load(page - 1, filters)}>Previous</button>
            <span className="m-badge">Page {page} / {data.total_pages}</span>
            <button type="button" className="m-btn" disabled={page >= data.total_pages} onClick={() => load(page + 1, filters)}>Next</button>
          </div>
        )}
      </div>

      {selectedLifecycle && (
        <div className="modal-backdrop" onClick={() => setSelectedLifecycle(null)}>
          <div className="modal" onClick={e => e.stopPropagation()} style={{ maxWidth: 680 }}>
            <div className="modal-head">
              <div><div className="eyebrow">UNIFIED LIFECYCLE</div><h2>{selectedLifecycle.display_name}</h2></div>
              <button className="modal-close" onClick={() => setSelectedLifecycle(null)}><X/></button>
            </div>
            <LifecycleTimelineBody data={selectedLifecycle}/>
          </div>
        </div>
      )}
    </MentorshipShell>
  );
}

export function LifecycleTimelineBody({ data }) {
  return (
    <div style={{ display: 'grid', gap: 14 }}>
      <div className="m-chips">
        <span className={`m-badge ${statusTone(data.lifecycle_stage)}`}>Stage: {data.lifecycle_stage}</span>
        <span className="m-badge teal">Role: {data.role}</span>
        <span className="m-badge">User ID: #{data.user_id}</span>
        {data.student_summary?.zone_name && <span className="m-badge">Zone: {data.student_summary.zone_name}</span>}
        {data.student_summary?.anchor_name && <span className="m-badge ok">Anchor: {data.student_summary.anchor_name}</span>}
      </div>
      {data.history_note && <div className="m-badge warn">{data.history_note}</div>}
      {data.timeline?.length ? (
        <div className="m-timeline">
          {data.timeline.map((ev, i) => (
            <div key={`${ev.event_type}-${i}`} className="m-timeline-item">
              <div className="m-item-head">
                <b>{ev.event_type}</b>
                <span className="m-badge teal">{ev.module} · {ev.status}</span>
              </div>
              <div style={{ fontSize: 12 }}>{ev.description}</div>
              <small>{ev.timestamp ? new Date(ev.timestamp).toLocaleString() : 'Date unavailable'} · Actor: {ev.actor}</small>
            </div>
          ))}
        </div>
      ) : (
        <div className="m-empty">No historical lifecycle events recorded yet for this account.</div>
      )}
    </div>
  );
}

export function MyLifecycleView({ api, setMessage, setError }) {
  const [lifecycle, setLifecycle] = useState(null);
  const [quality, setQuality] = useState(null);
  const [corr, setCorr] = useState({ field_name: 'skills', requested_value: '', reason: '' });
  const [submittedCorrections, setSubmittedCorrections] = useState([]);

  async function load() {
    try {
      const [lc, q] = await Promise.all([api('/lifecycle/me'), api('/lifecycle/my-profile-quality')]);
      setLifecycle(lc);
      setQuality(q);
    } catch (e) { setError(e.message); }
  }

  useEffect(() => { load(); }, []);

  async function submitCorrection(e) {
    e.preventDefault();
    if (!lifecycle) return;
    const isAlumni = Boolean(lifecycle.alumni_summary && lifecycle.role === 'alumni');
    const entity_type = isAlumni ? 'alumni' : 'student';
    const entity_id = isAlumni ? lifecycle.alumni_summary.id : lifecycle.student_summary?.id;
    if (!entity_id) return setError('No linked profile record found.');
    try {
      const created = await api('/data-corrections', {
        method: 'POST',
        body: JSON.stringify({ entity_type, entity_id, ...corr }),
      });
      setSubmittedCorrections(prev => [{
        id: created?.id || Date.now(),
        field_name: corr.field_name,
        requested_value: corr.requested_value,
        reason: corr.reason,
        status: created?.status || 'Pending',
        created_at: created?.created_at || new Date().toISOString(),
      }, ...prev]);
      setCorr({ field_name: isAlumni ? 'current_city' : 'skills', requested_value: '', reason: '' });
      setMessage('Correction request submitted for Admin review.');
    } catch (err) { setError(err.message); }
  }

  return (
    <MentorshipShell
      eyebrow="UNIFIED LIFECYCLE TIMELINE"
      title="Your Maatram Journey"
      description="One persistent identity from first application through graduation, alumni conversion, mentorship, and verified community impact."
      icon={Compass}
    >
      {!lifecycle ? (
        <div className="mentor-card"><div className="m-empty">Loading your lifecycle record...</div></div>
      ) : (
        <>
          {quality && (
            <div className="mentor-card">
              <div className="mentor-card-head">
                <div><h3>Profile Data Completeness</h3><p className="m-sub">Real-time quality score for your account</p></div>
                <span className={`m-badge ${quality.completion_percent >= 80 ? 'ok' : 'warn'}`}>{quality.completion_percent}%</span>
              </div>
              <div className="m-progress"><i style={{ width: `${quality.completion_percent}%` }}/></div>
              {quality.issues?.length > 0 && (
                <div className="m-chips" style={{ marginTop: 10 }}>
                  {quality.issues.map(iss => <span key={iss} className="m-badge warn">{iss}</span>)}
                </div>
              )}
            </div>
          )}

          <div className="mentor-two-col">
            <div className="mentor-card">
              <h3>Verified Lifecycle History</h3>
              <p className="m-sub" style={{ marginBottom: 14 }}>Strictly derived from real MySQL records — no invented events.</p>
              <LifecycleTimelineBody data={lifecycle}/>
            </div>
            <div className="mentor-card">
              <h3>Request Data Correction</h3>
              <p className="m-sub" style={{ marginBottom: 14 }}>Authorized Admin review required before updating official identity fields.</p>
              <form className="m-form" onSubmit={submitCorrection}>
                <label className="span-2">Field
                  <select value={corr.field_name} onChange={e => setCorr({ ...corr, field_name: e.target.value })}>
                    {(lifecycle.role === 'alumni'
                      ? ['full_name', 'batch', 'department', 'passing_year', 'phone', 'personal_email', 'current_city', 'current_company', 'job_title', 'career_status']
                      : ['full_name', 'phone', 'email', 'college', 'department', 'academic_year', 'passed_out_year', 'skills', 'zone_name', 'current_cgpa']
                    ).map(f => <option key={f} value={f}>{f.replaceAll('_', ' ')}</option>)}
                  </select>
                </label>
                <label className="span-2">Requested Value<input required value={corr.requested_value} onChange={e => setCorr({ ...corr, requested_value: e.target.value })}/></label>
                <label className="span-2">Reason<textarea required rows={3} value={corr.reason} onChange={e => setCorr({ ...corr, reason: e.target.value })}/></label>
                <div className="span-2"><button className="m-btn primary"><Sparkles size={14}/> Submit Request</button></div>
              </form>
              {submittedCorrections.length > 0 && (
                <div style={{ display: 'grid', gap: 9, marginTop: 16 }}>
                  <h4 style={{ margin: 0, fontSize: 13 }}>Submitted Correction Requests</h4>
                  {submittedCorrections.map(item => (
                    <div key={item.id} className="m-item">
                      <div className="m-item-head">
                        <b>{item.field_name.replaceAll('_', ' ')} → {item.requested_value}</b>
                        <span className={`m-badge ${statusTone(item.status)}`}>{item.status}</span>
                      </div>
                      <div style={{ fontSize: 12 }}>{item.reason}</div>
                      <small>{new Date(item.created_at).toLocaleString()}</small>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </MentorshipShell>
  );
}

export function ZoneInChargeDashboard({ api, setError }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api('/zones/my-dashboard')
      .then(setData)
      .catch(e => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  return (
    <MentorshipShell
      eyebrow="ZONE IN-CHARGE DASHBOARD"
      title="Authorized Zone Overview"
      description="Server-enforced access showing only students, alumni, mentorship, and verified contributions within your assigned zone(s)."
      icon={MapPin}
    >
      {loading ? <div className="mentor-card"><div className="m-empty">Loading zone data...</div></div> : (
        (data?.zones || []).map(entry => (
          <div key={entry.zone.id} style={{ display: 'grid', gap: 14 }}>
            <div className="mentor-kpi-grid">
              <div className="mentor-kpi"><div className="mentor-kpi-top">Zone</div><strong>{entry.zone.name}</strong><small>{entry.zone.code}</small></div>
              <div className="mentor-kpi"><div className="mentor-kpi-top">Students</div><strong>{entry.zone.students_count}</strong><small>Active in zone</small></div>
              <div className="mentor-kpi"><div className="mentor-kpi-top">Alumni</div><strong>{entry.zone.alumni_count}</strong><small>{entry.zone.verified_contributions} verified contributions</small></div>
              <div className="mentor-kpi"><div className="mentor-kpi-top">Active Mentorships</div><strong>{entry.zone.active_mentorships}</strong><small>{entry.zone.volunteers_count} active volunteers</small></div>
            </div>
            <div className="mentor-card">
              <h3>Students in {entry.zone.name}</h3>
              <div className="m-table-wrap" style={{ marginTop: 10 }}>
                <table>
                  <thead><tr><th>STUDENT</th><th>DEPT.</th><th>STATUS</th><th>CGPA</th><th>CONVERSION</th><th>MENTOR</th></tr></thead>
                  <tbody>
                    {entry.students.map(s => (
                      <tr key={s.id}>
                        <td><b>{s.full_name}</b></td><td>{s.department || '—'}</td>
                        <td><span className={`m-badge ${statusTone(s.application_status)}`}>{s.application_status}</span></td>
                        <td>{s.current_cgpa || '—'}</td><td>{s.alumni_conversion_status}</td><td>{s.mentor_name || '—'}</td>
                      </tr>
                    ))}
                    {!entry.students.length && <tr><td colSpan={6} className="empty">No students assigned to this zone yet.</td></tr>}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        ))
      )}
    </MentorshipShell>
  );
}

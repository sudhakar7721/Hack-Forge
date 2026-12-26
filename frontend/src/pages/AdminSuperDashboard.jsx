import React, { Suspense, lazy, useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { AnimatedCounter, Premium3DCard } from '../components/motion';
import {
  Activity,
  ArrowRight,
  Award,
  BarChart3,
  BriefcaseBusiness,
  Building2,
  CalendarCheck,
  CheckCircle2,
  ClipboardCheck,
  GraduationCap,
  HeartHandshake,
  History,
  Layers,
  MapPin,
  RefreshCw,
  Settings,
  ShieldCheck,
  Sprout,
  Users,
} from 'lucide-react';
import { statusTone } from './MentorshipShared';
import './Mentorship.css';
import './AdminSuper.css';

const MaatramHero3D = lazy(() => import('../components/MaatramHero3D'));

export function AdminSuperDashboard({ api, user, students = [], setPage, setMessage, setError }) {
  const [tab, setTab] = useState('Overview');
  const [data, setData] = useState(null);
  const [filters, setFilters] = useState({ academic_year: '', department: '', zone: '', lifecycle_status: '', date_from: '', date_to: '' });
  const [orgData, setOrgData] = useState({ available_roles: [], members: [] });
  const [usersList, setUsersList] = useState([]);
  const [orgForm, setOrgForm] = useState({ user_id: '', org_role: 'Core Team', zone_name: '', responsibilities: '' });
  const [certs, setCerts] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [auditCat, setAuditCat] = useState('all');
  const [settings, setSettings] = useState([]);
  const [settingKey, setSettingKey] = useState('platform_policies');
  const [settingJson, setSettingJson] = useState('{"allow_self_registration": true, "require_mentor_confirmation": true}');
  const [bulkIds, setBulkIds] = useState('');
  const [bulkStatus, setBulkStatus] = useState('Approved');
  const [bulkZone, setBulkZone] = useState('');
  const [bulkHistory, setBulkHistory] = useState([]);
  const [loading, setLoading] = useState(true);

  const isAdmin = user.role === 'admin';

  async function loadOverview(custom = filters) {
    const qs = new URLSearchParams(Object.entries(custom).filter(([, v]) => v && String(v).trim())).toString();
    setData(await api(`/admin/super/overview${qs ? `?${qs}` : ''}`));
  }

  async function loadAll() {
    setLoading(true);
    try {
      const promises = [
        loadOverview(),
        api('/admin/super/org-members').then(setOrgData),
        api('/admin/super/certificates').then(setCerts),
      ];
      if (isAdmin) {
        promises.push(api('/admin/super/users').then(setUsersList));
        promises.push(api(`/admin/super/audit-logs?category=${auditCat}`).then(r => setAuditLogs(r.events || [])));
        promises.push(api('/admin/super/settings').then(setSettings));
      }
      await Promise.all(promises);
    } catch (e) { setError(e.message); }
    finally { setLoading(false); }
  }

  useEffect(() => { loadAll(); }, []);

  async function addOrgMember(e) {
    e.preventDefault();
    try {
      await api('/admin/super/org-members', {
        method: 'POST',
        body: JSON.stringify({
          user_id: Number(orgForm.user_id),
          org_role: orgForm.org_role,
          zone_name: orgForm.zone_name,
          responsibilities: orgForm.responsibilities,
          active: true,
        }),
      });
      setOrgForm({ user_id: '', org_role: 'Core Team', zone_name: '', responsibilities: '' });
      setMessage('Organizational role assigned.');
      await loadAll();
    } catch (err) { setError(err.message); }
  }

  async function toggleOrgMember(member) {
    try {
      await api(`/admin/super/org-members/${member.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ active: !member.active }),
      });
      setMessage('Organizational member status updated.');
      await loadAll();
    } catch (err) { setError(err.message); }
  }

  async function runBulkStudents(e) {
    e.preventDefault();
    const ids = bulkIds.split(',').map(x => Number(x.trim())).filter(x => Number.isInteger(x) && x > 0);
    if (!ids.length) return setError('Enter valid comma-separated Student IDs.');
    if (!window.confirm(`Confirm bulk update for ${ids.length} student record(s)?`)) return;
    try {
      const res = await api('/admin/super/students/bulk-status', {
        method: 'POST',
        body: JSON.stringify({
          student_ids: ids,
          application_status: bulkStatus || null,
          zone_name: bulkZone || null,
          confirmed: true,
          reason: 'Admin bulk control center operation',
        }),
      });
      setBulkHistory(prev => [{ id: Date.now(), ids: ids.join(', '), status: bulkStatus, zone: bulkZone, at: new Date().toISOString() }, ...prev]);
      setBulkIds('');
      setMessage(`Updated ${res.updated} student record(s). Audit log saved.`);
      await loadAll();
    } catch (err) { setError(err.message); }
  }

  async function saveSetting(e) {
    e.preventDefault();
    try {
      const parsed = JSON.parse(settingJson);
      await api(`/admin/super/settings/${encodeURIComponent(settingKey)}`, {
        method: 'PUT',
        body: JSON.stringify({ value: parsed, description: 'Updated via Admin Super Dashboard' }),
      });
      setMessage(`Saved setting '${settingKey}'.`);
      await loadAll();
    } catch (err) { setError(err.message); }
  }

  const m = data?.metrics || {};
  const tabs = [
    ['Overview', BarChart3],
    ['Organization & RMD', Layers],
    ['Bulk Control', ClipboardCheck],
    ['Certificates', Award],
    ...(isAdmin ? [['Audit Logs', History], ['Settings', Settings]] : []),
  ];

  const quickModules = [
    ['Unified Lifecycle', 'Zones & Exports', MapPin],
    ['Smart Directory', 'Alumni Search', Users],
    ['Mentorship Management', 'Mentor Matching', HeartHandshake],
    ['Alumni Conversions', 'Approve Passing', GraduationCap],
    ['Alumni Memberships', 'Association', BriefcaseBusiness],
    ['Special Teams Management', 'Impact & QR', Award],
    ['Career Growth Management', 'Opportunities', Activity],
    ['Community Moderation', 'Reports Queue', ShieldCheck],
  ];

  return (
    <div className="super-shell mentor-shell" style={{ padding: 0, background: 'transparent' }}>
      <motion.section className="super-hero m3d-hero-shell" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
        <div className="super-hero-copy">
          <span className="super-chip"><ShieldCheck size={13}/> MAATRAM COMMAND CENTER</span>
          <h2>Ultimate Platform Control</h2>
          <p>Live MySQL-backed oversight across admissions, student lifecycles, alumni conversions, zones, RMD & Core Team roles, mentorship, verified contributions, certificates, and audit trails.</p>
        </div>
        <div className="m3d-super-right">
          <div className="m3d-hero-stage m3d-hero-stage-sm">
            <Suspense fallback={null}>
              <MaatramHero3D scene={isAdmin ? 'admin' : 'core'} variant="charcoal" />
            </Suspense>
          </div>
          <div className="super-hero-badge">
            <strong><AnimatedCounter value={m.pending_admin_approvals ?? 0} /></strong>
            <span>Pending Admin Approvals</span>
            <small style={{ color: '#FFE875', fontSize: 11.5, fontWeight: 600 }}>
              {m.pending_alumni_conversions ?? 0} conversions · {m.pending_contribution_verification ?? 0} verifications
            </small>
          </div>
        </div>
      </motion.section>

      <div className="mentor-tabs" role="tablist">
        {tabs.map(([label, Icon]) => (
          <button key={label} type="button" role="tab" aria-selected={tab === label} className={`mentor-tab ${tab === label ? 'is-active' : ''}`} onClick={() => setTab(label)}>
            <Icon size={15}/> {label}
          </button>
        ))}
        <button type="button" className="mentor-tab" style={{ marginLeft: 'auto' }} onClick={loadAll}><RefreshCw size={14}/> Refresh</button>
      </div>

      {loading && <div className="mentor-card"><div className="m-empty">Loading live platform telemetry from MySQL...</div></div>}

      {!loading && tab === 'Overview' && data && (
        <>
          <div className="super-approval-strip">
            <button type="button" className="super-approval-card" onClick={() => setPage('Alumni Conversions')}>
              <div><b>{m.pending_alumni_conversions}</b><small>Alumni Conversions</small></div><ArrowRight size={16}/>
            </button>
            <button type="button" className="super-approval-card" onClick={() => setPage('Special Teams Management')}>
              <div><b>{m.pending_contribution_verification}</b><small>Contribution Verifications</small></div><ArrowRight size={16}/>
            </button>
            <button type="button" className="super-approval-card" onClick={() => setPage('Mentorship Management')}>
              <div><b>{m.pending_mentor_approvals}</b><small>Mentor Applications</small></div><ArrowRight size={16}/>
            </button>
            <button type="button" className="super-approval-card" onClick={() => setPage('Alumni Memberships')}>
              <div><b>{m.pending_memberships}</b><small>Association Memberships</small></div><ArrowRight size={16}/>
            </button>
            <button type="button" className="super-approval-card" onClick={() => setPage('Community Moderation')}>
              <div><b>{m.pending_community_reports}</b><small>Community Reports</small></div><ArrowRight size={16}/>
            </button>
          </div>

          <div className="mentor-card">
            <div className="m-filter-row">
              <input placeholder="Academic year" value={filters.academic_year} onChange={e => setFilters({ ...filters, academic_year: e.target.value })}/>
              <input placeholder="Department" value={filters.department} onChange={e => setFilters({ ...filters, department: e.target.value })}/>
              <input placeholder="Zone" value={filters.zone} onChange={e => setFilters({ ...filters, zone: e.target.value })}/>
              <select value={filters.lifecycle_status} onChange={e => setFilters({ ...filters, lifecycle_status: e.target.value })}>
                <option value="">All statuses</option>
                <option value="approved">Approved</option>
                <option value="pending">Pending / Waiting</option>
                <option value="rejected">Rejected</option>
                <option value="converted">Converted Alumni</option>
              </select>
              <input type="date" value={filters.date_from} onChange={e => setFilters({ ...filters, date_from: e.target.value })}/>
              <input type="date" value={filters.date_to} onChange={e => setFilters({ ...filters, date_to: e.target.value })}/>
              <button type="button" className="m-btn primary" onClick={() => loadOverview().catch(err => setError(err.message))}>Apply</button>
            </div>
            <small className="m-muted">{data.limitations}</small>
          </div>

          <div className="mentor-kpi-grid">
            <div className="mentor-kpi"><div className="mentor-kpi-top">Total Applicants <span className="mentor-kpi-icon"><Users size={15}/></span></div><strong>{m.total_applicants}</strong><small>{m.approved_applicants} approved · {m.pending_applications} pending · {m.rejected_applications} rejected</small></div>
            <div className="mentor-kpi"><div className="mentor-kpi-top">Active Students <span className="mentor-kpi-icon"><GraduationCap size={15}/></span></div><strong>{m.active_students}</strong><small>{m.profile_completion_percent}% complete profiles</small></div>
            <div className="mentor-kpi"><div className="mentor-kpi-top">Total Alumni <span className="mentor-kpi-icon"><BriefcaseBusiness size={15}/></span></div><strong>{m.total_alumni}</strong><small>{m.approved_alumni_conversions} converted · {m.alumni_association_members} active members</small></div>
            <div className="mentor-kpi"><div className="mentor-kpi-top">Mentorship <span className="mentor-kpi-icon"><HeartHandshake size={15}/></span></div><strong>{m.active_mentorship_assignments}</strong><small>{m.active_mentors} active mentors</small></div>
            <div className="mentor-kpi"><div className="mentor-kpi-top">Plantation Impact <span className="mentor-kpi-icon"><Sprout size={15}/></span></div><strong>{m.verified_plantation_count}</strong><small>{m.verified_contributions} total verified contributions</small></div>
            <div className="mentor-kpi"><div className="mentor-kpi-top">School Visits <span className="mentor-kpi-icon"><Building2 size={15}/></span></div><strong>{m.school_visits_verified}</strong><small>{m.school_students_reached} students reached</small></div>
            <div className="mentor-kpi"><div className="mentor-kpi-top">Events & Vol. <span className="mentor-kpi-icon"><CalendarCheck size={15}/></span></div><strong>{m.event_registrations}</strong><small>{m.total_events} events · {m.active_volunteers} volunteers</small></div>
            <div className="mentor-kpi"><div className="mentor-kpi-top">Teams & Certs <span className="mentor-kpi-icon"><Award size={15}/></span></div><strong>{m.certificates_issued}</strong><small>{m.active_special_teams} active special teams</small></div>
          </div>

          <div className="mentor-card">
            <div className="mentor-card-head"><div><h3>Command Center Quick Modules</h3><p className="m-sub">Jump directly into any connected MAATRAM workflow</p></div></div>
            <div className="super-quick-grid">
              {quickModules.map(([pageName, hint, Icon]) => (
                <button key={pageName} type="button" className="super-quick-btn" onClick={() => setPage(pageName)}>
                  <span className="super-quick-icon"><Icon size={17}/></span>
                  <span><b style={{ display: 'block' }}>{pageName}</b><small style={{ color: 'var(--s-muted)', fontSize: 11.5 }}>{hint}</small></span>
                </button>
              ))}
            </div>
          </div>

          <div className="mentor-two-col">
            <MiniBarChart title="Students by Department" data={data.breakdowns.students_by_department}/>
            <MiniBarChart title="Students by Zone" data={data.breakdowns.students_by_zone}/>
            <MiniBarChart title="Students by Academic Year" data={data.breakdowns.students_by_academic_year}/>
            <MiniBarChart title="Alumni by Graduation Year" data={data.breakdowns.alumni_by_graduation_year}/>
          </div>
        </>
      )}

      {!loading && tab === 'Organization & RMD' && (
        <div className="mentor-two-col">
          {isAdmin && (
            <div className="mentor-card">
              <h3>Assign Organizational Role</h3>
              <p className="m-sub">Configure Admin, Core Team, Zone In-Charge, RMD, Mentor, or Alumni Anchor using existing accounts.</p>
              <form className="m-form" onSubmit={addOrgMember} style={{ marginTop: 12 }}>
                <label className="span-2">User Account
                  <select required value={orgForm.user_id} onChange={e => setOrgForm({ ...orgForm, user_id: e.target.value })}>
                    <option value="">Select existing user...</option>
                    {usersList.map(u => <option key={u.id} value={u.id}>{u.display_name} ({u.username} · {u.role})</option>)}
                  </select>
                </label>
                <label>Org Role
                  <select value={orgForm.org_role} onChange={e => setOrgForm({ ...orgForm, org_role: e.target.value })}>
                    {(orgData.available_roles || ['Admin', 'Core Team', 'Zone In-Charge', 'RMD', 'Mentor', 'Alumni Anchor']).map(r => <option key={r}>{r}</option>)}
                  </select>
                </label>
                <label>Zone (optional)<input value={orgForm.zone_name} onChange={e => setOrgForm({ ...orgForm, zone_name: e.target.value })} placeholder="e.g., Chennai"/></label>
                <label className="span-2">Responsibilities<textarea rows={3} value={orgForm.responsibilities} onChange={e => setOrgForm({ ...orgForm, responsibilities: e.target.value })}/></label>
                <div className="span-2"><button className="m-btn primary"><CheckCircle2 size={14}/> Assign Role</button></div>
              </form>
            </div>
          )}
          <div className="mentor-card">
            <h3>Active Organizational Structure ({orgData.members.length})</h3>
            <div style={{ display: 'grid', gap: 9, marginTop: 12 }}>
              {orgData.members.map(mem => (
                <div key={mem.id} className="m-item">
                  <div className="m-item-head">
                    <b>{mem.display_name} — {mem.org_role}</b>
                    <span className={`m-badge ${mem.active ? 'ok' : 'danger'}`}>{mem.active ? 'Active' : 'Inactive'}</span>
                  </div>
                  <small>Account Role: {mem.account_role}{mem.zone_name ? ` · Zone: ${mem.zone_name}` : ''}</small>
                  {mem.responsibilities && <div style={{ fontSize: 12 }}>{mem.responsibilities}</div>}
                  {isAdmin && <button type="button" className="m-btn" style={{ justifySelf: 'start' }} onClick={() => toggleOrgMember(mem)}>{mem.active ? 'Deactivate' : 'Reactivate'}</button>}
                </div>
              ))}
              {!orgData.members.length && <div className="m-empty">No organizational roles assigned yet.</div>}
            </div>
          </div>
        </div>
      )}

      {!loading && tab === 'Bulk Control' && (
        <div className="mentor-card">
          <h3>Audited Bulk Student Operations</h3>
          <p className="m-sub">Requires explicit confirmation and logs every bulk change in the Audit Trail.</p>
          <form className="m-form" onSubmit={runBulkStudents} style={{ marginTop: 14 }}>
            <label className="span-2">Student IDs (comma-separated, e.g. 1, 2, 3)<input required value={bulkIds} onChange={e => setBulkIds(e.target.value)} placeholder="Available IDs shown in Students table"/></label>
            <label>New Admission Status<select value={bulkStatus} onChange={e => setBulkStatus(e.target.value)}><option value="">No change</option><option>Waiting List</option><option>Under Review</option><option>Approved</option><option>Declined</option></select></label>
            <label>Assign Zone (optional)<input value={bulkZone} onChange={e => setBulkZone(e.target.value)} placeholder="Leave blank for no change"/></label>
            <div className="span-2"><button className="m-btn primary" disabled={!isAdmin}><ClipboardCheck size={14}/> Run Confirmed Bulk Update</button></div>
          </form>
          {students.length > 0 && (
            <small className="m-muted" style={{ display: 'block', marginTop: 12 }}>
              Loaded student IDs: {students.slice(0, 20).map(s => `#${s.id} ${s.full_name}`).join(', ')}{students.length > 20 ? '…' : ''}
            </small>
          )}
          {bulkHistory.length > 0 && (
            <div style={{ display: 'grid', gap: 9, marginTop: 16 }}>
              <h4 style={{ margin: 0, fontSize: 13 }}>Submitted Bulk Updates</h4>
              {bulkHistory.map(item => (
                <div key={item.id} className="m-item">
                  <div className="m-item-head"><b>IDs: {item.ids}</b><span className="m-badge ok">Applied</span></div>
                  <small>{item.status ? `Status: ${item.status}` : 'Status unchanged'}{item.zone ? ` · Zone: ${item.zone}` : ''} · {new Date(item.at).toLocaleString()}</small>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {!loading && tab === 'Certificates' && (
        <div className="mentor-card">
          <h3>Issued & Revoked Contribution Certificates ({certs.length})</h3>
          <div className="m-table-wrap" style={{ marginTop: 12 }}>
            <table>
              <thead><tr><th>CERTIFICATE NO.</th><th>RECIPIENT</th><th>CONTRIBUTION #</th><th>STATUS</th><th>ISSUED</th></tr></thead>
              <tbody>
                {certs.map(c => (
                  <tr key={c.id}>
                    <td><b>{c.certificate_number}</b></td>
                    <td>{c.recipient_name}</td>
                    <td>#{c.contribution_id}</td>
                    <td><span className={`m-badge ${statusTone(c.status)}`}>{c.status}</span></td>
                    <td>{c.issued_at ? new Date(c.issued_at).toLocaleString() : '—'}</td>
                  </tr>
                ))}
                {!certs.length && <tr><td colSpan={5} className="empty">No verified certificates issued yet.</td></tr>}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {!loading && tab === 'Audit Logs' && isAdmin && (
        <div className="mentor-card">
          <div className="mentor-card-head">
            <div><h3>System Activity & Audit Logs</h3><p className="m-sub">Unified monitoring across governance, conversions, mentorship, and moderation.</p></div>
            <select value={auditCat} onChange={async e => { setAuditCat(e.target.value); const r = await api(`/admin/super/audit-logs?category=${e.target.value}`); setAuditLogs(r.events || []); }}>
              <option value="all">All Categories</option>
              <option value="governance">Governance & Exports</option>
              <option value="conversion">Alumni Conversions</option>
              <option value="mentorship">Mentorship Activity</option>
              <option value="moderation">Community Moderation</option>
            </select>
          </div>
          <div className="m-timeline">
            {auditLogs.map((ev, i) => (
              <div key={`${ev.source}-${i}`} className="m-timeline-item">
                <div className="m-item-head"><b>{ev.action.replaceAll('_', ' ')}</b><span className="m-badge teal">{ev.source} · {ev.target}</span></div>
                <small>{ev.actor} ({ev.actor_role}) · {ev.timestamp ? new Date(ev.timestamp).toLocaleString() : ''}</small>
                {ev.details && Object.keys(ev.details).length > 0 && <div style={{ fontSize: 11 }}>{JSON.stringify(ev.details)}</div>}
              </div>
            ))}
            {!auditLogs.length && <div className="m-empty">No audit events recorded yet.</div>}
          </div>
        </div>
      )}

      {!loading && tab === 'Settings' && isAdmin && (
        <div className="mentor-two-col">
          <div className="mentor-card">
            <h3>Platform Settings & Policies</h3>
            <form className="m-form" onSubmit={saveSetting} style={{ marginTop: 12 }}>
              <label className="span-2">Setting Key<input required value={settingKey} onChange={e => setSettingKey(e.target.value)}/></label>
              <label className="span-2">JSON Value<textarea rows={5} required value={settingJson} onChange={e => setSettingJson(e.target.value)}/></label>
              <div className="span-2"><button className="m-btn primary"><Settings size={14}/> Save Setting</button></div>
            </form>
          </div>
          <div className="mentor-card">
            <h3>Saved Settings ({settings.length})</h3>
            <div style={{ display: 'grid', gap: 8, marginTop: 12 }}>
              {settings.map(s => (
                <div key={s.key} className="m-item">
                  <b>{s.key}</b>
                  <pre style={{ fontSize: 11, margin: 0, whiteSpace: 'pre-wrap' }}>{JSON.stringify(s.value, null, 2)}</pre>
                </div>
              ))}
              {!settings.length && <div className="m-empty">No custom platform settings saved yet.</div>}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function MiniBarChart({ title, data = {} }) {
  const entries = Object.entries(data);
  const max = Math.max(1, ...entries.map(([, v]) => v));
  return (
    <div className="mentor-card">
      <h3>{title}</h3>
      <div style={{ display: 'grid', gap: 9, marginTop: 12 }}>
        {entries.map(([label, value]) => (
          <div key={label}>
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 11, marginBottom: 4 }}>
              <span>{label}</span><b>{value}</b>
            </div>
            <div className="m-progress"><i style={{ width: `${Math.round((value / max) * 100)}%` }}/></div>
          </div>
        ))}
        {!entries.length && <div className="m-empty">No recorded data yet.</div>}
      </div>
    </div>
  );
}

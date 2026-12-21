import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  BarChart3,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  History,
  MapPin,
  Plus,
  RefreshCw,
  ShieldCheck,
  UserCheck,
  Users,
} from 'lucide-react';
import { MentorshipShell, downloadAuthorizedFile, statusTone } from './MentorshipShared';

const REPORT_TYPES = [
  ['students', 'Student Directory'],
  ['alumni', 'Alumni Directory'],
  ['zones', 'Zone Reports'],
  ['batches', 'Academic Batch Reports'],
  ['conversions', 'Alumni Conversion Reports'],
  ['mentorship', 'Mentorship Reports'],
  ['contributions', 'Contribution Reports'],
  ['profile_completion', 'Profile Completion Reports'],
];

export function AdminUnifiedLifecycle({ api, user, students = [], alumni = [], setMessage, setError }) {
  const [tab, setTab] = useState('Overview');
  const [overview, setOverview] = useState(null);
  const [ovFilters, setOvFilters] = useState({ academic_year: '', department: '', zone: '', lifecycle_status: '' });
  const [zonesData, setZonesData] = useState({ zones: [], unregistered_student_zones: [] });
  const [zoneForm, setZoneForm] = useState({ name: '', code: '', description: '', status: 'Active' });
  const [assignZone, setAssignZone] = useState({ zone_id: '', student_id: '', alumni_id: '', reason: '' });
  const [anchors, setAnchors] = useState([]);
  const [anchorForm, setAnchorForm] = useState({ student_id: '', anchor_alumni_id: '', reason: '' });
  const [quality, setQuality] = useState(null);
  const [corrections, setCorrections] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [loading, setLoading] = useState(true);

  async function loadOverview(f = ovFilters) {
    const qs = new URLSearchParams(Object.entries(f).filter(([, v]) => v && v.trim())).toString();
    setOverview(await api(`/admin/lifecycle/overview${qs ? `?${qs}` : ''}`));
  }

  async function loadAll() {
    setLoading(true);
    try {
      const [, zd, an, dq, cr, al] = await Promise.all([
        loadOverview(),
        api('/admin/zones'),
        api('/anchors'),
        api('/admin/data-quality'),
        api('/data-corrections'),
        api('/admin/lifecycle/audit-logs'),
      ]);
      setZonesData(zd);
      setAnchors(an);
      setQuality(dq);
      setCorrections(cr);
      setAuditLogs(al);
    } catch (e) { setError(e.message); }
    finally { setLoading(false); }
  }

  useEffect(() => { loadAll(); }, []);

  async function createZone(e) {
    e.preventDefault();
    try {
      await api('/admin/zones', { method: 'POST', body: JSON.stringify(zoneForm) });
      setZoneForm({ name: '', code: '', description: '', status: 'Active' });
      setMessage('Zone created.');
      await loadAll();
    } catch (err) { setError(err.message); }
  }

  async function assignToZone(e) {
    e.preventDefault();
    if (!assignZone.zone_id) return setError('Select a zone.');
    try {
      await api(`/admin/zones/${assignZone.zone_id}/assign`, {
        method: 'POST',
        body: JSON.stringify({
          student_id: assignZone.student_id ? Number(assignZone.student_id) : null,
          alumni_id: assignZone.alumni_id ? Number(assignZone.alumni_id) : null,
          reason: assignZone.reason,
        }),
      });
      setAssignZone({ zone_id: '', student_id: '', alumni_id: '', reason: '' });
      setMessage('Member assigned to zone with audit history.');
      await loadAll();
    } catch (err) { setError(err.message); }
  }

  async function assignAnchor(e) {
    e.preventDefault();
    try {
      await api('/admin/anchors/assign', {
        method: 'POST',
        body: JSON.stringify({
          student_id: Number(anchorForm.student_id),
          anchor_alumni_id: Number(anchorForm.anchor_alumni_id),
          reason: anchorForm.reason,
        }),
      });
      setAnchorForm({ student_id: '', anchor_alumni_id: '', reason: '' });
      setMessage('Alumni Anchor assigned.');
      await loadAll();
    } catch (err) { setError(err.message); }
  }

  async function reviewCorrection(id, status) {
    const review_note = window.prompt(`Note for '${status}':`, '') || '';
    try {
      await api(`/admin/data-corrections/${id}`, { method: 'PATCH', body: JSON.stringify({ status, review_note }) });
      setMessage(`Data correction ${status}.`);
      await loadAll();
    } catch (err) { setError(err.message); }
  }

  async function runExport(type, fmt) {
    try {
      await downloadAuthorizedFile(`/admin/exports/${type}?format=${fmt}`, `maatram_${type}_report.${fmt}`);
      setMessage(`Exported ${type} (${fmt.toUpperCase()}).`);
    } catch (err) { setError(err.message); }
  }

  const tabs = [
    ['Overview', BarChart3], ['Zones', MapPin], ['Alumni Anchors', UserCheck],
    ['Data Quality', AlertTriangle], ['Exports', FileSpreadsheet], ['Audit Logs', History],
  ];

  const isAdmin = user.role === 'admin';

  return (
    <MentorshipShell
      eyebrow="UNIFIED LIFECYCLE COMMAND"
      title="Smart Directory, Zones & Governance"
      description="Monitor real database lifecycle metrics, manage Maatram zones and Alumni Anchors, audit data quality, and export authorized CSV, Excel, or PDF reports."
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

      {loading && <div className="mentor-card"><div className="m-empty">Loading unified lifecycle data...</div></div>}

      {!loading && tab === 'Overview' && overview && (
        <>
          <div className="mentor-card">
            <div className="m-filter-row">
              <input placeholder="Academic year" value={ovFilters.academic_year} onChange={e => setOvFilters({ ...ovFilters, academic_year: e.target.value })}/>
              <input placeholder="Department" value={ovFilters.department} onChange={e => setOvFilters({ ...ovFilters, department: e.target.value })}/>
              <input placeholder="Zone" value={ovFilters.zone} onChange={e => setOvFilters({ ...ovFilters, zone: e.target.value })}/>
              <select value={ovFilters.lifecycle_status} onChange={e => setOvFilters({ ...ovFilters, lifecycle_status: e.target.value })}>
                <option value="">All lifecycle stages</option>
                {['Applicant', 'Application Under Review', 'Approved', 'Active Student', 'Course Completed', 'Alumni Conversion Requested', 'Alumni Verification Pending', 'Alumni'].map(s => <option key={s}>{s}</option>)}
              </select>
              <button type="button" className="m-btn primary" onClick={() => loadOverview().catch(err => setError(err.message))}>Filter Metrics</button>
            </div>
          </div>

          <div className="mentor-kpi-grid">
            <div className="mentor-kpi"><div className="mentor-kpi-top">Total Applicants</div><strong>{overview.metrics.total_applicants}</strong><small>{overview.metrics.approved_students} approved</small></div>
            <div className="mentor-kpi"><div className="mentor-kpi-top">Active Students</div><strong>{overview.metrics.active_students}</strong><small>{overview.metrics.incomplete_profiles} incomplete profiles</small></div>
            <div className="mentor-kpi"><div className="mentor-kpi-top">Active Alumni</div><strong>{overview.metrics.total_active_alumni}</strong><small>{overview.metrics.alumni_memberships} association members</small></div>
            <div className="mentor-kpi"><div className="mentor-kpi-top">Alumni Conversions</div><strong>{overview.metrics.completed_conversions}</strong><small>{overview.metrics.pending_conversions} pending review</small></div>
            <div className="mentor-kpi"><div className="mentor-kpi-top">Active Mentorships</div><strong>{overview.metrics.active_mentorship_assignments}</strong><small>{overview.metrics.active_mentors} active mentors</small></div>
            <div className="mentor-kpi"><div className="mentor-kpi-top">Verified Contributions</div><strong>{overview.metrics.verified_contributions}</strong><small>Official verified records</small></div>
          </div>

          <div className="mentor-two-col">
            <BreakdownCard title="Students by Zone" data={overview.breakdowns.students_by_zone}/>
            <BreakdownCard title="Students by Department" data={overview.breakdowns.students_by_department}/>
            <BreakdownCard title="Students by Academic Year" data={overview.breakdowns.students_by_academic_year}/>
            <BreakdownCard title="Alumni by Graduation Year" data={overview.breakdowns.alumni_by_graduation_year}/>
          </div>
        </>
      )}

      {!loading && tab === 'Zones' && (
        <div style={{ display: 'grid', gap: 16 }}>
          {zonesData.unregistered_student_zones?.length > 0 && (
            <div className="mentor-card">
              <h3>Existing Zone Strings Found in Student Records</h3>
              <div className="m-chips" style={{ marginTop: 8 }}>
                {zonesData.unregistered_student_zones.map(name => (
                  <button key={name} type="button" className="m-chip-btn" onClick={() => setZoneForm({ name, code: name.replace(/[^A-Za-z0-9]/g, '').slice(0, 6).toUpperCase() || 'ZONE', description: 'Promoted from existing student records', status: 'Active' })}>
                    <Plus size={11}/> Register "{name}"
                  </button>
                ))}
              </div>
            </div>
          )}

          {isAdmin && (
            <div className="mentor-two-col">
              <div className="mentor-card">
                <h3>Create Zone</h3>
                <form className="m-form" onSubmit={createZone} style={{ marginTop: 10 }}>
                  <label>Zone Name<input required value={zoneForm.name} onChange={e => setZoneForm({ ...zoneForm, name: e.target.value })}/></label>
                  <label>Zone Code<input required value={zoneForm.code} onChange={e => setZoneForm({ ...zoneForm, code: e.target.value })}/></label>
                  <label className="span-2">Description<input value={zoneForm.description} onChange={e => setZoneForm({ ...zoneForm, description: e.target.value })}/></label>
                  <div className="span-2"><button className="m-btn primary">Create Zone</button></div>
                </form>
              </div>
              <div className="mentor-card">
                <h3>Assign Student / Alumni to Zone</h3>
                <form className="m-form" onSubmit={assignToZone} style={{ marginTop: 10 }}>
                  <label className="span-2">Zone<select required value={assignZone.zone_id} onChange={e => setAssignZone({ ...assignZone, zone_id: e.target.value })}><option value="">Select zone</option>{zonesData.zones.map(z => <option key={z.id} value={z.id}>{z.name} ({z.code})</option>)}</select></label>
                  <label>Student (optional)<select value={assignZone.student_id} onChange={e => setAssignZone({ ...assignZone, student_id: e.target.value })}><option value="">None</option>{students.map(s => <option key={s.id} value={s.id}>{s.full_name}</option>)}</select></label>
                  <label>Alumni (optional)<select value={assignZone.alumni_id} onChange={e => setAssignZone({ ...assignZone, alumni_id: e.target.value })}><option value="">None</option>{alumni.map(a => <option key={a.id} value={a.id}>{a.full_name}</option>)}</select></label>
                  <label className="span-2">Reason<input value={assignZone.reason} onChange={e => setAssignZone({ ...assignZone, reason: e.target.value })}/></label>
                  <div className="span-2"><button className="m-btn teal">Assign Member</button></div>
                </form>
              </div>
            </div>
          )}

          <div className="mentor-card">
            <h3>Managed Zones ({zonesData.zones.length})</h3>
            <div className="m-table-wrap" style={{ marginTop: 10 }}>
              <table>
                <thead><tr><th>ZONE</th><th>IN-CHARGE</th><th>STUDENTS</th><th>ALUMNI</th><th>MENTORSHIPS</th><th>CONTRIBUTIONS</th><th>STATUS</th></tr></thead>
                <tbody>
                  {zonesData.zones.map(z => (
                    <tr key={z.id}>
                      <td><b>{z.name}</b><small>{z.code}</small></td>
                      <td>{z.incharge_name || 'Unassigned'}</td>
                      <td>{z.students_count}</td><td>{z.alumni_count}</td>
                      <td>{z.active_mentorships}</td><td>{z.verified_contributions}</td>
                      <td><span className={`m-badge ${statusTone(z.status)}`}>{z.status}</span></td>
                    </tr>
                  ))}
                  {!zonesData.zones.length && <tr><td colSpan={7} className="empty">No managed zones created yet.</td></tr>}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {!loading && tab === 'Alumni Anchors' && (
        <div className="mentor-two-col">
          {isAdmin && (
            <div className="mentor-card">
              <h3>Assign Alumni Anchor</h3>
              <p className="m-sub">Reuses existing active mentorship assignment if the same student-alumni pair is already linked.</p>
              <form className="m-form" onSubmit={assignAnchor} style={{ marginTop: 12 }}>
                <label className="span-2">Student<select required value={anchorForm.student_id} onChange={e => setAnchorForm({ ...anchorForm, student_id: e.target.value })}><option value="">Select student</option>{students.map(s => <option key={s.id} value={s.id}>{s.full_name}</option>)}</select></label>
                <label className="span-2">Alumni Anchor<select required value={anchorForm.anchor_alumni_id} onChange={e => setAnchorForm({ ...anchorForm, anchor_alumni_id: e.target.value })}><option value="">Select alumni</option>{alumni.map(a => <option key={a.id} value={a.id}>{a.full_name}</option>)}</select></label>
                <label className="span-2">Reason<input value={anchorForm.reason} onChange={e => setAnchorForm({ ...anchorForm, reason: e.target.value })}/></label>
                <div className="span-2"><button className="m-btn primary">Assign Anchor</button></div>
              </form>
            </div>
          )}
          <div className="mentor-card">
            <h3>Active & Historical Anchor Assignments</h3>
            <div style={{ display: 'grid', gap: 9, marginTop: 12 }}>
              {anchors.map(a => (
                <div key={a.id} className="m-item">
                  <div className="m-item-head"><b>{a.student_name} ↔ {a.anchor_name}</b><span className={`m-badge ${statusTone(a.status)}`}>{a.status}</span></div>
                  {a.linked_mentorship_assignment_id && <small className="m-badge ok">Linked to Mentorship #{a.linked_mentorship_assignment_id}</small>}
                  {a.guidance_notes && <div style={{ fontSize: 12 }}>{a.guidance_notes}</div>}
                </div>
              ))}
              {!anchors.length && <div className="m-empty">No Alumni Anchor assignments yet.</div>}
            </div>
          </div>
        </div>
      )}

      {!loading && tab === 'Data Quality' && quality && (
        <div style={{ display: 'grid', gap: 16 }}>
          <div className="mentor-kpi-grid">
            <div className="mentor-kpi"><div className="mentor-kpi-top">Students w/ Issues</div><strong>{quality.summary.students_with_issues}</strong></div>
            <div className="mentor-kpi"><div className="mentor-kpi-top">Alumni &lt; 75%</div><strong>{quality.summary.alumni_below_75_percent}</strong></div>
            <div className="mentor-kpi"><div className="mentor-kpi-top">Duplicate Emails</div><strong>{quality.summary.potential_duplicate_student_emails}</strong><small>Read-only flag</small></div>
            <div className="mentor-kpi"><div className="mentor-kpi-top">Pending Corrections</div><strong>{quality.summary.pending_correction_requests}</strong></div>
          </div>
          <div className="m-badge warn">{quality.note}</div>
          <div className="mentor-two-col">
            <div className="mentor-card">
              <h3>Student Data Warnings</h3>
              <div style={{ display: 'grid', gap: 8, marginTop: 10, maxHeight: 340, overflowY: 'auto' }}>
                {quality.student_issues.map(s => (
                  <div key={s.id} className="m-item">
                    <div className="m-item-head"><b>#{s.id} {s.full_name}</b><span className="m-badge warn">{s.completion_percent}%</span></div>
                    <div className="m-chips">{s.issues.map(i => <span key={i} className="m-badge">{i}</span>)}</div>
                  </div>
                ))}
                {!quality.student_issues.length && <div className="m-empty">No data quality issues detected!</div>}
              </div>
            </div>
            <div className="mentor-card">
              <h3>Data Correction Requests</h3>
              <div style={{ display: 'grid', gap: 8, marginTop: 10 }}>
                {corrections.map(c => (
                  <div key={c.id} className="m-item">
                    <div className="m-item-head"><b>{c.entity_type} #{c.entity_id} · {c.field_name}</b><span className={`m-badge ${statusTone(c.status)}`}>{c.status}</span></div>
                    <small>{c.current_value || '(empty)'} → <b>{c.requested_value}</b></small>
                    <div style={{ fontSize: 12 }}>{c.reason}</div>
                    {isAdmin && c.status === 'Pending' && (
                      <div className="m-btn-row">
                        <button type="button" className="m-btn teal" onClick={() => reviewCorrection(c.id, 'Approved')}><CheckCircle2 size={13}/> Approve</button>
                        <button type="button" className="m-btn danger" onClick={() => reviewCorrection(c.id, 'Rejected')}>Reject</button>
                      </div>
                    )}
                  </div>
                ))}
                {!corrections.length && <div className="m-empty">No correction requests submitted.</div>}
              </div>
            </div>
          </div>
        </div>
      )}

      {!loading && tab === 'Exports' && (
        <div className="mentor-card">
          <h3>Authorized Multi-Format Exports</h3>
          <p className="m-sub" style={{ marginBottom: 14 }}>All exports exclude passwords/tokens, respect profile privacy, and are recorded in the Audit Log.</p>
          <div className="mentor-grid-auto">
            {REPORT_TYPES.map(([key, label]) => (
              <div key={key} className="m-item">
                <b>{label}</b>
                <div className="m-btn-row">
                  <button type="button" className="m-btn" onClick={() => runExport(key, 'csv')}><Download size={13}/> CSV</button>
                  <button type="button" className="m-btn teal" onClick={() => runExport(key, 'xlsx')}><FileSpreadsheet size={13}/> Excel</button>
                  <button type="button" className="m-btn primary" onClick={() => runExport(key, 'pdf')}><Download size={13}/> PDF</button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {!loading && tab === 'Audit Logs' && (
        <div className="mentor-card">
          <h3>Lifecycle Governance Audit Trail</h3>
          <div className="m-timeline" style={{ marginTop: 12 }}>
            {auditLogs.map(log => (
              <div key={log.id} className="m-timeline-item">
                <div className="m-item-head"><b>{log.action.replaceAll('_', ' ')}</b><span className="m-badge teal">{log.entity_type}</span></div>
                <small>{log.actor_name} ({log.actor_role}) · {log.created_at ? new Date(log.created_at).toLocaleString() : ''}</small>
                {Object.keys(log.details || {}).length > 0 && <div style={{ fontSize: 11 }}>{JSON.stringify(log.details)}</div>}
              </div>
            ))}
            {!auditLogs.length && <div className="m-empty">No governance audit events recorded yet.</div>}
          </div>
        </div>
      )}
    </MentorshipShell>
  );
}

function BreakdownCard({ title, data = {} }) {
  const entries = Object.entries(data);
  const max = Math.max(1, ...entries.map(([, v]) => v));
  return (
    <div className="mentor-card">
      <h3>{title}</h3>
      <div style={{ display: 'grid', gap: 10, marginTop: 12 }}>
        {entries.map(([label, value]) => (
          <div key={label}>
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 11, marginBottom: 4 }}>
              <span>{label}</span><b>{value}</b>
            </div>
            <div className="m-progress"><i style={{ width: `${Math.round((value / max) * 100)}%` }}/></div>
          </div>
        ))}
        {!entries.length && <div className="m-empty">No records available yet.</div>}
      </div>
    </div>
  );
}

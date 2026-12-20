import React, { useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  Bell,
  CheckCircle2,
  Database,
  Download,
  HardDrive,
  History,
  KeyRound,
  Lock,
  Palette,
  RefreshCw,
  RotateCcw,
  Settings,
  ShieldAlert,
  ShieldCheck,
  Wrench,
} from 'lucide-react';
import { MentorshipShell, downloadAuthorizedFile, statusTone } from './MentorshipShared';
import './Mentorship.css';
import './AdminSuper.css';

const SECTIONS = [
  ['Global Settings', Settings],
  ['Branding & Theme', Palette],
  ['Role & Permissions', KeyRound],
  ['Security Center', ShieldCheck],
  ['Session Management', Lock],
  ['System Health', Activity],
  ['Database Backup', Database],
  ['Database Restore', RotateCcw],
  ['Maintenance Mode', Wrench],
  ['Storage Management', HardDrive],
  ['Error Monitoring', ShieldAlert],
  ['System Alerts', Bell],
  ['Config History', History],
];

export function MaintenanceScreen({ message, startTime, endTime, onAdminSignOut }) {
  return (
    <div style={{ minHeight: '100vh', display: 'grid', placeItems: 'center', padding: 24, background: 'linear-gradient(135deg,#15120A,#184940)' }}>
      <div style={{ maxWidth: 520, width: '100%', background: '#fff', borderRadius: 28, padding: 36, textAlign: 'center', boxShadow: '0 30px 70px rgb(0 0 0 / 40%)' }}>
        <img src="/maatram-logo-4k.png" alt="Maatram Foundation" style={{ width: 64, height: 64, objectFit: 'contain', marginBottom: 14 }}/>
        <div className="eyebrow">SCHEDULED MAINTENANCE</div>
        <h2 style={{ font: '800 28px var(--font-heading, sans-serif)', margin: '8px 0 12px' }}>We’ll be right back</h2>
        <p style={{ color: '#3A352A', lineHeight: 1.6 }}>{message || 'MAATRAM is undergoing scheduled maintenance. Please check back shortly.'}</p>
        {(startTime || endTime) && <small style={{ display: 'block', color: '#544E42', fontSize: 12, marginBottom: 18 }}>{startTime ? `Start: ${startTime}` : ''} {endTime ? `· Expected End: ${endTime}` : ''}</small>}
        {onAdminSignOut && <button type="button" className="primary-btn" onClick={onAdminSignOut}>Return to Sign In</button>}
      </div>
    </div>
  );
}

export function SystemControlCenter({ api, setMessage, setError }) {
  const [tab, setTab] = useState('Global Settings');
  const [loading, setLoading] = useState(true);
  const [settingsPack, setSettingsPack] = useState({ settings: {}, history: [] });
  const [rbac, setRbac] = useState({ permission_matrix: {}, users: [] });
  const [security, setSecurity] = useState(null);
  const [sessions, setSessions] = useState([]);
  const [health, setHealth] = useState(null);
  const [backups, setBackups] = useState([]);
  const [restores, setRestores] = useState([]);
  const [storage, setStorage] = useState(null);
  const [errors, setErrors] = useState([]);
  const [alerts, setAlerts] = useState([]);

  async function loadAll() {
    setLoading(true);
    try {
      const [sp, rb, sec, ses, h, bk, rs, st, er, al] = await Promise.all([
        api('/admin/system/settings'),
        api('/admin/system/rbac'),
        api('/admin/system/security/overview'),
        api('/system/sessions'),
        api('/admin/system/health'),
        api('/admin/system/backups'),
        api('/admin/system/restores'),
        api('/admin/system/storage'),
        api('/admin/system/errors'),
        api('/admin/system/alerts'),
      ]);
      setSettingsPack(sp);
      setRbac(rb);
      setSecurity(sec);
      setSessions(ses);
      setHealth(h);
      setBackups(bk);
      setRestores(rs);
      setStorage(st);
      setErrors(er);
      setAlerts(al);
    } catch (e) { setError(e.message); }
    finally { setLoading(false); }
  }

  useEffect(() => { loadAll(); }, []);

  async function saveSection(section, values) {
    try {
      await api(`/admin/system/settings/${section}`, { method: 'PUT', body: JSON.stringify(values) });
      setMessage(`Saved ${section} settings.`);
      await loadAll();
    } catch (err) { setError(err.message); }
  }

  function updateLocal(section, key, value) {
    setSettingsPack(prev => ({
      ...prev,
      settings: {
        ...prev.settings,
        [section]: { ...(prev.settings[section] || {}), [key]: value },
      },
    }));
  }

  async function changeRole(u, role) {
    if (!window.confirm(`Confirm changing ${u.display_name}'s role from ${u.role} to ${role}?`)) return;
    try {
      await api(`/admin/system/users/${u.id}/role`, { method: 'POST', body: JSON.stringify({ role, confirmed: true, reason: 'Admin Security Center update' }) });
      setMessage(`Updated ${u.display_name} to ${role}.`);
      await loadAll();
    } catch (err) { setError(err.message); }
  }

  async function toggleActive(u) {
    if (!window.confirm(`Confirm ${u.active ? 'deactivating' : 'activating'} ${u.display_name}?`)) return;
    try {
      await api(`/admin/system/users/${u.id}/active`, { method: 'PATCH', body: JSON.stringify({ active: !u.active, confirmed: true, reason: 'Admin Security Center' }) });
      setMessage(`Account ${u.active ? 'deactivated' : 'activated'}.`);
      await loadAll();
    } catch (err) { setError(err.message); }
  }

  async function revokeSession(id) {
    try {
      await api(`/system/sessions/${id}/revoke`, { method: 'POST' });
      setMessage('Session revoked.');
      await loadAll();
    } catch (err) { setError(err.message); }
  }

  async function createBackup() {
    try {
      const b = await api('/admin/system/backups', { method: 'POST' });
      setMessage(`Backup created (${b.rows_count} rows, SHA-256 verified).`);
      await loadAll();
    } catch (err) { setError(err.message); }
  }

  async function verifyBackup(id) {
    try {
      const v = await api(`/admin/system/backups/${id}/verify`);
      setMessage(v.integrity_valid ? 'Backup SHA-256 integrity VALID.' : 'WARNING: Integrity check FAILED!');
    } catch (err) { setError(err.message); }
  }

  async function runRestoreValidation(id) {
    const confirmation = window.prompt("CAUTION: Always verify backups before restoring.\nType RESTORE BACKUP to validate integrity and create a pre-restore safety snapshot:");
    if (!confirmation) return;
    try {
      const r = await api(`/admin/system/backups/${id}/restore`, { method: 'POST', body: JSON.stringify({ confirmation, reason: 'Admin restore validation' }) });
      setMessage(r.message);
      await loadAll();
    } catch (err) { setError(err.message); }
  }

  async function resolveItem(kind, id, status) {
    const resolution_note = window.prompt(`Resolution note for ${status}:`, '') || '';
    try {
      await api(`/admin/system/${kind}/${id}`, { method: 'PATCH', body: JSON.stringify({ status, resolution_note }) });
      setMessage(`Marked ${status}.`);
      await loadAll();
    } catch (err) { setError(err.message); }
  }

  const s = settingsPack.settings || {};
  const general = s.general || {};
  const branding = s.branding || {};
  const notifications = s.notifications || {};
  const configuration = s.configuration || {};
  const maintenance = s.maintenance || {};

  return (
    <MentorshipShell
      eyebrow="ENTERPRISE SYSTEM CONTROL CENTER"
      title="Global Settings, Security & Reliability"
      description="Manage official MAATRAM configuration, roles, active sessions, live MySQL health, SHA-256 backups, maintenance mode, storage usage, errors, and system alerts."
      icon={ShieldCheck}
    >
      <div className="mentor-tabs" role="tablist">
        {SECTIONS.map(([label, Icon]) => (
          <button key={label} type="button" role="tab" aria-selected={tab === label} className={`mentor-tab ${tab === label ? 'is-active' : ''}`} onClick={() => setTab(label)}>
            <Icon size={14}/> {label}
          </button>
        ))}
        <button type="button" className="mentor-tab" style={{ marginLeft: 'auto' }} onClick={loadAll}><RefreshCw size={14}/> Refresh</button>
      </div>

      {loading && <div className="mentor-card"><div className="m-empty">Loading enterprise control center...</div></div>}

      {!loading && tab === 'Global Settings' && (
        <div className="mentor-two-col">
          <div className="mentor-card">
            <h3>General Platform Settings</h3>
            <div className="m-form" style={{ marginTop: 12 }}>
              <label>Platform Name<input value={general.platform_name || ''} onChange={e => updateLocal('general', 'platform_name', e.target.value)}/></label>
              <label>Organization Name<input value={general.organization_name || ''} onChange={e => updateLocal('general', 'organization_name', e.target.value)}/></label>
              <label className="span-2">Description<input value={general.platform_description || ''} onChange={e => updateLocal('general', 'platform_description', e.target.value)}/></label>
              <label>Contact Email<input value={general.contact_email || ''} onChange={e => updateLocal('general', 'contact_email', e.target.value)}/></label>
              <label>Support Contact<input value={general.support_contact || ''} onChange={e => updateLocal('general', 'support_contact', e.target.value)}/></label>
              <label>Academic Year<input value={general.academic_year || ''} onChange={e => updateLocal('general', 'academic_year', e.target.value)}/></label>
              <label>Default Time Zone<input value={general.default_timezone || ''} onChange={e => updateLocal('general', 'default_timezone', e.target.value)}/></label>
              <label>Date Format<input value={general.date_format || ''} onChange={e => updateLocal('general', 'date_format', e.target.value)}/></label>
              <label>Default Profile Visibility<select value={general.default_profile_visibility || 'Private Profile'} onChange={e => updateLocal('general', 'default_profile_visibility', e.target.value)}><option>Private Profile</option><option>Admin and Core Team Only</option><option>Public to Alumni Community</option></select></label>
              <label className="span-2" style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <input type="checkbox" style={{ width: 'auto' }} checked={Boolean(general.public_registration_enabled)} onChange={e => updateLocal('general', 'public_registration_enabled', e.target.checked)}/>
                Allow public student registration
              </label>
              <div className="span-2"><button type="button" className="m-btn primary" onClick={() => saveSection('general', general)}>Save General Settings</button></div>
            </div>
          </div>
          <div style={{ display: 'grid', gap: 16 }}>
            <div className="mentor-card">
              <h3>Notification Policies</h3>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10, marginTop: 12 }}>
                {Object.entries(notifications).map(([k, v]) => (
                  <label key={k} style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12, fontWeight: 700 }}>
                    <input type="checkbox" checked={Boolean(v)} onChange={e => updateLocal('notifications', k, e.target.checked)}/>
                    {k.replaceAll('_', ' ')}
                  </label>
                ))}
              </div>
              <button type="button" className="m-btn teal" style={{ marginTop: 12 }} onClick={() => saveSection('notifications', notifications)}>Save Notification Settings</button>
            </div>
            <div className="mentor-card">
              <h3>System Configuration Limits</h3>
              <div className="m-form" style={{ marginTop: 12 }}>
                <label>Max Upload (MB)<input type="number" min="1" max="50" value={configuration.max_upload_mb ?? 5} onChange={e => updateLocal('configuration', 'max_upload_mb', Number(e.target.value))}/></label>
                <label>Session Hours<input type="number" min="1" max="72" value={configuration.session_hours ?? 8} onChange={e => updateLocal('configuration', 'session_hours', Number(e.target.value))}/></label>
                <label>Default Page Size<input type="number" min="5" max="100" value={configuration.default_page_size ?? 12} onChange={e => updateLocal('configuration', 'default_page_size', Number(e.target.value))}/></label>
                <label>Backup Retention Count<input type="number" min="1" max="100" value={configuration.backup_retention_count ?? 10} onChange={e => updateLocal('configuration', 'backup_retention_count', Number(e.target.value))}/></label>
                <div className="span-2"><button type="button" className="m-btn primary" onClick={() => saveSection('configuration', configuration)}>Save Configuration</button></div>
              </div>
            </div>
          </div>
        </div>
      )}

      {!loading && tab === 'Branding & Theme' && (
        <div className="mentor-two-col">
          <div className="mentor-card">
            <h3>Official MAATRAM Branding</h3>
            <p className="m-sub">Hex colors and safe paths only — scripts and unsafe CSS are blocked server-side.</p>
            <div className="m-form" style={{ marginTop: 12 }}>
              <label>Logo Path<input value={branding.logo_path || '/maatram-logo-4k.png'} onChange={e => updateLocal('branding', 'logo_path', e.target.value)}/></label>
              <label>Default Theme<select value={branding.default_theme || 'light'} onChange={e => updateLocal('branding', 'default_theme', e.target.value)}><option value="light">Light</option><option value="dark">Dark</option></select></label>
              <label>Primary Gold<input type="color" value={branding.primary_color || '#F4D21F'} onChange={e => updateLocal('branding', 'primary_color', e.target.value)}/></label>
              <label>Accent Teal<input type="color" value={branding.accent_teal || '#1F7A6B'} onChange={e => updateLocal('branding', 'accent_teal', e.target.value)}/></label>
              <label className="span-2">Login Tagline<input value={branding.login_tagline || ''} onChange={e => updateLocal('branding', 'login_tagline', e.target.value)}/></label>
              <label className="span-2">Certificate Footer<input value={branding.certificate_footer || ''} onChange={e => updateLocal('branding', 'certificate_footer', e.target.value)}/></label>
              <div className="span-2"><button type="button" className="m-btn primary" onClick={() => saveSection('branding', branding)}>Apply Branding</button></div>
            </div>
          </div>
          <div className="mentor-card">
            <h3>Live Branding Preview</h3>
            <div style={{ marginTop: 14, borderRadius: 20, padding: 24, color: '#fff', background: `linear-gradient(130deg, ${branding.ink_color || '#15120A'}, ${branding.accent_teal || '#1F7A6B'})` }}>
              <img src={branding.logo_path || '/maatram-logo-4k.png'} alt="Preview" style={{ width: 44, height: 44, objectFit: 'contain' }}/>
              <h3 style={{ color: branding.primary_color || '#F4D21F', margin: '10px 0 4px' }}>{general.platform_name || 'Maatram Platform'}</h3>
              <p style={{ margin: 0, fontSize: 12 }}>{branding.login_tagline || 'Every student story, connected.'}</p>
            </div>
          </div>
        </div>
      )}

      {!loading && tab === 'Role & Permissions' && (
        <div style={{ display: 'grid', gap: 16 }}>
          <div className="mentor-card">
            <h3>Role Permission Matrix</h3>
            <div className="mentor-grid-auto" style={{ marginTop: 12 }}>
              {Object.entries(rbac.permission_matrix || {}).map(([role, perms]) => (
                <div key={role} className="m-item">
                  <b>{role.toUpperCase()}</b>
                  <div className="m-chips">{perms.map(p => <span key={p} className="m-badge teal">{p.replaceAll('_', ' ')}</span>)}</div>
                </div>
              ))}
            </div>
          </div>
          <div className="mentor-card">
            <h3>User Accounts & Role Controls</h3>
            <div className="m-table-wrap" style={{ marginTop: 10 }}>
              <table>
                <thead><tr><th>USER</th><th>CURRENT ROLE</th><th>ORG ROLES</th><th>STATUS</th><th>ACTIONS</th></tr></thead>
                <tbody>
                  {(rbac.users || []).map(u => (
                    <tr key={u.id}>
                      <td><b>{u.display_name}</b><small>{u.username}</small></td>
                      <td>
                        <select value={u.role} onChange={e => changeRole(u, e.target.value)}>
                          {['student', 'alumni', 'core', 'admin'].map(r => <option key={r} value={r}>{r}</option>)}
                        </select>
                      </td>
                      <td>{(u.org_roles || []).join(', ') || '—'}</td>
                      <td><span className={`m-badge ${u.active ? 'ok' : 'danger'}`}>{u.active ? 'Active' : 'Inactive'}</span></td>
                      <td><button type="button" className="m-btn" onClick={() => toggleActive(u)}>{u.active ? 'Deactivate' : 'Activate'}</button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {!loading && tab === 'Security Center' && security && (
        <div style={{ display: 'grid', gap: 16 }}>
          <div className="mentor-kpi-grid">
            <div className="mentor-kpi"><div className="mentor-kpi-top">Environment</div><strong>{security.configuration_status.environment}</strong><small>Session secret: {security.configuration_status.strong_session_secret_configured ? 'Configured ✓' : 'Dev ephemeral'}</small></div>
            <div className="mentor-kpi"><div className="mentor-kpi-top">Active Sessions</div><strong>{security.counts.active_sessions}</strong><small>Password hash: {security.configuration_status.password_hashing}</small></div>
            <div className="mentor-kpi"><div className="mentor-kpi-top">Failed Logins</div><strong>{security.counts.failed_logins_recorded}</strong><small>Recorded attempts</small></div>
            <div className="mentor-kpi"><div className="mentor-kpi-top">Inactive Accounts</div><strong>{security.counts.inactive_accounts}</strong><small>{security.counts.security_events_total} total security events</small></div>
          </div>
          <div className="mentor-card">
            <h3>Recent Security Events</h3>
            <div className="m-timeline" style={{ marginTop: 12 }}>
              {(security.recent_events || []).map(ev => (
                <div key={ev.id} className="m-timeline-item">
                  <div className="m-item-head"><b>{ev.event_type.replaceAll('_', ' ')}</b><span className={`m-badge ${statusTone(ev.severity === 'warning' ? 'pending' : 'ok')}`}>{ev.severity} · {ev.outcome}</span></div>
                  <small>{ev.actor_username || 'system'} · {ev.created_at ? new Date(ev.created_at).toLocaleString() : ''}</small>
                </div>
              ))}
              {!(security.recent_events || []).length && <div className="m-empty">No security events recorded yet.</div>}
            </div>
          </div>
        </div>
      )}

      {!loading && tab === 'Session Management' && (
        <div className="mentor-card">
          <h3>Active & Historical Sessions (Hashed Tokens Only)</h3>
          <div className="m-table-wrap" style={{ marginTop: 12 }}>
            <table>
              <thead><tr><th>USER</th><th>STATUS</th><th>CREATED</th><th>LAST ACTIVITY</th><th>ACTION</th></tr></thead>
              <tbody>
                {sessions.map(ses => (
                  <tr key={ses.id}>
                    <td><b>{ses.user_name}</b><small>User #{ses.user_id}</small></td>
                    <td><span className={`m-badge ${statusTone(ses.status)}`}>{ses.status}</span></td>
                    <td>{ses.created_at ? new Date(ses.created_at).toLocaleString() : '—'}</td>
                    <td>{ses.last_activity ? new Date(ses.last_activity).toLocaleString() : '—'}</td>
                    <td>{ses.status === 'Active' && <button type="button" className="m-btn danger" onClick={() => revokeSession(ses.id)}>Revoke</button>}</td>
                  </tr>
                ))}
                {!sessions.length && <tr><td colSpan={5} className="empty">No tracked sessions yet (new logins are automatically recorded).</td></tr>}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {!loading && tab === 'System Health' && health && (
        <div className="mentor-kpi-grid">
          <div className="mentor-kpi"><div className="mentor-kpi-top">Backend API</div><strong>{health.backend_status}</strong><small>v{health.application_version} · FastAPI {health.fastapi_version}</small></div>
          <div className="mentor-kpi"><div className="mentor-kpi-top">Database</div><strong>{health.database_status}</strong><small>{health.database_dialect} · {health.database_latency_ms} ms</small></div>
          <div className="mentor-kpi"><div className="mentor-kpi-top">DB Size / Tables</div><strong>{health.database_size_mb != null ? `${health.database_size_mb} MB` : 'N/A'}</strong><small>{health.tables_count} tables</small></div>
          <div className="mentor-kpi"><div className="mentor-kpi-top">Uptime</div><strong>{Math.floor(health.uptime_seconds / 60)}m</strong><small>Python {health.python_version}</small></div>
          <div className="mentor-kpi"><div className="mentor-kpi-top">Active Users</div><strong>{health.active_users_total}</strong><small>{health.active_sessions} active sessions</small></div>
          <div className="mentor-kpi"><div className="mentor-kpi-top">Open Errors</div><strong>{health.open_errors}</strong><small>{health.open_alerts} open alerts</small></div>
        </div>
      )}

      {!loading && (tab === 'Database Backup' || tab === 'Database Restore') && (
        <div className="mentor-card">
          <div className="mentor-card-head">
            <div><h3>{tab === 'Database Backup' ? 'Database Backups (SHA-256 Verified)' : 'Safe Restore Validation Center'}</h3><p className="m-sub">Stored outside public frontend folders in backend/backups/ (gitignored). Restore always creates a pre-restore safety snapshot first.</p></div>
            {tab === 'Database Backup' && <button type="button" className="m-btn primary" onClick={createBackup}><Database size={14}/> Create Manual Backup</button>}
          </div>
          <div className="m-table-wrap">
            <table>
              <thead><tr><th>FILE</th><th>TYPE</th><th>ROWS / SIZE</th><th>CHECKSUM</th><th>ACTIONS</th></tr></thead>
              <tbody>
                {backups.map(b => (
                  <tr key={b.id}>
                    <td><b>{b.file_name}</b><small>{b.created_by} · {b.created_at ? new Date(b.created_at).toLocaleString() : ''}</small></td>
                    <td>{b.backup_type}</td>
                    <td>{b.rows_count} rows<small>{(b.size_bytes / 1024).toFixed(1)} KB</small></td>
                    <td><small style={{ fontFamily: 'monospace' }}>{b.sha256_checksum.slice(0, 14)}…</small></td>
                    <td>
                      <div className="m-btn-row">
                        <button type="button" className="m-btn" onClick={() => verifyBackup(b.id)}><CheckCircle2 size={13}/> Verify</button>
                        <button type="button" className="m-btn teal" onClick={() => downloadAuthorizedFile(`/admin/system/backups/${b.id}/download`, b.file_name).catch(e => setError(e.message))}><Download size={13}/> Download</button>
                        {tab === 'Database Restore' && <button type="button" className="m-btn danger" onClick={() => runRestoreValidation(b.id)}>Validate Restore</button>}
                      </div>
                    </td>
                  </tr>
                ))}
                {!backups.length && <tr><td colSpan={5} className="empty">No backups created yet.</td></tr>}
              </tbody>
            </table>
          </div>
          {tab === 'Database Restore' && restores.length > 0 && (
            <div style={{ marginTop: 16 }}>
              <h4>Restore History</h4>
              <div className="m-timeline">{restores.map(r => <div key={r.id} className="m-timeline-item"><b>Backup #{r.backup_id} — {r.status}</b><div style={{ fontSize: 12 }}>{r.details}</div><small>{r.performed_by}</small></div>)}</div>
            </div>
          )}
        </div>
      )}

      {!loading && tab === 'Maintenance Mode' && (
        <div className="mentor-card">
          <div className="mentor-card-head">
            <div><h3>Live Maintenance Mode Control</h3><p className="m-sub">Enforced in FastAPI middleware (HTTP 503 for non-admin API calls) AND React UI.</p></div>
            <span className={`m-badge ${maintenance.enabled ? 'danger' : 'ok'}`}>{maintenance.enabled ? 'MAINTENANCE ACTIVE' : 'PLATFORM ONLINE'}</span>
          </div>
          <div className="m-form">
            <label className="span-2" style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <input type="checkbox" style={{ width: 'auto' }} checked={Boolean(maintenance.enabled)} onChange={e => updateLocal('maintenance', 'enabled', e.target.checked)}/>
              Enable Maintenance Mode
            </label>
            <label className="span-2">Maintenance Message<textarea rows={3} value={maintenance.message || ''} onChange={e => updateLocal('maintenance', 'message', e.target.value)}/></label>
            <label>Start Time<input value={maintenance.start_time || ''} onChange={e => updateLocal('maintenance', 'start_time', e.target.value)} placeholder="e.g., 2026-12-22 22:00 IST"/></label>
            <label>End Time<input value={maintenance.end_time || ''} onChange={e => updateLocal('maintenance', 'end_time', e.target.value)} placeholder="e.g., 2026-12-22 23:00 IST"/></label>
            <div className="span-2"><button type="button" className="m-btn primary" onClick={() => saveSection('maintenance', maintenance)}>Update Maintenance Mode</button></div>
          </div>
        </div>
      )}

      {!loading && tab === 'Storage Management' && storage && (
        <div className="mentor-card">
          <div className="mentor-card-head"><div><h3>Protected Database Storage ({storage.total_mb} MB)</h3><p className="m-sub">{storage.note}</p></div></div>
          <div className="mentor-grid-auto">
            {storage.categories.map(c => (
              <div key={c.name} className="m-item">
                <b>{c.name}</b>
                <strong style={{ fontSize: 20 }}>{(c.bytes / 1024).toFixed(1)} KB</strong>
                <small>{c.files} stored file{c.files === 1 ? '' : 's'}</small>
              </div>
            ))}
          </div>
        </div>
      )}

      {!loading && tab === 'Error Monitoring' && (
        <div className="mentor-card">
          <h3>Sanitized Error Monitoring</h3>
          <div style={{ display: 'grid', gap: 8, marginTop: 12 }}>
            {errors.map(er => (
              <div key={er.id} className="m-item">
                <div className="m-item-head"><b>[{er.category}] {er.summary}</b><span className={`m-badge ${statusTone(er.status === 'Open' ? 'urgent' : 'ok')}`}>{er.status}</span></div>
                <small>{er.path || '—'} · {er.created_at ? new Date(er.created_at).toLocaleString() : ''}</small>
                {er.status === 'Open' && <div className="m-btn-row"><button type="button" className="m-btn teal" onClick={() => resolveItem('errors', er.id, 'Resolved')}>Mark Resolved</button></div>}
              </div>
            ))}
            {!errors.length && <div className="m-empty">No errors logged.</div>}
          </div>
        </div>
      )}

      {!loading && tab === 'System Alerts' && (
        <div className="mentor-card">
          <h3>System Alerts</h3>
          <div style={{ display: 'grid', gap: 8, marginTop: 12 }}>
            {alerts.map(al => (
              <div key={al.id} className="m-item">
                <div className="m-item-head"><b>{al.title}</b><span className={`m-badge ${statusTone(al.status === 'Open' ? 'urgent' : 'ok')}`}>{al.severity} · {al.status}</span></div>
                <div style={{ fontSize: 12 }}>{al.description}</div>
                {al.status === 'Open' && <div className="m-btn-row"><button type="button" className="m-btn teal" onClick={() => resolveItem('alerts', al.id, 'Resolved')}>Resolve</button></div>}
              </div>
            ))}
            {!alerts.length && <div className="m-empty">No active system alerts.</div>}
          </div>
        </div>
      )}

      {!loading && tab === 'Config History' && (
        <div className="mentor-card">
          <h3>Configuration Change History</h3>
          <div className="m-timeline" style={{ marginTop: 12 }}>
            {(settingsPack.history || []).map(h => (
              <div key={h.id} className="m-timeline-item">
                <b>Updated {h.setting_key}</b>
                <small>{h.changed_by} · {h.created_at ? new Date(h.created_at).toLocaleString() : ''}</small>
              </div>
            ))}
            {!(settingsPack.history || []).length && <div className="m-empty">No configuration changes recorded yet.</div>}
          </div>
        </div>
      )}
    </MentorshipShell>
  );
}

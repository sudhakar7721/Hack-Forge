import React, { useEffect, useMemo, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import {
  AlertTriangle,
  ArrowUpDown,
  Building2,
  CheckCircle2,
  ChevronDown,
  GraduationCap,
  RefreshCw,
  Search,
  ShieldCheck,
  Users,
  X,
} from 'lucide-react';
import { AnimatedCounter, Floating3DIcon, Premium3DCard } from '../components/motion';
import './CollegeZoneAllocation.css';

function Metric({ icon: Icon, label, value, note }) {
  return (
    <Premium3DCard as="article" className="cza-metric">
      <span className="cza-metric-icon"><Floating3DIcon><Icon size={18} /></Floating3DIcon></span>
      <span className="cza-metric-label">{label}</span>
      <strong><AnimatedCounter value={value ?? 0} /></strong>
      <small>{note}</small>
    </Premium3DCard>
  );
}

export default function CollegeZoneAllocation({ api, setError, setMessage }) {
  const [preview, setPreview] = useState(null);
  const [loading, setLoading] = useState(true);
  const [applying, setApplying] = useState(false);
  const [search, setSearch] = useState('');
  const [zoneFilter, setZoneFilter] = useState('');
  const [sortBy, setSortBy] = useState('name');
  const [showConfirmation, setShowConfirmation] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const [pageError, setPageError] = useState('');
  const [appliedResult, setAppliedResult] = useState(null);
  const [selectedCollege, setSelectedCollege] = useState('');

  async function loadPreview() {
    setLoading(true);
    setPageError('');
    try {
      setPreview(await api('/admin/college-zone-allocation/preview'));
    } catch (error) {
      setPageError(error.message);
      setError(error.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadPreview();
  }, []);

  const colleges = useMemo(() => {
    const term = search.trim().toLocaleLowerCase();
    const filtered = (preview?.colleges || []).filter(college => {
      const matchesSearch = !term || college.college.toLocaleLowerCase().includes(term);
      const matchesZone = !zoneFilter || college.assigned_zone === zoneFilter;
      return matchesSearch && matchesZone;
    });
    const sorted = [...filtered];
    if (sortBy === 'members_desc') sorted.sort((a, b) => b.total_members - a.total_members || a.college.localeCompare(b.college));
    if (sortBy === 'members_asc') sorted.sort((a, b) => a.total_members - b.total_members || a.college.localeCompare(b.college));
    if (sortBy === 'name') sorted.sort((a, b) => a.college.localeCompare(b.college));
    return sorted;
  }, [preview, search, zoneFilter, sortBy]);

  async function applyApprovedAllocation() {
    if (!confirmed || !preview?.preview_id || applying) return;
    setApplying(true);
    setPageError('');
    try {
      const result = await api('/admin/college-zone-allocation/apply', {
        method: 'POST',
        body: JSON.stringify({
          preview_id: preview.preview_id,
          confirmed: true,
          reason: 'Reviewed and approved in College Zone Allocation',
        }),
      });
      setAppliedResult(result);
      setShowConfirmation(false);
      setConfirmed(false);
      setMessage('College-wise zone allocation applied after backup and integrity checks.');
      await loadPreview();
    } catch (error) {
      setPageError(error.message);
      setError(error.message);
    } finally {
      setApplying(false);
    }
  }

  const summary = preview?.summary || {};
  const unassigned = preview?.unassigned_records || [];
  const conflicts = preview?.conflicts || [];
  const nameVariations = preview?.name_variations || [];
  const applied = appliedResult || (preview?.applied ? preview : null);
  const selectedCollegeDetails = (preview?.colleges || []).find(college => college.college === selectedCollege);
  const selectedCollegeVariations = nameVariations.filter(variation => variation.colleges.includes(selectedCollege));

  return (
    <section className="cza-page">
      <div className="cza-intro">
        <div>
          <span className="cza-eyebrow">ADMIN · DATA INTEGRITY</span>
          <h2>College Zone Allocation</h2>
          <p>Keep each college community together and balance its known student and alumni membership across the four verified zones.</p>
        </div>
        <button type="button" className="cza-refresh" onClick={loadPreview} disabled={loading || applying}>
          <RefreshCw size={15} className={loading ? 'cza-spin' : ''} />
          Generate / refresh proposal
        </button>
      </div>

      <div className="cza-safety-note" role="status">
        <ShieldCheck size={18} />
        <span><b>Preview only.</b> Nothing changes until an administrator reviews this exact proposal and approves it. A full backup is created outside the repository before any write.</span>
      </div>

      {applied && (
        <div className="cza-success-note" role="status">
          <CheckCircle2 size={18} />
          <span>Allocation applied and verified. Backup: <b>{applied.backup?.file_name || 'completed'}</b></span>
        </div>
      )}

      {pageError && (
        <div className="cza-alert cza-alert-error" role="alert">
          <AlertTriangle size={18} />
          <div><b>Unable to complete the request</b><p>{pageError}</p></div>
        </div>
      )}

      {loading && !preview ? (
        <div className="cza-loading">Loading current database allocation…</div>
      ) : preview ? (
        <>
          <div className="cza-metrics">
            <Metric icon={Building2} label="Total colleges" value={summary.total_colleges} note={`${summary.assignable_colleges || 0} in this proposal`} />
            <Metric icon={GraduationCap} label="Total students" value={summary.total_students} note={`${summary.assignable_students || 0} assigned by college`} />
            <Metric icon={Users} label="Total alumni" value={summary.total_alumni} note={`${summary.assignable_alumni || 0} linked to a college`} />
            <Metric icon={Users} label="Total members" value={summary.total_members} note="Students + alumni" />
            <Metric icon={ShieldCheck} label="Total zones" value={summary.total_zones} note="Verified in-charges preserved" />
            <Metric icon={Building2} label="Unassigned colleges" value={summary.unassigned_colleges} note="No safe zone proposal available" />
            <Metric icon={AlertTriangle} label="Assignment conflicts" value={summary.conflict_count} note="Existing records need review" />
          </div>

          {preview.validation_errors?.length > 0 && (
            <div className="cza-alert cza-alert-error" role="alert">
              <AlertTriangle size={18} />
              <div><b>Allocation is blocked</b>{preview.validation_errors.map(issue => <p key={issue}>{issue}</p>)}</div>
            </div>
          )}

          {unassigned.length > 0 && (
            <div className="cza-alert cza-alert-warning">
              <AlertTriangle size={18} />
              <div>
                <b>{unassigned.length} records will remain unassigned</b>
                <p>College information is missing or cannot be verified. No zone will be guessed for these records.</p>
              </div>
            </div>
          )}

          {nameVariations.length > 0 && (
            <details className="cza-alert cza-alert-warning cza-variation-alert">
              <summary><AlertTriangle size={18} /><b>{nameVariations.length} possible college name variation(s) need review</b></summary>
              <div>
                <p>Names are shown for admin review only. Similar names were not merged automatically.</p>
                <ul>
                  {nameVariations.map(variation => (
                    <li key={variation.college_keys.join('|')}>
                      <b>{variation.colleges.join(' / ')}</b>
                      <span>{variation.variants.map(item => `${item.name} (${item.records})`).join(' · ')}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </details>
          )}

          <section className="cza-section">
            <div className="cza-section-heading">
              <div>
                <span className="cza-eyebrow">PROPOSED DISTRIBUTION</span>
                <h3>Four zones · 2–3 colleges each</h3>
                <p>Counts include records with a verified college relationship. Unlinked alumni remain outside the proposal.</p>
              </div>
            </div>
            <div className="cza-zone-grid">
              {(preview.zones || []).map(zone => (
                <Premium3DCard as="article" className="cza-zone-card" key={zone.id}>
                  <div className="cza-zone-topline">
                    <span className="cza-zone-code">{zone.code}</span>
                    <span className="cza-zone-members">{zone.total_members} members</span>
                  </div>
                  <h4>{zone.name}</h4>
                  <p className="cza-incharge"><ShieldCheck size={14} /> {zone.zone_incharge} <small>({zone.incharge_username})</small></p>
                  <div className="cza-zone-counts">
                    <span><b>{zone.college_count}</b> colleges</span>
                    <span><b>{zone.students}</b> students</span>
                    <span><b>{zone.alumni}</b> alumni</span>
                  </div>
                  <div className="cza-college-chips">
                    {zone.colleges.map(college => <span key={college}>{college}</span>)}
                  </div>
                </Premium3DCard>
              ))}
            </div>
          </section>

          <section className="cza-section">
            <div className="cza-section-heading cza-table-heading">
              <div>
                <span className="cza-eyebrow">COLLEGE MAPPING</span>
                <h3>Review every proposed assignment</h3>
              </div>
              <div className="cza-filters">
                <label className="cza-search">
                  <Search size={16} />
                  <input value={search} onChange={event => setSearch(event.target.value)} placeholder="Search colleges" aria-label="Search colleges by name" />
                </label>
                <label className="cza-zone-select">
                  <select value={zoneFilter} onChange={event => setZoneFilter(event.target.value)} aria-label="Filter by proposed zone">
                    <option value="">All zones</option>
                    {(preview.zones || []).map(zone => <option key={zone.id} value={zone.name}>{zone.name}</option>)}
                  </select>
                  <ChevronDown size={15} />
                </label>
                <label className="cza-zone-select">
                  <select value={sortBy} onChange={event => setSortBy(event.target.value)} aria-label="Sort colleges">
                    <option value="name">Sort: name</option>
                    <option value="members_desc">Members: high → low</option>
                    <option value="members_asc">Members: low → high</option>
                  </select>
                  <ArrowUpDown size={15} />
                </label>
              </div>
            </div>
            <div className="cza-table-wrap">
              <table className="cza-table">
                <thead>
                  <tr>
                    <th>College</th>
                    <th>Students</th>
                    <th>Alumni</th>
                    <th>Total members</th>
                    <th>Assigned zone</th>
                    <th>Zone in-charge</th>
                    <th>Details</th>
                  </tr>
                </thead>
                <tbody>
                  {colleges.map(college => (
                    <tr key={college.college} className={selectedCollege === college.college ? 'is-selected' : ''}>
                      <td><b>{college.college}</b>{college.conflicts?.length > 0 && <small className="cza-row-warning">Existing assignment conflict</small>}</td>
                      <td>{college.students}</td>
                      <td>{college.alumni}</td>
                      <td><b>{college.total_members}</b></td>
                      <td><span className="cza-current-zone">{college.current_zone}</span><span className="cza-arrow"> → </span><span className="cza-proposed-zone">{college.assigned_zone}</span></td>
                      <td>{college.zone_incharge || '—'}</td>
                      <td><button type="button" className="cza-details-button" onClick={() => setSelectedCollege(selectedCollege === college.college ? '' : college.college)}>View</button></td>
                    </tr>
                  ))}
                  {colleges.length === 0 && <tr><td className="cza-empty" colSpan="7">No colleges match these filters.</td></tr>}
                </tbody>
              </table>
            </div>
            {preview.colleges?.length > 0 && (
              <p className="cza-table-footnote">Showing {colleges.length} of {preview.colleges.length} colleges · current assignment → proposed assignment</p>
            )}

            {selectedCollegeDetails && (
              <section className="cza-college-detail" aria-label={`Details for ${selectedCollegeDetails.college}`}>
                <div className="cza-college-detail-head">
                  <div>
                    <span className="cza-eyebrow">COLLEGE DETAILS</span>
                    <h4>{selectedCollegeDetails.college}</h4>
                  </div>
                  <button type="button" className="cza-modal-close" onClick={() => setSelectedCollege('')} aria-label="Close college details"><X size={18} /></button>
                </div>
                <div className="cza-detail-stats">
                  <span><b>{selectedCollegeDetails.students}</b> students</span>
                  <span><b>{selectedCollegeDetails.alumni}</b> alumni</span>
                  <span><b>{selectedCollegeDetails.total_members}</b> total members</span>
                </div>
                <p>Current zone: <b>{selectedCollegeDetails.current_zone}</b> · Proposed zone: <b>{selectedCollegeDetails.assigned_zone}</b> · In-charge: <b>{selectedCollegeDetails.zone_incharge || '—'}</b></p>
                <p>Current zone records: <b>{selectedCollegeDetails.current_zones?.join(', ') || 'None'}</b></p>
                <p>Conflicts: <b>{selectedCollegeDetails.conflicts?.join(', ') || 'None'}</b></p>
                <p>Name variations: <b>{selectedCollegeVariations.length ? selectedCollegeVariations.map(variation => variation.colleges.join(' / ')).join('; ') : 'None detected'}</b></p>
              </section>
            )}
          </section>

          <div className="cza-detail-grid">
            <details className="cza-detail-card">
              <summary><span><AlertTriangle size={16} /> Assignment conflicts</span><b>{conflicts.length}</b></summary>
              {conflicts.length ? (
                <ul>{conflicts.map((conflict, index) => (
                  <li key={`${conflict.type}-${conflict.record_id || conflict.college}-${index}`}>
                    <b>{conflict.college || `${conflict.record_type || 'Record'} #${conflict.record_id}`}</b>
                    <span>{conflict.type.replaceAll('_', ' ')}{conflict.current_zones ? ` · ${conflict.current_zones.join(', ')}` : ''}</span>
                  </li>
                ))}</ul>
              ) : <p>No existing assignment conflicts were found.</p>}
            </details>
            <details className="cza-detail-card">
              <summary><span><Users size={16} /> Unassigned records</span><b>{unassigned.length}</b></summary>
              {unassigned.length ? (
                <ul>{unassigned.map(record => (
                  <li key={`${record.record_type}-${record.record_id}`}>
                    <b>{record.record_type} #{record.record_id}</b>
                    <span>{record.reason}</span>
                  </li>
                ))}</ul>
              ) : <p>Every student and alumnus has a verifiable college relationship.</p>}
            </details>
          </div>

          {applied?.assignment_report && (
            <section className="cza-report">
              <div><CheckCircle2 size={20} /><div><span className="cza-eyebrow">FINAL ASSIGNMENT REPORT</span><h3>Database verification passed</h3></div></div>
              <p>{applied.assignment_report.total_colleges_assigned} colleges · {applied.assignment_report.total_students_assigned} students · {applied.assignment_report.total_alumni_assigned} alumni assigned</p>
              <div className="cza-check-list">
                {Object.entries(applied.assignment_report.integrity_checks || {}).map(([check, passed]) => (
                  <span key={check} className={passed ? 'is-passed' : 'is-failed'}><CheckCircle2 size={14} /> {check.replaceAll('_', ' ')}</span>
                ))}
              </div>
              <small>Backup status: {applied.backup?.status || 'unknown'} · {applied.backup?.file_name || ''}</small>
            </section>
          )}

          <div className="cza-approve-row">
            <p>{appliedResult ? 'This approved allocation has been applied. Refresh the proposal only if you intend to review a new allocation.' : preview.ready_to_apply ? 'Review the zone proposals and unresolved records before approving.' : 'Resolve the blocking validation errors before applying.'}</p>
            <button
              type="button"
              className="cza-approve-button"
              disabled={!preview.ready_to_apply || Boolean(appliedResult) || preview.applied || applying || loading}
              onClick={() => { setConfirmed(false); setShowConfirmation(true); }}
            >
              {appliedResult ? <><CheckCircle2 size={16} /> Allocation applied</> : 'Review and approve'}
            </button>
          </div>
        </>
      ) : (
        <div className="cza-loading">No allocation preview is available.</div>
      )}

      <AnimatePresence>
        {showConfirmation && (
          <motion.div
            className="cza-modal-backdrop"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onMouseDown={event => { if (event.target === event.currentTarget && !applying) setShowConfirmation(false); }}
          >
            <motion.div
              className="cza-confirm-modal"
              role="dialog"
              aria-modal="true"
              aria-labelledby="cza-confirm-title"
              initial={{ opacity: 0, y: 12, scale: 0.98 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: 8, scale: 0.98 }}
            >
              <button type="button" className="cza-modal-close" onClick={() => setShowConfirmation(false)} disabled={applying} aria-label="Close confirmation"><X size={18} /></button>
              <span className="cza-modal-icon"><ShieldCheck size={22} /></span>
              <span className="cza-eyebrow">ADMIN APPROVAL REQUIRED</span>
              <h3 id="cza-confirm-title">Apply this allocation?</h3>
              <p>A complete application backup will be created outside the repository first. Then the approved college and member zone fields will be updated inside a database transaction.</p>
              {unassigned.length > 0 && <p className="cza-modal-warning">{unassigned.length} records with missing or unverifiable college data will not be changed.</p>}
              {nameVariations.length > 0 && <p className="cza-modal-warning">{nameVariations.length} possible name variation(s) were left unmerged for manual review.</p>}
              <label className="cza-confirm-check">
                <input type="checkbox" checked={confirmed} onChange={event => setConfirmed(event.target.checked)} />
                <span>I reviewed the proposal and authorize these assignments.</span>
              </label>
              <div className="cza-modal-actions">
                <button type="button" className="cza-cancel-button" onClick={() => setShowConfirmation(false)} disabled={applying}>Cancel</button>
                <button type="button" className="cza-approve-button" onClick={applyApprovedAllocation} disabled={!confirmed || applying}>
                  {applying ? 'Backing up and applying…' : 'Confirm and apply'}
                </button>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </section>
  );
}

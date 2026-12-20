import React, { useEffect, useState } from 'react';
import { motion, useReducedMotion } from 'framer-motion';
import {
  Lock,
  MessageSquare,
  Moon,
  Send,
  ShieldAlert,
  Sparkles,
  Star,
  Sun,
} from 'lucide-react';
import './Mentorship.css';

export function statusTone(status = '') {
  const s = String(status).toLowerCase();
  if (['active', 'approved', 'available', 'confirmed', 'completed', 'resolved'].includes(s)) return 'ok';
  if (['pending', 'pending confirmation', 'under review', 'requested', 'scheduled', 'rescheduled', 'in progress', 'assigned', 'waiting for student'].includes(s)) return 'warn';
  if (['rejected', 'declined', 'cancelled', 'inactive', 'revoked', 'urgent', 'full capacity'].includes(s)) return 'danger';
  return 'teal';
}

export function csvToList(text) {
  return String(text || '')
    .split(',')
    .map(item => item.trim())
    .filter(Boolean);
}

export async function downloadAuthorizedFile(apiPath, fileName) {
  const token = window.localStorage.getItem('maatram_access_token');
  const res = await fetch('/api' + apiPath.replace(/^\/api/, ''), {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!res.ok) throw new Error('Unable to download attachment');
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = fileName || 'attachment';
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export function MentorshipShell({ eyebrow, title, description, icon: Icon = Sparkles, children }) {
  const reduceMotion = useReducedMotion();
  const [dark, setDark] = useState(() => {
    try { return window.localStorage.getItem('maatram_mentor_theme') === 'dark'; } catch { return false; }
  });

  function toggleTheme() {
    setDark(prev => {
      const next = !prev;
      try { window.localStorage.setItem('maatram_mentor_theme', next ? 'dark' : 'light'); } catch {}
      return next;
    });
  }

  return (
    <motion.div
      className={`mentor-shell ${dark ? 'theme-dark' : ''}`}
      initial={reduceMotion ? false : { opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35 }}
    >
      <section className="mentor-hero">
        <div className="mentor-hero-copy">
          <span className="mentor-hero-eyebrow"><Icon size={13}/> {eyebrow}</span>
          <h2>{title}</h2>
          <p>{description}</p>
        </div>
        <div className="mentor-hero-actions">
          <button type="button" className="mentor-theme-btn" onClick={toggleTheme} aria-label="Toggle mentorship theme">
            {dark ? <Sun size={14}/> : <Moon size={14}/>}
            {dark ? 'Light theme' : 'Dark theme'}
          </button>
          <div className="mentor-orb-stage" aria-hidden="true">
            <motion.div
              className="mentor-orb-ring"
              animate={reduceMotion ? undefined : { rotateZ: [-14, 14, -14] }}
              transition={{ duration: 10, repeat: Infinity, ease: 'easeInOut' }}
            />
            <motion.div
              className="mentor-orb-ring ring-2"
              animate={reduceMotion ? undefined : { rotateZ: [22, -16, 22] }}
              transition={{ duration: 12, repeat: Infinity, ease: 'easeInOut' }}
            />
            <motion.div
              className="mentor-orb-core"
              animate={reduceMotion ? undefined : { y: [-4, 5, -4], rotateY: [-8, 8, -8] }}
              transition={{ duration: 5, repeat: Infinity, ease: 'easeInOut' }}
            >
              <Icon size={28}/>
            </motion.div>
          </div>
        </div>
      </section>
      {children}
    </motion.div>
  );
}

export function ConnectionBridge({ studentName, studentMeta, mentorName, mentorMeta, score, status }) {
  const reduceMotion = useReducedMotion();
  return (
    <div className="connection-bridge">
      <div className="bridge-node">
        <div className="bridge-avatar">{(studentName || 'S').slice(0, 1).toUpperCase()}</div>
        <div>
          <b>{studentName || 'Student'}</b>
          <small>{studentMeta || 'Maatram Scholar'}</small>
        </div>
      </div>
      <div className="bridge-center">
        <span className={`m-badge ${statusTone(status)}`}>{status}</span>
        <svg viewBox="0 0 180 34" width="100%" height="34" aria-hidden="true">
          <path d="M 8 17 C 55 2, 125 32, 172 17" fill="none" stroke="currentColor" strokeOpacity="0.22" strokeWidth="2.5" strokeDasharray="5 5"/>
          <motion.circle
            r="5"
            fill="#f4d21f"
            cy="17"
            initial={{ cx: 12 }}
            animate={reduceMotion ? { cx: 90 } : { cx: [12, 168, 12] }}
            transition={{ duration: 4.5, repeat: Infinity, ease: 'easeInOut' }}
          />
          <circle cx="8" cy="17" r="4.5" fill="#f4d21f"/>
          <circle cx="172" cy="17" r="4.5" fill="#1f7a6b"/>
        </svg>
        <span className="bridge-score">{score != null ? `Rule-based match: ${score}%` : 'Connected'}</span>
      </div>
      <div className="bridge-node">
        <div className="bridge-avatar is-mentor">{(mentorName || 'M').slice(0, 1).toUpperCase()}</div>
        <div>
          <b>{mentorName || 'Alumni Mentor'}</b>
          <small>{mentorMeta || 'Verified Maatram Mentor'}</small>
        </div>
      </div>
    </div>
  );
}

export function StarPicker({ label, value, onChange }) {
  return (
    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10 }}>
      <span style={{ fontSize: 12, fontWeight: 700 }}>{label}</span>
      <div className="m-stars" role="radiogroup" aria-label={label}>
        {[1, 2, 3, 4, 5].map(num => (
          <button
            key={num}
            type="button"
            className={`m-star-btn ${value >= num ? 'is-on' : ''}`}
            onClick={() => onChange(num)}
            aria-label={`${num} star${num > 1 ? 's' : ''}`}
          >
            <Star size={17} fill={value >= num ? 'currentColor' : 'none'}/>
          </button>
        ))}
      </div>
    </div>
  );
}

export function ThreadPanel({ api, user, assignments = [], helpRequests = [], setMessage, setError }) {
  const [threads, setThreads] = useState([]);
  const [activeId, setActiveId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [body, setBody] = useState('');
  const [msgType, setMsgType] = useState('Message');
  const [newThread, setNewThread] = useState({ assignment_id: '', help_request_id: '', subject: '', initial_message: '' });
  const [escalationReason, setEscalationReason] = useState('');
  const [needsAudit, setNeedsAudit] = useState(false);

  async function loadThreads() {
    try {
      const data = await api('/mentorship/threads');
      setThreads(data);
    } catch (e) { setError(e.message); }
  }

  async function openThread(id, reason = '') {
    setActiveId(id);
    setNeedsAudit(false);
    try {
      const qs = reason ? `?escalation_reason=${encodeURIComponent(reason)}` : '';
      const data = await api(`/mentorship/threads/${id}/messages${qs}`);
      setMessages(data);
      setThreads(prev => prev.map(t => t.id === id ? { ...t, unread_count: 0 } : t));
    } catch (e) {
      if (String(e.message).toLowerCase().includes('escalation_reason') || String(e.message).toLowerCase().includes('restricted')) {
        setNeedsAudit(true);
        setMessages([]);
      } else {
        setError(e.message);
      }
    }
  }

  useEffect(() => { loadThreads(); }, []);

  async function handleCreateThread(e) {
    e.preventDefault();
    try {
      const payload = {
        subject: newThread.subject,
        initial_message: newThread.initial_message,
        message_type: 'Question',
        assignment_id: newThread.assignment_id ? Number(newThread.assignment_id) : null,
        help_request_id: newThread.help_request_id ? Number(newThread.help_request_id) : null,
      };
      const created = await api('/mentorship/threads', { method: 'POST', body: JSON.stringify(payload) });
      setNewThread({ assignment_id: '', help_request_id: '', subject: '', initial_message: '' });
      setMessage('Private discussion thread created.');
      await loadThreads();
      await openThread(created.id);
    } catch (err) { setError(err.message); }
  }

  async function handleSendMessage(e) {
    e.preventDefault();
    if (!activeId || !body.trim()) return;
    try {
      await api(`/mentorship/threads/${activeId}/messages`, {
        method: 'POST',
        body: JSON.stringify({ body, message_type: msgType }),
      });
      setBody('');
      await openThread(activeId, escalationReason);
      await loadThreads();
    } catch (err) { setError(err.message); }
  }

  const isManager = ['admin', 'core'].includes(user.role);

  return (
    <div className="mentor-shell" style={{ padding: 0, background: 'transparent' }}>
      <div className="mentor-card">
        <div className="mentor-card-head">
          <div>
            <h3><Lock size={15} style={{ verticalAlign: '-2px' }}/> Private Mentorship Threads</h3>
            <p className="m-sub">Strictly scoped to the student, assigned mentor, and audited support escalations.</p>
          </div>
        </div>
        {(assignments.length > 0 || helpRequests.length > 0) && (
          <form className="m-form" onSubmit={handleCreateThread} style={{ marginBottom: 18 }}>
            <label>
              Link to Assignment
              <select value={newThread.assignment_id} onChange={e => setNewThread({ ...newThread, assignment_id: e.target.value, help_request_id: '' })}>
                <option value="">None</option>
                {assignments.map(a => (
                  <option key={a.id} value={a.id}>#{a.id} {a.student?.full_name} ↔ {a.mentor?.alumni_name}</option>
                ))}
              </select>
            </label>
            <label>
              Or Private Help Request
              <select value={newThread.help_request_id} onChange={e => setNewThread({ ...newThread, help_request_id: e.target.value, assignment_id: '' })}>
                <option value="">None</option>
                {helpRequests.map(h => (
                  <option key={h.id} value={h.id}>#{h.id} {h.title}</option>
                ))}
              </select>
            </label>
            <label>Subject<input required value={newThread.subject} onChange={e => setNewThread({ ...newThread, subject: e.target.value })} placeholder="Topic for private discussion"/></label>
            <label>Opening Message<input required value={newThread.initial_message} onChange={e => setNewThread({ ...newThread, initial_message: e.target.value })} placeholder="Ask a question or share an update"/></label>
            <div className="span-2"><button className="m-btn primary"><MessageSquare size={14}/> Start private thread</button></div>
          </form>
        )}
        <div className="m-thread-layout">
          <div style={{ display: 'grid', gap: 8, alignContent: 'start' }}>
            {threads.map(t => (
              <button
                key={t.id}
                type="button"
                className="m-item"
                style={{
                  textAlign: 'left',
                  borderColor: activeId === t.id ? '#d6ac00' : undefined,
                }}
                onClick={() => openThread(t.id)}
              >
                <div className="m-item-head">
                  <b>{t.subject}</b>
                  {t.unread_count > 0 && <span className="m-badge warn">{t.unread_count} new</span>}
                  {t.is_escalated && <span className="m-badge danger">Escalated</span>}
                </div>
                <small>{t.student_name} ↔ {t.mentor_name || 'Unassigned'} · {t.message_count} msgs</small>
              </button>
            ))}
            {!threads.length && <div className="m-empty">No private threads yet.</div>}
          </div>
          <div className="m-item" style={{ minHeight: 260, alignContent: 'space-between' }}>
            {!activeId ? (
              <div className="m-empty">Select a conversation to view authorized messages.</div>
            ) : needsAudit && isManager ? (
              <div style={{ display: 'grid', gap: 10 }}>
                <div className="m-badge warn"><ShieldAlert size={13}/> Restricted private discussion</div>
                <p className="m-muted">Provide an audited escalation reason (logged permanently in the mentorship audit trail) to read this thread.</p>
                <input
                  value={escalationReason}
                  onChange={e => setEscalationReason(e.target.value)}
                  placeholder="e.g., Support escalation requested by student on ticket #4"
                />
                <button type="button" className="m-btn teal" onClick={() => openThread(activeId, escalationReason)}>
                  Open with audit log
                </button>
              </div>
            ) : (
              <>
                <div style={{ display: 'grid', gap: 9, maxHeight: 340, overflowY: 'auto', paddingRight: 4 }}>
                  {messages.map(m => (
                    <div key={m.id} className={`m-message-bubble ${m.sender_user_id === user.id ? 'is-mine' : ''}`}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', gap: 10, marginBottom: 4 }}>
                        <b style={{ fontSize: 11 }}>{m.sender_name} ({m.sender_role})</b>
                        <span className="m-badge teal">{m.message_type}</span>
                      </div>
                      <div style={{ fontSize: 12, whiteSpace: 'pre-wrap' }}>{m.body}</div>
                      <small>{m.created_at ? new Date(m.created_at).toLocaleString() : ''}</small>
                    </div>
                  ))}
                  {!messages.length && <div className="m-empty">No messages in this thread yet.</div>}
                </div>
                <form onSubmit={handleSendMessage} style={{ display: 'flex', gap: 8, flexWrap: 'wrap', paddingTop: 10, borderTop: '1px solid var(--m-border)' }}>
                  <select value={msgType} onChange={e => setMsgType(e.target.value)} style={{ maxWidth: 140 }}>
                    {['Message', 'Question', 'Response', 'Follow-Up', 'Task Update', 'Session Note'].map(x => <option key={x}>{x}</option>)}
                  </select>
                  <input style={{ flex: 1, minWidth: 180 }} value={body} onChange={e => setBody(e.target.value)} placeholder="Write a private reply..." required/>
                  <button className="m-btn primary"><Send size={14}/> Send</button>
                </form>
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

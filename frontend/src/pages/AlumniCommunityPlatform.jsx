import React, { useEffect, useState } from 'react';
import { safeExternalUrl } from '../utils/safeUrl';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import {
  Award, ArrowRight, ArrowUpRight, Bell, BriefcaseBusiness, Heart, Image as ImageIcon,
  MessageCircle, Plus, Search, Send, ShieldCheck, Sparkles, UsersRound, X,
} from 'lucide-react';

const POST_CATEGORIES = [
  'Career Achievement', 'Small Win', 'New Job', 'Promotion', 'Certification',
  'Course Completion', 'Project Launch', 'Startup Update', 'Business Achievement',
  'Technical Learning', 'Volunteering Contribution', 'Maatram Community Activity',
  'Career Advice', 'Inspirational Story', 'Help and Collaboration',
];

export default function AlumniCommunityPlatform({ api, setMessage, setError }) {
  const [tab, setTab] = useState('Feed');
  const [busy, setBusy] = useState(true);
  const [feed, setFeed] = useState({ items: [], total: 0 });
  const [post, setPost] = useState({
    title: '', body: '', category: 'Small Win', external_link: '',
    visibility: 'Alumni', achievement_date: '', is_achievement: false,
  });
  const [network, setNetwork] = useState([]);
  const [connections, setConnections] = useState([]);
  const [groups, setGroups] = useState([]);
  const [collaboration, setCollaboration] = useState([]);
  const [comments, setComments] = useState({});
  const [commentDraft, setCommentDraft] = useState({});
  const [networkSearch, setNetworkSearch] = useState('');
  const [collabForm, setCollabForm] = useState({
    title: '', category: 'Career Guidance', description: '',
    required_skills: [], preferred_contact_method: 'In-app', visibility: 'Public',
  });
  const [preferences, setPreferences] = useState({
    reactions: true, comments: true, connections: true, groups: true, collaboration: true,
  });
  const reducedMotion = useReducedMotion();

  async function loadFeed() {
    const data = await api('/alumni/community/posts?page_size=30');
    setFeed(data);
  }
  async function loadAll() {
    try {
      const [feedData, networkData, groupsData, collaborationData, preferencesData] = await Promise.all([
        api('/alumni/community/posts?page_size=30'),
        api('/alumni/network/directory'),
        api('/alumni/groups'),
        api('/alumni/collaboration'),
        api('/alumni/community/notification-preferences'),
      ]);
      setConnections(await api('/alumni/network/connections').catch(() => []));
      setFeed(feedData);
      setNetwork(networkData);
      setGroups(groupsData);
      setCollaboration(collaborationData);
      setPreferences(preferencesData);
    } catch (error) {
      setError(error.message);
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => { loadAll(); }, []);

  async function submitPost(event) {
    event.preventDefault();
    try {
      const created = await api('/alumni/community/posts', {
        method: 'POST',
        body: JSON.stringify({
          ...post,
          achievement_date: post.achievement_date || null,
          external_link: post.external_link || '',
        }),
      });
      setPost({ title: '', body: '', category: 'Small Win', external_link: '', visibility: 'Alumni', achievement_date: '', is_achievement: false });
      setMessage('Your community update was published.');
      await loadFeed();
      return created;
    } catch (error) {
      setError(error.message);
    }
  }

  async function react(postId, reaction) {
    try {
      await api(`/alumni/community/posts/${postId}/reactions`, {
        method: 'POST',
        body: JSON.stringify({ reaction_type: reaction }),
      });
      await loadFeed();
    } catch (error) {
      setError(error.message);
    }
  }

  async function openComments(postId) {
    if (comments[postId]) {
      setComments(current => ({ ...current, [postId]: null }));
      return;
    }
    try {
      const data = await api(`/alumni/community/posts/${postId}/comments?page_size=50`);
      setComments(current => ({ ...current, [postId]: data.items }));
    } catch (error) {
      setError(error.message);
    }
  }

  async function submitComment(postId) {
    const body = (commentDraft[postId] || '').trim();
    if (!body) return;
    try {
      await api(`/alumni/community/posts/${postId}/comments`, {
        method: 'POST',
        body: JSON.stringify({ body }),
      });
      setCommentDraft(current => ({ ...current, [postId]: '' }));
      await openComments(postId);
      await loadFeed();
    } catch (error) {
      setError(error.message);
    }
  }

  async function sendConnection(userId) {
    try {
      await api('/alumni/network/connections', {
        method: 'POST',
        body: JSON.stringify({ recipient_id: userId }),
      });
      setMessage('Connection request sent.');
      setNetwork(await api('/alumni/network/directory'));
    } catch (error) {
      setError(error.message);
    }

    async function updateConnection(connectionId, status) {
      try {
        await api(`/alumni/network/connections/${connectionId}`, {
          method: 'PATCH',
          body: JSON.stringify({ status }),
        });
        setConnections(await api('/alumni/network/connections'));
        setNetwork(await api('/alumni/network/directory'));
        setMessage(status === 'Accepted' ? 'Connection accepted.' : `Connection ${status.toLowerCase()}.`);
      } catch (error) {
        setError(error.message);
      }
    }

    async function removeConnection(connectionId) {
      try {
        await api(`/alumni/network/connections/${connectionId}`, { method: 'DELETE' });
        setConnections(await api('/alumni/network/connections'));
        setNetwork(await api('/alumni/network/directory'));
        setMessage('Connection removed.');
      } catch (error) {
        setError(error.message);
      }
    }
  }

  async function joinGroup(groupId) {
    try {
      const result = await api(`/alumni/groups/${groupId}/join`, { method: 'POST' });
      setMessage(result.status === 'Pending' ? 'Your group join request is pending approval.' : 'You joined the group.');
      setGroups(await api('/alumni/groups'));
    } catch (error) {
      setError(error.message);
    }
  }

  async function submitCollaboration(event) {
    event.preventDefault();
    try {
      await api('/alumni/collaboration', {
        method: 'POST',
        body: JSON.stringify({
          ...collabForm,
          required_skills: collabForm.required_skills,
        }),
      });
      setCollabForm({ title: '', category: 'Career Guidance', description: '', required_skills: [], preferred_contact_method: 'In-app', visibility: 'Public' });
      setMessage('Your collaboration request is now visible.');
      setCollaboration(await api('/alumni/collaboration'));
    } catch (error) {
      setError(error.message);
    }
  }

  async function savePreferences(next) {
    setPreferences(next);
    try {
      await api('/alumni/community/notification-preferences', {
        method: 'PUT',
        body: JSON.stringify(next),
      });
      setMessage('Community notification preferences saved.');
    } catch (error) {
      setError(error.message);
    }
  }

  async function uploadMedia(postId, file) {
    if (!file) return;
    if (file.size > 5 * 1024 * 1024) {
      setError('Community images must be 5 MB or smaller.');
      return;
    }
    const body = new FormData();
    body.append('file', file);
    try {
      await api(`/alumni/community/posts/${postId}/media`, { method: 'POST', body });
      setMessage('Post image uploaded.');
      await loadFeed();
    } catch (error) {
      setError(error.message);
    }
  }

  async function editPost(item) {
    const title = window.prompt('Post title', item.title || '');
    if (title === null) return;
    const body = window.prompt('Post description', item.body || '');
    if (body === null) return;
    try {
      await api(`/alumni/community/posts/${item.id}`, {
        method: 'PUT',
        body: JSON.stringify({
          title: title.trim(),
          body: body.trim(),
          category: item.category,
          external_link: item.external_link || '',
          visibility: item.visibility,
          achievement_date: item.achievement_date || null,
          is_achievement: item.is_achievement,
        }),
      });
      setMessage('Community post updated.');
      await loadFeed();
    } catch (error) {
      setError(error.message);
    }
  }

  async function deletePost(postId) {
    if (!window.confirm('Delete this community post?')) return;
    try {
      await api(`/alumni/community/posts/${postId}`, { method: 'DELETE' });
      setMessage('Community post deleted.');
      await loadFeed();
    } catch (error) {
      setError(error.message);
    }
  }

  async function reportPost(postId) {
    const reason = window.prompt('Report reason: Spam, Harassment, False or Misleading Information, Inappropriate Content, Scam or Fraud, Other');
    if (!reason) return;
    const allowed = ['Spam', 'Harassment', 'False or Misleading Information', 'Inappropriate Content', 'Scam or Fraud', 'Other'];
    const match = allowed.find(item => item.toLowerCase() === reason.trim().toLowerCase());
    if (!match) {
      setError('Choose one of the listed report reasons.');
      return;
    }
    try {
      await api(`/alumni/community/posts/${postId}/reports`, {
        method: 'POST',
        body: JSON.stringify({ reason: match, details: '' }),
      });
      setMessage('Post report submitted for moderator review.');
    } catch (error) {
      setError(error.message);
    }
  }

  async function editComment(comment) {
    const body = window.prompt('Edit comment', comment.body);
    if (body === null) return;
    try {
      await api(`/alumni/community/comments/${comment.id}`, {
        method: 'PUT',
        body: JSON.stringify({ body: body.trim(), parent_id: comment.parent_id }),
      });
      setMessage('Comment updated.');
      await openComments(comment.post_id);
    } catch (error) {
      setError(error.message);
    }
  }

  async function deleteComment(comment) {
    if (!window.confirm('Delete this comment?')) return;
    try {
      await api(`/alumni/community/comments/${comment.id}`, { method: 'DELETE' });
      setMessage('Comment deleted.');
      await openComments(comment.post_id);
      await loadFeed();
    } catch (error) {
      setError(error.message);
    }
  }

  const sections = ['Feed', 'Achievements', 'Professional Network', 'Connections', 'Interest Groups', 'Help & Collaboration', 'Notifications'];
  if (busy) return <div className="community-loading"><span />Loading your professional community…</div>;

  return (
    <section className="community-platform">
      <header className="community-heading">
        <div>
          <span className="community-kicker"><Sparkles size={13} /> CONNECT WITH PURPOSE</span>
          <h2>Your alumni community, in motion.</h2>
          <p>Share progress, discover trusted connections, and turn experience into support.</p>
        </div>
        <div className="community-heading-orb"><UsersRound size={26} /></div>
      </header>
      <nav className="community-tabs" aria-label="Alumni community sections">
        {sections.map(section => (
          <button type="button" key={section} className={tab === section ? 'active' : ''} onClick={() => setTab(section)}>{section}</button>
        ))}
      </nav>
      <AnimatePresence mode="wait" initial={false}>
        <motion.div key={tab} initial={reducedMotion ? false : { opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={reducedMotion ? undefined : { opacity: 0, y: -5 }} transition={{ duration: reducedMotion ? 0 : 0.22 }}>
          {(tab === 'Feed' || tab === 'Achievements') && (
            <div className="community-feed-layout">
              <div className="community-feed">
                {tab === 'Feed' && (
                  <form className="community-compose" onSubmit={submitPost}>
                    <div className="community-compose-head"><span><Plus size={14} /></span><div><b>Share something meaningful</b><small>{post.is_achievement ? 'Document a milestone for your achievement history.' : 'A win, lesson, career update or invitation to collaborate.'}</small></div></div>
                    <input value={post.title} onChange={event => setPost({ ...post, title: event.target.value })} placeholder="Post title (optional)" maxLength={200} />
                    <textarea value={post.body} onChange={event => setPost({ ...post, body: event.target.value })} placeholder="What would you like the community to know?" required maxLength={5000} />
                    <div className="community-compose-fields">
                      <select value={post.category} onChange={event => setPost({ ...post, category: event.target.value })}>{POST_CATEGORIES.map(category => <option key={category}>{category}</option>)}</select>
                      <select value={post.visibility} onChange={event => setPost({ ...post, visibility: event.target.value })}><option>Alumni</option><option>Public</option><option>Private</option></select>
                      <input type="url" value={post.external_link} onChange={event => setPost({ ...post, external_link: event.target.value })} placeholder="HTTPS link (optional)" />
                    </div>
                    <label className="community-achievement-toggle"><input type="checkbox" checked={post.is_achievement} onChange={event => setPost({ ...post, is_achievement: event.target.checked })} />This is an achievement or small win{post.is_achievement && <input type="date" value={post.achievement_date} onChange={event => setPost({ ...post, achievement_date: event.target.value })} aria-label="Achievement date" />}</label>
                    <div className="community-compose-actions"><span>Published to Maatram Alumni</span><button type="submit" className="community-primary">Publish <Send size={14} /></button></div>
                  </form>
                )}
                {feed.items.filter(item => tab === 'Feed' || item.is_achievement).map(item => (
                  <article className="community-post" key={item.id}>
                    <div className="community-post-head"><div className="community-avatar">{(item.author_name || 'A')[0]}</div><div><b>{item.author_name}</b><small>{item.category} · {item.created_at ? new Date(item.created_at).toLocaleDateString() : 'Recently'}{item.is_achievement ? ' · Achievement' : ''}</small></div><span className={item.visibility === 'Private' ? 'community-privacy private' : 'community-privacy'}>{item.visibility}</span></div>
                    {item.title && <h3>{item.title}</h3>}
                    <p>{item.body}</p>
                    {item.has_media && <img className="community-post-media" src={item.media_url} alt={item.title || 'Community post image'} />}
                    {safeExternalUrl(item.external_link) && <a className="community-external" href={safeExternalUrl(item.external_link)} target="_blank" rel="noopener noreferrer">View external link <ArrowUpRight size={13} /></a>}
                    {item.can_edit && <label className="community-media-upload"><ImageIcon size={13} /> Add / replace image<input type="file" accept="image/png,image/jpeg,image/webp" onChange={event => uploadMedia(item.id, event.target.files?.[0])} /></label>}
                    <div className="community-post-owner-actions">
                      {item.can_edit && <><button type="button" onClick={() => editPost(item)}>Edit post</button><button type="button" onClick={() => deletePost(item.id)}>Delete post</button></>}
                      <button type="button" onClick={() => reportPost(item.id)}>Report post</button>
                    </div>
                    <div className="community-reactions">
                      {['Celebrate', 'Support', 'Inspire', 'Appreciate', 'Like'].map(reaction => (
                        <button type="button" key={reaction} className={item.my_reaction === reaction ? 'active' : ''} onClick={() => react(item.id, reaction)}><Heart size={13} />{reaction}<span>{item.reaction_counts?.[reaction] || 0}</span></button>
                      ))}
                      <button type="button" onClick={() => openComments(item.id)}><MessageCircle size={13} />Comments <span>{item.comment_count || 0}</span></button>
                    </div>
                    {comments[item.id] && (
                      <div className="community-comments">
                        {comments[item.id].map(comment => (
                          <div className="community-comment" key={comment.id}><span>{(comment.author_name || 'A')[0]}</span><div><b>{comment.author_name}</b><p>{comment.body}</p><small>{new Date(comment.created_at).toLocaleString()}</small>{comment.can_edit && <div className="community-comment-actions"><button type="button" onClick={() => editComment(comment)}>Edit</button><button type="button" onClick={() => deleteComment(comment)}>Delete</button></div>}</div></div>
                        ))}
                        <div className="community-comment-form"><input value={commentDraft[item.id] || ''} onChange={event => setCommentDraft({ ...commentDraft, [item.id]: event.target.value })} placeholder="Add a thoughtful comment…" maxLength={2000} /><button type="button" onClick={() => submitComment(item.id)}><Send size={13} /></button></div>
                      </div>
                    )}
                  </article>
                ))}
                {!feed.items.filter(item => tab === 'Feed' || item.is_achievement).length && <div className="community-empty"><Award size={24} /><b>{tab === 'Achievements' ? 'No achievement milestones yet' : 'The community feed is ready'}</b><span>Share the next real milestone from your journey.</span></div>}
              </div>
              <aside className="community-side">
                <div className="community-side-panel"><span className="community-kicker"><Award size={13} /> ACHIEVEMENT SIGNAL</span><h3>Celebrate progress.</h3><p>Real milestones build trust. Add your date and certificate image only for achievements you can verify.</p><button type="button" onClick={() => setPost({ ...post, is_achievement: true, category: 'Career Achievement' })}>Create achievement <ArrowRight size={14} /></button></div>
                <div className="community-side-panel mint"><UsersRound /><h3>Grow your network</h3><p>Look for Alumni in domains you want to explore and send a thoughtful connection request.</p><button type="button" onClick={() => setTab('Professional Network')}>Discover Alumni <ArrowUpRight size={14} /></button></div>
              </aside>
            </div>
          )}

          {tab === 'Professional Network' && (
            <section className="community-network">
              <div className="community-network-head"><div><span className="community-kicker"><BriefcaseBusiness size={13} /> PROFESSIONAL DIRECTORY</span><h3>Find the right person.</h3></div><label><Search size={15} /><input value={networkSearch} onChange={event => setNetworkSearch(event.target.value)} placeholder="Search name, company, domain or skills…" /></label></div>
              <div className="community-network-grid">{network.filter(person => `${person.name} ${person.current_company} ${person.designation} ${person.industry} ${person.current_city} ${person.professional_skills.join(' ')}`.toLowerCase().includes(networkSearch.toLowerCase())).map(person => (
                <article className="community-network-card" key={person.user_id}><div className="community-network-avatar">{person.name?.[0] || 'A'}<span /></div><b>{person.name}</b><small>{person.designation || 'Alumni'}{person.current_company ? ` · ${person.current_company}` : ''}</small><p>{person.industry || person.department || 'Maatram Alumni'}{person.current_city ? ` · ${person.current_city}` : ''}</p><div className="community-network-skills">{person.professional_skills.slice(0, 4).map(skill => <span key={skill}>{skill}</span>)}</div>{person.connection?.status === 'Accepted' ? <button type="button" className="community-connected" disabled><ShieldCheck size={13} /> Connected</button> : person.connection?.status === 'Pending' ? <button type="button" className="community-secondary" disabled>{person.connection.direction === 'sent' ? 'Request sent' : 'Respond in Connections'}</button> : <button type="button" className="community-primary" onClick={() => sendConnection(person.user_id)}>Connect <ArrowUpRight size={13} /></button>}</article>
              ))}{!network.length && <div className="community-empty"><UsersRound /><b>No public Alumni profiles found</b><span>Public networking profiles will appear when Alumni choose to share them.</span></div>}</div>
            </section>
          )}

          {tab === 'Connections' && (
            <section className="community-panel"><span className="community-kicker"><UsersRound size={13} /> MY CONNECTIONS</span><h3>People in your professional circle.</h3><div className="community-connection-list">{connections.map(connection => <article key={connection.id}><div className="community-network-avatar">{connection.profile.name?.[0] || 'A'}</div><div><b>{connection.profile.name}</b><small>{connection.profile.designation || connection.profile.industry || 'Alumni'} · {connection.status} · {connection.direction}</small></div>{connection.status === 'Pending' && connection.direction === 'received' ? <div><button type="button" className="community-primary" onClick={() => updateConnection(connection.id, 'Accepted')}>Accept</button><button type="button" className="community-secondary" onClick={() => updateConnection(connection.id, 'Rejected')}>Reject</button></div> : <button type="button" className="community-secondary" onClick={() => removeConnection(connection.id)}>Remove</button>}</article>)}</div>{!connections.length && <div className="community-empty"><UsersRound /><b>No connections yet</b><span>Visit the Professional Network to send a first request.</span></div>}</section>
          )}

          {tab === 'Interest Groups' && (
            <section className="community-groups"><div className="community-network-head"><div><span className="community-kicker"><UsersRound size={13} /> INTEREST CIRCLES</span><h3>Learn and build together.</h3></div></div><div className="community-group-grid">{groups.map(group => <article className="community-group" key={group.id}><div className="community-group-visual"><UsersRound size={24} /></div><small>{group.interest_domain} · {group.member_count} members</small><h3>{group.name}</h3><p>{group.description}</p><button type="button" className={group.membership_status === 'Joined' ? 'community-connected' : 'community-primary'} disabled={group.membership_status === 'Joined' || group.membership_status === 'Pending'} onClick={() => joinGroup(group.id)}>{group.membership_status === 'Joined' ? 'Joined' : group.membership_status === 'Pending' ? 'Approval pending' : group.approval_required ? 'Request to join' : 'Join group'} <ArrowRight size={13} /></button></article>)}</div></section>
          )}

          {tab === 'Help & Collaboration' && (
            <div className="community-collab-layout"><form className="community-panel community-collab-form" onSubmit={submitCollaboration}><span className="community-kicker"><Heart size={13} /> COLLABORATION REQUEST</span><h3>Ask for specific support.</h3><input value={collabForm.title} onChange={event => setCollabForm({ ...collabForm, title: event.target.value })} placeholder="Request title" required maxLength={200} /><select value={collabForm.category} onChange={event => setCollabForm({ ...collabForm, category: event.target.value })}>{['Career Guidance', 'Resume Review', 'Interview Preparation', 'Job Referrals', 'Technical Support', 'Project Collaboration', 'Business Collaboration', 'Startup Mentorship', 'Higher Studies Guidance', 'Learning Resources'].map(category => <option key={category}>{category}</option>)}</select><textarea value={collabForm.description} onChange={event => setCollabForm({ ...collabForm, description: event.target.value })} placeholder="Describe the support you need…" required maxLength={5000} /><input value={(collabForm.required_skills || []).join(', ')} onChange={event => setCollabForm({ ...collabForm, required_skills: [...new Set(event.target.value.split(',').map(item => item.trim()).filter(Boolean))] })} placeholder="Required skills (comma separated)" /><div className="community-compose-fields"><select value={collabForm.preferred_contact_method} onChange={event => setCollabForm({ ...collabForm, preferred_contact_method: event.target.value })}><option>In-app</option><option>Email</option><option>Phone</option><option>LinkedIn</option></select><select value={collabForm.visibility} onChange={event => setCollabForm({ ...collabForm, visibility: event.target.value })}><option>Public</option><option>Connections</option><option>Private</option></select></div><button type="submit" className="community-primary">Publish request <Send size={14} /></button></form><section className="community-panel"><span className="community-kicker"><Search size={13} /> OPEN REQUESTS</span><h3>Where you can help.</h3><div className="community-request-list">{collaboration.map(request => <article key={request.id}><div><small>{request.category} · {request.owner_name}</small><b>{request.title}</b><p>{request.description}</p>{request.required_skills.length > 0 && <div className="community-network-skills">{request.required_skills.map(skill => <span key={skill}>{skill}</span>)}</div>}</div><div><span>{request.status}</span><button type="button" className="community-secondary" onClick={async () => { try { await api(`/alumni/collaboration/${request.id}/responses`, { method: 'POST', body: JSON.stringify({ message: 'I would be happy to help with this request.', contact_method: 'In-app' }) }); setMessage('Your support response was sent privately.'); setCollaboration(await api('/alumni/collaboration')); } catch (error) { setError(error.message); } }}>Offer support</button></div></article>)}</div></section></div>
          )}

          {tab === 'Notifications' && (
            <section className="community-panel"><span className="community-kicker"><Bell size={13} /> COMMUNITY NOTIFICATIONS</span><h3>Choose what reaches you.</h3><p className="community-muted">Preferences are saved with your account and control community notification delivery.</p><div className="community-preference-list">{Object.keys(preferences).map(key => <label key={key}><span><b>{key[0].toUpperCase() + key.slice(1)}</b><small>{key === 'reactions' ? 'Post reactions' : key === 'comments' ? 'Comments and replies' : key === 'connections' ? 'Connection requests and accepts' : key === 'groups' ? 'Group membership and announcements' : 'Collaboration responses'}</small></span><input type="checkbox" checked={preferences[key]} onChange={event => savePreferences({ ...preferences, [key]: event.target.checked })} /></label>)}</div></section>
          )}
        </motion.div>
      </AnimatePresence>
    </section>
  );
}

export function CommunityModeration({ api, setMessage, setError }) {
  const [data, setData] = useState(null);
  const [groupForm, setGroupForm] = useState({ name: '', description: '', interest_domain: '', visibility: 'Public', approval_required: false });
  async function load() {
    try { setData(await api('/admin/community/moderation')); }
    catch (error) { setError(error.message); }
  }
  useEffect(() => { load(); }, []);
  async function moderate(postId, action) {
    try {
      await api(`/admin/community/posts/${postId}/moderate`, { method: 'PATCH', body: JSON.stringify({ action, note: '' }) });
      setMessage(`Post ${action.toLowerCase()}d.`);
      await load();
    } catch (error) { setError(error.message); }
  }
  async function createGroup(event) {
    event.preventDefault();
    try {
      await api('/admin/community/groups', { method: 'POST', body: JSON.stringify(groupForm) });
      setGroupForm({ name: '', description: '', interest_domain: '', visibility: 'Public', approval_required: false });
      setMessage('Official community group created.');
      await load();
    } catch (error) {
      setError(error.message);
    }
  }
  return (
    <section className="community-platform community-moderation">
      <header className="community-heading"><div><span className="community-kicker"><ShieldCheck size={13} /> COMMUNITY MANAGEMENT</span><h2>Protect a healthy community.</h2><p>Review reports, moderate posts, and maintain a trustworthy activity record.</p></div></header>
      <div className="community-management-stats">{Object.entries(data?.stats || {}).map(([key, value]) => <div key={key}><small>{key.replaceAll('_', ' ')}</small><b>{value}</b></div>)}</div>
      <div className="community-management-grid"><section className="community-panel"><h3>Community posts</h3>{data?.posts?.map(post => <article className="community-manager-row" key={post.id}><div><b>{post.title || post.category}</b><small>{post.author_name} · {post.status}</small><p>{post.body}</p></div><div>{post.status !== 'Hidden' && post.status !== 'Removed' && <button type="button" onClick={() => moderate(post.id, 'Hide')}>Hide</button>}<button type="button" onClick={() => moderate(post.id, 'Restore')}>Restore</button><button type="button" onClick={() => moderate(post.id, 'Remove')}>Remove</button></div></article>)}</section><section className="community-panel"><h3>Reported content</h3>{data?.reports?.map(report => <article className="community-manager-row" key={report.id}><div><b>{report.reason}</b><small>Post #{report.post_id} · {report.status}</small><p>{report.details || 'No additional details.'}</p></div></article>)}</section></div>
      <form className="community-panel community-collab-form" onSubmit={createGroup}><h3>Create an official interest group</h3><input value={groupForm.name} onChange={event => setGroupForm({ ...groupForm, name: event.target.value })} placeholder="Group name" required maxLength={160} /><input value={groupForm.interest_domain} onChange={event => setGroupForm({ ...groupForm, interest_domain: event.target.value })} placeholder="Interest domain" required maxLength={100} /><textarea value={groupForm.description} onChange={event => setGroupForm({ ...groupForm, description: event.target.value })} placeholder="Group purpose and guidelines" required maxLength={3000} /><div className="community-compose-fields"><select value={groupForm.visibility} onChange={event => setGroupForm({ ...groupForm, visibility: event.target.value })}><option>Public</option><option>Private</option></select><label className="community-achievement-toggle"><input type="checkbox" checked={groupForm.approval_required} onChange={event => setGroupForm({ ...groupForm, approval_required: event.target.checked })} /> Require join approval</label></div><button type="submit" className="community-primary">Create group <Plus size={14} /></button></form>
      <section className="community-panel"><h3>Moderation audit trail</h3>{data?.actions?.map(action => <div className="community-audit" key={action.id}><b>{action.action}</b><small>{action.note || 'No note'} · {action.created_at ? new Date(action.created_at).toLocaleString() : ''}</small></div>)}</section>
    </section>
  );
}

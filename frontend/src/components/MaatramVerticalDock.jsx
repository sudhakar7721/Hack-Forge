import React, { useEffect, useRef } from 'react';
import maatramLogo from '../assets/maatram-logo-4k.png';
import { motion, useMotionValue, useReducedMotion, useSpring, useTransform } from 'framer-motion';
import {
  Activity,
  Award,
  Bell,
  BookOpen,
  BriefcaseBusiness,
  Building2,
  ClipboardCheck,
  Compass,
  FileText,
  GraduationCap,
  HeartHandshake,
  LayoutDashboard,
  LogOut,
  MapPin,
  MessageSquare,
  PanelLeftClose,
  PanelLeftOpen,
  Settings,
  ShieldCheck,
  Sparkles,
  UserCheck,
  Users,
  X,
} from 'lucide-react';

function resolveDockIcon(label, index) {
  const lower = label.toLowerCase();
  if (index === 0 || lower === 'dashboard') return LayoutDashboard;
  if (lower.includes('system control')) return Settings;
  if (lower.includes('college zone')) return Building2;
  if (lower.includes('zone')) return MapPin;
  if (lower.includes('lifecycle')) return Compass;
  if (lower.includes('smart directory') || lower.includes('directory')) return Users;
  if (lower.includes('mentorship')) return HeartHandshake;
  if (lower.includes('volunteer') || lower.includes('activit')) return Sparkles;
  if (lower.includes('academ') || lower.includes('course')) return GraduationCap;
  if (lower.includes('admission') || lower.includes('application')) return ClipboardCheck;
  if (lower.includes('special team')) return Award;
  if (lower.includes('conversion') || lower.includes('onboarding')) return UserCheck;
  if (lower.includes('alumni') || lower.includes('career')) return BriefcaseBusiness;
  if (lower.includes('notification')) return Bell;
  if (lower.includes('feedback')) return MessageSquare;
  if (lower.includes('information') || lower.includes('report') || lower.includes('event log')) return FileText;
  if (lower.includes('assign')) return Activity;
  if (lower.includes('detail')) return BookOpen;
  return Users;
}

const INFLUENCE_RADIUS = 126;

function DockNavItem({
  label,
  index,
  isActive,
  collapsed,
  mouseY,
  disableMagnify,
  onSelect,
  onKeyNav,
  buttonRef,
}) {
  const localRef = useRef(null);
  const Icon = resolveDockIcon(label, index);

  const setRefs = (el) => {
    localRef.current = el;
    if (buttonRef) buttonRef(el);
  };

  const distance = useTransform(mouseY, (pointerY) => {
    if (disableMagnify || pointerY === Infinity || !localRef.current) return INFLUENCE_RADIUS + 1;
    const rect = localRef.current.getBoundingClientRect();
    const center = rect.top + rect.height / 2;
    return pointerY - center;
  });

  const targetScale = useTransform(distance, (d) => {
    const abs = Math.abs(d);
    if (abs >= INFLUENCE_RADIUS) return 1;
    const normalized = Math.cos((abs / INFLUENCE_RADIUS) * (Math.PI / 2));
    const maxScale = collapsed ? 1.26 : 1.18;
    return 1 + (maxScale - 1) * normalized * normalized;
  });

  const targetLiftX = useTransform(targetScale, [1, 1.26], [0, collapsed ? 4 : 8]);
  const targetIconScale = useTransform(targetScale, [1, 1.26], [1, 1.12]);

  const springConfig = { mass: 0.12, stiffness: 260, damping: 20 };
  const scale = useSpring(targetScale, springConfig);
  const x = useSpring(targetLiftX, springConfig);
  const iconScale = useSpring(targetIconScale, springConfig);

  return (
    <motion.button
      ref={setRefs}
      type="button"
      title={label}
      aria-label={label}
      aria-current={isActive ? 'page' : undefined}
      className={`nav-item dock-item ${isActive ? 'active is-active' : ''}`}
      onClick={onSelect}
      onKeyDown={(e) => onKeyNav(e, index)}
      style={disableMagnify ? undefined : { x }}
      whileTap={{ scale: 0.97 }}
    >
      {isActive && (
        <motion.span
          layoutId="maatram-dock-active-pill"
          className="dock-active-pill"
          transition={{ type: 'spring', stiffness: 360, damping: 30 }}
          aria-hidden="true"
        />
      )}
      <motion.span
        className="dock-item-content"
        style={
          disableMagnify
            ? undefined
            : {
                scale,
                transformOrigin: collapsed ? 'center center' : 'left center',
              }
        }
      >
        <motion.span
          className="dock-icon-tile"
          style={disableMagnify ? undefined : { scale: iconScale }}
        >
          <Icon size={17} />
        </motion.span>
        <span className="nav-text">{label}</span>
      </motion.span>
    </motion.button>
  );
}

export default function MaatramVerticalDock({
  menu,
  page,
  setPage,
  user,
  signOut,
  mobileNav,
  setMobileNav,
  sidebarCollapsed,
  setSidebarCollapsed,
}) {
  const reduceMotion = useReducedMotion();
  const mouseY = useMotionValue(Infinity);
  const rafRef = useRef(0);
  const itemRefs = useRef([]);
  const isCoarsePointer =
    typeof window !== 'undefined' && window.matchMedia?.('(pointer: coarse)').matches;
  const disableMagnify = Boolean(reduceMotion || isCoarsePointer);

  useEffect(() => {
    return () => {
      if (rafRef.current) cancelAnimationFrame(rafRef.current);
    };
  }, []);

  function handleMouseMove(event) {
    if (disableMagnify) return;
    const clientY = event.clientY;
    if (rafRef.current) cancelAnimationFrame(rafRef.current);
    rafRef.current = requestAnimationFrame(() => {
      mouseY.set(clientY);
    });
  }

  function handleMouseLeave() {
    if (rafRef.current) cancelAnimationFrame(rafRef.current);
    mouseY.set(Infinity);
  }

  function handleKeyNav(event, index) {
    if (!menu.length) return;
    let nextIndex = null;
    if (event.key === 'ArrowDown') nextIndex = (index + 1) % menu.length;
    else if (event.key === 'ArrowUp') nextIndex = (index - 1 + menu.length) % menu.length;
    else if (event.key === 'Home') nextIndex = 0;
    else if (event.key === 'End') nextIndex = menu.length - 1;
    if (nextIndex !== null) {
      event.preventDefault();
      itemRefs.current[nextIndex]?.focus();
    }
  }

  return (
    <motion.aside
      aria-label="Primary workspace dock navigation"
      className={`sidebar maatram-dock ${mobileNav ? 'open' : ''} ${sidebarCollapsed ? 'is-collapsed' : ''}`}
      initial={reduceMotion ? false : { opacity: 0, x: -16 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ duration: 0.34, ease: [0.22, 1, 0.36, 1] }}
    >
      <div className="brand dock-brand">
        <a
          className="brand-logo"
          href="https://www.maatramfoundation.com/"
          target="_blank"
          rel="noreferrer"
          aria-label="Maatram Foundation website"
        >
          <img src={maatramLogo} alt="Maatram Foundation logo" />
        </a>
        <div className="dock-brand-copy">
          <strong>
            Maatram
          </strong>
          <small>STUDENT LIFECYCLE</small>
        </div>
        <button
          type="button"
          className="collapse-toggle"
          onClick={() => setSidebarCollapsed((v) => !v)}
          title={sidebarCollapsed ? 'Expand dock' : 'Collapse dock'}
          aria-label={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
        >
          {sidebarCollapsed ? <PanelLeftOpen size={15} /> : <PanelLeftClose size={15} />}
        </button>
        <button
          type="button"
          className="close-nav"
          onClick={() => setMobileNav(false)}
          aria-label="Close navigation"
        >
          <X />
        </button>
      </div>

      <div className="workspace dock-workspace">
        <div className="workspace-mark">M</div>
        <div className="dock-workspace-copy">
          <b>Maatram Community</b>
          <small>{user.role.toUpperCase()} WORKSPACE</small>
        </div>
      </div>

      <div className="nav-label">WORKSPACE</div>

      <nav
        className="nav-scroll dock-nav-list"
        aria-label={`${user.role} navigation`}
        onMouseMove={handleMouseMove}
        onMouseLeave={handleMouseLeave}
      >
        {menu.map((label, index) => (
          <DockNavItem
            key={label}
            label={label}
            index={index}
            isActive={page === label}
            collapsed={sidebarCollapsed}
            mouseY={mouseY}
            disableMagnify={disableMagnify}
            buttonRef={(el) => {
              itemRefs.current[index] = el;
            }}
            onKeyNav={handleKeyNav}
            onSelect={() => {
              setPage(label);
              setMobileNav(false);
            }}
          />
        ))}
      </nav>

      <div className="sidebar-bottom dock-footer">
        <div className="privacy-card">
          <ShieldCheck />
          <div>
            <b>Privacy first</b>
            <small>Use demo data only</small>
          </div>
        </div>
        <div className="signed-user">
          <div className="user-dot">{(user.display_name || 'M').slice(0, 1)}</div>
          <div>
            <b>{user.display_name}</b>
            <small>{user.role}</small>
          </div>
          <button type="button" title="Sign out" aria-label="Sign out" onClick={signOut}>
            <LogOut />
          </button>
        </div>
      </div>
    </motion.aside>
  );
}

import { useEffect, useId, useState } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { ChevronDown, FilePlus2, X } from 'lucide-react';

export function AnimatedNumber({ value, format, duration = 900, className = '' }) {
  const numericValue = Number(value);
  const [displayValue, setDisplayValue] = useState(Number.isFinite(numericValue) ? 0 : value);
  const reduceMotion = useReducedMotion();

  useEffect(() => {
    if (!Number.isFinite(numericValue) || reduceMotion || duration <= 0) {
      setDisplayValue(value);
      return undefined;
    }

    let frame = 0;
    let startTime;
    const from = 0;
    const tick = (time) => {
      if (startTime === undefined) startTime = time;
      const progress = Math.min((time - startTime) / duration, 1);
      const eased = 1 - ((1 - progress) ** 3);
      setDisplayValue(from + (numericValue - from) * eased);
      if (progress < 1) frame = requestAnimationFrame(tick);
    };

    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [duration, numericValue, reduceMotion, value]);

  const decimals = Number.isInteger(numericValue)
    ? 0
    : String(numericValue).split('.')[1]?.length || 0;
  const text = format
    ? format(Number(displayValue))
    : Number.isFinite(Number(displayValue))
      ? new Intl.NumberFormat(undefined, { maximumFractionDigits: decimals }).format(Number(displayValue))
      : displayValue;

  return <span className={className}>{text}</span>;
}

export function ProgressRing({
  value,
  label = 'Progress',
  size = 112,
  strokeWidth = 9,
  className = '',
}) {
  const reduceMotion = useReducedMotion();
  const normalized = Math.max(0, Math.min(Number(value) || 0, 100));
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference * (1 - normalized / 100);

  return (
    <motion.div
      className={`ui-progress-ring ${className}`.trim()}
      role="img"
      aria-label={`${label}: ${Math.round(normalized)}%`}
      style={{ width: size, height: size }}
      initial={reduceMotion ? false : { opacity: 0, scale: 0.96 }}
      animate={{ opacity: 1, scale: 1 }}
      transition={{ duration: reduceMotion ? 0 : 0.25 }}
    >
      <svg viewBox={`0 0 ${size} ${size}`} aria-hidden="true">
        <circle
          className="ui-progress-track"
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          strokeWidth={strokeWidth}
        />
        <circle
          className="ui-progress-value"
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          strokeWidth={strokeWidth}
          strokeDasharray={circumference}
          strokeDashoffset={offset}
        />
      </svg>
      <span className="ui-progress-center">{Math.round(normalized)}%</span>
    </motion.div>
  );
}

export function Tabs({
  tabs = [],
  value,
  defaultValue,
  onValueChange,
  className = '',
}) {
  const id = useId();
  const reduceMotion = useReducedMotion();
  const [internalValue, setInternalValue] = useState(defaultValue ?? tabs[0]?.id);
  const selectedId = value ?? internalValue;
  const activeTab = tabs.find((tab) => tab.id === selectedId) ?? tabs[0];

  function selectTab(nextId) {
    if (value === undefined) setInternalValue(nextId);
    onValueChange?.(nextId);
  }

  function handleKeyDown(event, index) {
    const direction = event.key === 'ArrowRight' ? 1 : event.key === 'ArrowLeft' ? -1 : 0;
    if (!direction || !tabs.length) return;
    event.preventDefault();
    const nextIndex = (index + direction + tabs.length) % tabs.length;
    selectTab(tabs[nextIndex].id);
    document.getElementById(`${id}-tab-${tabs[nextIndex].id}`)?.focus();
  }

  if (!activeTab) return null;

  return (
    <div className={`ui-tabs ${className}`.trim()}>
      <div className="ui-tab-list" role="tablist">
        {tabs.map((tab, index) => {
          const selected = tab.id === activeTab.id;
          const Icon = tab.icon;
          return (
            <button
              key={tab.id}
              id={`${id}-tab-${tab.id}`}
              className={`ui-tab ${selected ? 'is-selected' : ''}`}
              type="button"
              role="tab"
              aria-selected={selected}
              aria-controls={`${id}-panel-${tab.id}`}
              tabIndex={selected ? 0 : -1}
              onClick={() => selectTab(tab.id)}
              onKeyDown={(event) => handleKeyDown(event, index)}
            >
              {Icon && <Icon size={16} aria-hidden="true" />}
              {tab.label}
              {selected && (
                reduceMotion
                  ? <span className="ui-tab-indicator" />
                  : <motion.span className="ui-tab-indicator" layoutId={`${id}-indicator`} />
              )}
            </button>
          );
        })}
      </div>
      <div
        id={`${id}-panel-${activeTab.id}`}
        className="ui-tab-panel"
        role="tabpanel"
        aria-labelledby={`${id}-tab-${activeTab.id}`}
        tabIndex={0}
      >
        <AnimatePresence mode="wait" initial={false}>
          <motion.div
            key={activeTab.id}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: reduceMotion ? 0.12 : 0.15 }}
          >
            {activeTab.content}
          </motion.div>
        </AnimatePresence>
      </div>
    </div>
  );
}

export function Accordion({ items = [], multiple = false, defaultOpen = [], className = '' }) {
  const accordionId = useId();
  const [openItems, setOpenItems] = useState(() => new Set(defaultOpen));
  const reduceMotion = useReducedMotion();

  function toggle(id) {
    setOpenItems((current) => {
      const next = multiple ? new Set(current) : new Set();
      if (!current.has(id)) next.add(id);
      return next;
    });
  }

  return (
    <div className={`ui-accordion ${className}`.trim()}>
      {items.map((item) => {
        const open = openItems.has(item.id);
        const safeItemId = String(item.id).replace(/[^a-zA-Z0-9_-]/g, '-');
        const panelId = `${accordionId}-panel-${safeItemId}`;
        return (
          <section className="ui-accordion-item" key={item.id}>
            <h3>
              <button
                type="button"
                className="ui-accordion-trigger"
                aria-expanded={open}
                aria-controls={panelId}
                onClick={() => toggle(item.id)}
              >
                <span>{item.title}</span>
                <ChevronDown className={open ? 'is-open' : ''} size={18} aria-hidden="true" />
              </button>
            </h3>
            <AnimatePresence initial={false}>
              {open && (
                <motion.div
                  id={panelId}
                  className="ui-accordion-panel"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  transition={{ duration: reduceMotion ? 0.12 : 0.2 }}
                >
                  <div>{item.content}</div>
                </motion.div>
              )}
            </AnimatePresence>
          </section>
        );
      })}
    </div>
  );
}

export function FileDrop({
  value,
  onFilesChange,
  accept,
  multiple = false,
  disabled = false,
  label = 'Add files',
  className = '',
}) {
  const inputId = useId();
  const [internalFiles, setInternalFiles] = useState([]);
  const [dragging, setDragging] = useState(false);
  const files = value ?? internalFiles;
  const [previews, setPreviews] = useState([]);

  useEffect(() => {
    const nextPreviews = files.map((file) => ({
      file,
      url: file.type?.startsWith('image/') ? URL.createObjectURL(file) : null,
    }));
    setPreviews(nextPreviews);
    return () => nextPreviews.forEach(({ url }) => url && URL.revokeObjectURL(url));
  }, [files]);

  function updateFiles(fileList) {
    const selected = Array.from(fileList);
    const nextFiles = multiple ? [...files, ...selected] : selected.slice(0, 1);
    if (value === undefined) setInternalFiles(nextFiles);
    onFilesChange?.(nextFiles);
  }

  function removeFile(index) {
    const nextFiles = files.filter((_, fileIndex) => fileIndex !== index);
    if (value === undefined) setInternalFiles(nextFiles);
    onFilesChange?.(nextFiles);
  }

  return (
    <div className={`ui-file-drop ${dragging ? 'is-dragging' : ''} ${className}`.trim()}>
      <label
        className="ui-file-drop-target"
        htmlFor={inputId}
        onDragOver={(event) => {
          event.preventDefault();
          if (!disabled) setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => {
          event.preventDefault();
          setDragging(false);
          if (!disabled) updateFiles(event.dataTransfer.files);
        }}
      >
        <FilePlus2 size={22} aria-hidden="true" />
        <span>{label}</span>
        <small>Drop files here or choose from your device</small>
      </label>
      <input
        id={inputId}
        className="ui-sr-only"
        type="file"
        accept={accept}
        multiple={multiple}
        disabled={disabled}
        onChange={(event) => {
          updateFiles(event.target.files);
          event.target.value = '';
        }}
      />
      {previews.length > 0 && (
        <ul className="ui-file-list">
          {previews.map(({ file, url }, index) => (
            <li key={`${file.name}-${file.lastModified}-${index}`}>
              {url ? <img src={url} alt="" /> : <FilePlus2 size={18} aria-hidden="true" />}
              <span>{file.name}</span>
              <button type="button" onClick={() => removeFile(index)} aria-label={`Remove ${file.name}`}>
                <X size={16} />
              </button>
            </li>
          ))}
        </ul>
      )}
      {files.length > 0 && (
        <span className="ui-sr-only" role="status">{files.length} file{files.length === 1 ? '' : 's'} selected</span>
      )}
    </div>
  );
}

export function PageTransition({ pageKey, children, className = '' }) {
  const reduceMotion = useReducedMotion();

  return (
    <AnimatePresence mode="wait" initial={false}>
      <motion.div
        key={pageKey}
        className={className}
        initial={{ opacity: 0, x: reduceMotion ? 0 : 8 }}
        animate={{ opacity: 1, x: 0 }}
        exit={{ opacity: 0, x: reduceMotion ? 0 : -8 }}
        transition={{ duration: reduceMotion ? 0.12 : 0.2, ease: [0.22, 1, 0.36, 1] }}
      >
        {children}
      </motion.div>
    </AnimatePresence>
  );
}

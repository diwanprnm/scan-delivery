/* Inline SVG icons — a lucide-style set: 24 box, 1.7 stroke, round joins.
   One set, one stroke. Size comes from the rule that uses the icon. */
const S = { fill: 'none', strokeLinecap: 'round', strokeLinejoin: 'round' };

export const Icon = {
  doc: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="1.7">
      <path d="M14 3H7a2 2 0 00-2 2v14a2 2 0 002 2h10a2 2 0 002-2V8z" />
      <path d="M14 3v5h5M9 13h6M9 17h4" />
    </svg>
  ),
  box: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="1.7">
      <path d="M21 8l-9-5-9 5v8l9 5 9-5z" /><path d="M3 8l9 5 9-5M12 13v8" />
    </svg>
  ),
  rows: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="1.7">
      <rect x="3" y="5" width="18" height="5" rx="1.5" />
      <rect x="3" y="14" width="18" height="5" rx="1.5" />
    </svg>
  ),
  plus: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="2"><path d="M12 5v14M5 12h14" /></svg>
  ),
  refresh: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="1.7">
      <path d="M3 12a9 9 0 0115.5-6.2L21 8" /><path d="M21 3v5h-5" />
      <path d="M21 12a9 9 0 01-15.5 6.2L3 16" /><path d="M3 21v-5h5" />
    </svg>
  ),
  search: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="1.7">
      <circle cx="11" cy="11" r="7" /><path d="M20 20l-3.6-3.6" />
    </svg>
  ),
  close: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="2"><path d="M6 6l12 12M18 6L6 18" /></svg>
  ),
  warn: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="1.7">
      <circle cx="12" cy="12" r="9" /><path d="M12 7v6M12 16h.01" />
    </svg>
  ),
  camera: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="1.7">
      <path d="M3 8.5A2.5 2.5 0 015.5 6h1.7l1.2-2h7.2l1.2 2h1.7A2.5 2.5 0 0121 8.5v9A2.5 2.5 0 0118.5 20h-13A2.5 2.5 0 013 17.5z" />
      <circle cx="12" cy="13" r="3.2" />
    </svg>
  ),
  tag: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="1.7">
      <path d="M20.6 13.4l-7.2 7.2a2 2 0 01-2.8 0l-7-7A2 2 0 013 12.2V5a2 2 0 012-2h7.2a2 2 0 011.4.6l7 7a2 2 0 010 2.8z" />
      <circle cx="7.5" cy="7.5" r="1.2" />
    </svg>
  ),
  grid: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="1.7">
      <rect x="3" y="3" width="7" height="7" rx="2" /><rect x="14" y="3" width="7" height="7" rx="2" />
      <rect x="3" y="14" width="7" height="7" rx="2" /><rect x="14" y="14" width="7" height="7" rx="2" />
    </svg>
  ),
  clock: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="1.7">
      <circle cx="12" cy="12" r="9" /><path d="M12 7.5V12l3 2" />
    </svg>
  ),
  check: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="1.7">
      <circle cx="12" cy="12" r="9" /><path d="M8.2 12.4l2.6 2.6 5-5.4" />
    </svg>
  ),
  checkPlain: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="2.2"><path d="M4 12.5l5 5 11-11" /></svg>
  ),
  users: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="1.7">
      <circle cx="9" cy="8" r="3.4" /><path d="M2.5 20c.9-3.5 3.3-5.2 6.5-5.2s5.6 1.7 6.5 5.2" />
      <path d="M17 5.2a3.2 3.2 0 010 5.8M18.5 20c-.3-1.6-.9-2.9-1.8-3.9" />
    </svg>
  ),
  logout: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="1.7">
      <path d="M14 4h4a2 2 0 012 2v12a2 2 0 01-2 2h-4" />
      <path d="M10 8l-4 4 4 4M6 12h9" />
    </svg>
  ),
  download: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="1.7">
      <path d="M12 3v12M7.5 10.5L12 15l4.5-4.5" /><path d="M4 20h16" />
    </svg>
  ),
  user: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="1.7">
      <circle cx="12" cy="8" r="3.6" /><path d="M5 20c1-3.7 3.7-5.6 7-5.6s6 1.9 7 5.6" />
    </svg>
  ),
  chevron: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="1.7"><path d="M9 6l6 6-6 6" /></svg>
  ),
  chevronDown: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="1.7"><path d="M6 9l6 6 6-6" /></svg>
  ),
  bell: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="1.7">
      <path d="M6 16v-5a6 6 0 1112 0v5l2 2H4z" /><path d="M10 20a2 2 0 004 0" />
    </svg>
  ),
  key: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="1.7">
      <circle cx="8" cy="15" r="4" /><path d="M10.8 12.2L20 3M16 7l3 3M13.5 9.5l2.5 2.5" />
    </svg>
  ),
};

/* Inline SVG icons. Ported from the vanilla templates; no icon package needed. */
const S = { fill: 'none', strokeLinecap: 'round', strokeLinejoin: 'round' };

export const Icon = {
  doc: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="1.8">
      <path d="M6 3h12v16l-3-2-3 2-3-2-3 2V3z" /><path d="M9 8h6M9 12h6" />
    </svg>
  ),
  plus: () => (
    <svg viewBox="0 0 24 24" fill="none" strokeWidth="2" strokeLinecap="round"><path d="M12 5v14M5 12h14" /></svg>
  ),
  refresh: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="1.8">
      <path d="M20 11a8 8 0 10-2.3 5.7" /><path d="M20 4v7h-7" />
    </svg>
  ),
  search: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="1.8"><circle cx="11" cy="11" r="7" /><path d="M16.5 16.5L21 21" /></svg>
  ),
  close: () => (
    <svg viewBox="0 0 24 24" fill="none" strokeWidth="2" strokeLinecap="round"><path d="M6 6l12 12M18 6L6 18" /></svg>
  ),
  warn: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="1.8">
      <path d="M12 9v4M12 17h.01" />
      <path d="M10.3 3.9L2.4 18a2 2 0 001.7 3h15.8a2 2 0 001.7-3L13.7 3.9a2 2 0 00-3.4 0z" />
    </svg>
  ),
  camera: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="1.8">
      <path d="M4 8h3l1.5-2h7L17 8h3v12H4z" /><circle cx="12" cy="13" r="3.2" />
    </svg>
  ),
  tag: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="1.8">
      <path d="M20.6 13.4l-7.2 7.2a2 2 0 01-2.8 0l-7-7A2 2 0 013 12.2V5a2 2 0 012-2h7.2a2 2 0 011.4.6l7 7a2 2 0 010 2.8z" />
      <circle cx="7.5" cy="7.5" r="1.2" />
    </svg>
  ),
  grid: () => (
    <svg viewBox="0 0 24 24" fill="none" strokeWidth="1.8" strokeLinejoin="round">
      <rect x="3" y="3" width="7" height="7" rx="1.5" /><rect x="14" y="3" width="7" height="7" rx="1.5" />
      <rect x="3" y="14" width="7" height="7" rx="1.5" /><rect x="14" y="14" width="7" height="7" rx="1.5" />
    </svg>
  ),
  clock: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="1.8">
      <circle cx="12" cy="12" r="9" /><path d="M12 8v4M12 16h.01" />
    </svg>
  ),
  check: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="1.8">
      <circle cx="12" cy="12" r="9" /><path d="M8.5 12.5l2.5 2.5 4.5-5" />
    </svg>
  ),
  users: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="1.8">
      <circle cx="9" cy="8" r="3.2" /><path d="M3 20c.8-3.2 3-4.8 6-4.8s5.2 1.6 6 4.8" />
      <path d="M17 8a3 3 0 010 6" />
    </svg>
  ),
  logout: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="1.8">
      <path d="M15 4h3a2 2 0 012 2v12a2 2 0 01-2 2h-3" /><path d="M10 8l-4 4 4 4M6 12h9" />
    </svg>
  ),
  download: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="1.8">
      <path d="M12 3v12M7 10l5 5 5-5" /><path d="M4 19h16" />
    </svg>
  ),
  user: () => (
    <svg viewBox="0 0 24 24" {...S} strokeWidth="1.8">
      <circle cx="12" cy="8" r="3.4" /><path d="M5 20c1-3.6 3.6-5.4 7-5.4s6 1.8 7 5.4" />
    </svg>
  ),
};

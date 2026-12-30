/* API client. Cookie session, JSON bodies, errors surfaced as Error(message). */

async function req(url, opts = {}) {
  const res = await fetch(url, { credentials: 'same-origin', ...opts });
  if (res.status === 401 || res.redirected) {
    throw Object.assign(new Error('unauthorized'), { code: 401 });
  }
  if (!res.ok) {
    const j = await res.json().catch(() => ({}));
    throw Object.assign(new Error(j.detail || `HTTP ${res.status}`), { code: res.status });
  }
  return res.json();
}

export const api = {
  // 200 with {user: null} when signed out, so boot never logs a console 401.
  me: () => req('/api/me').then(d => d.user),
  login: (employee_no, password) => req('/api/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ employee_no, password }),
  }),
  logout: () => req('/api/logout', { method: 'POST' }),
  changePassword: (current_password, new_password) => req('/api/me/password', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ current_password, new_password }),
  }),

  list: ({ status, q, from, to, employee } = {}) => {
    const p = new URLSearchParams({ limit: '200' });
    if (status) p.set('status', status);
    if (q) p.set('q', q);
    if (from) p.set('from_', from);
    if (to) p.set('to', to);
    if (employee) p.set('employee', employee);
    return req('/api/deliveries?' + p);
  },
  stats: () => req('/api/stats'),
  detail: id => req('/api/deliveries/' + id),
  create: body => req('/api/deliveries', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  }),
  update: (id, body) => req('/api/deliveries/' + id, {
    method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  }),
  setItems: (id, items) => req(`/api/deliveries/${id}/items`, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ items }),
  }),
  // Approval needs the photo itself: it is the evidence, and for the batch
  // endpoint also the thing the surat jalan number is read from.
  approveById: (id, file) => {
    const fd = new FormData();
    fd.append('file', file);
    return req(`/api/deliveries/${id}/approve`, { method: 'POST', body: fd });
  },
  approveByPhoto: file => {
    const fd = new FormData();
    fd.append('file', file);
    return req('/api/deliveries/approve', { method: 'POST', body: fd });
  },
  reject: (id, note) => req(`/api/deliveries/${id}/reject?` + new URLSearchParams(note ? { note } : {}),
    { method: 'POST' }),
  remove: id => req('/api/deliveries/' + id, { method: 'DELETE' }),

  extract: files => {
    const fd = new FormData();
    files.forEach(f => fd.append('files', f));
    return req('/api/extract', { method: 'POST', body: fd });
  },
  // One file per request so the dialog can paint each row as it lands. A batch
  // request is all-or-nothing: a slow photo holds every other row blank.
  extractOne: file => {
    const fd = new FormData();
    fd.append('files', file);
    return req('/api/extract', { method: 'POST', body: fd }).then(d => d.results[0]);
  },
  // Manual entry: store the photo as evidence, don't read it.
  upload: file => {
    const fd = new FormData();
    fd.append('file', file);
    return req('/api/upload', { method: 'POST', body: fd });
  },

  employees: () => req('/api/employees'),
  addEmployee: body => req('/api/employees', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  }),
  patchEmployee: (id, body) => req('/api/employees/' + id, {
    method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  }),

  // Fetched as a blob rather than navigated to: a dead session answers 303 to the
  // login page, which as a plain link looks like "export does nothing".
  exportXlsx: async ({ status, q, from, to, employee } = {}) => {
    const p = new URLSearchParams();
    if (status) p.set('status', status);
    if (q) p.set('q', q);
    if (from) p.set('from_', from);
    if (to) p.set('to', to);
    if (employee) p.set('employee', employee);
    const qs = p.toString();
    const res = await fetch('/api/export.xlsx' + (qs ? '?' + qs : ''),
      { credentials: 'same-origin' });
    if (!res.ok || res.redirected) {
      throw Object.assign(new Error('Sesi habis — masuk lagi untuk mengunduh.'), { code: 401 });
    }
    return { blob: await res.blob(), name: /filename="([^"]+)"/.exec(
      res.headers.get('content-disposition') || '')?.[1] || 'rekap-surat-jalan.xlsx' };
  },
};

/* Shared helpers. No date library: the app only shows ISO dates. */

export const STATUS_LABEL = {
  menunggu: 'Menunggu',
  perlu_cek: 'Perlu cek',
  terverifikasi: 'Terverifikasi',
  ditolak: 'Ditolak',
};

export const fmtDate = iso => {
  if (!iso) return '—';
  const d = new Date(iso + 'T00:00:00');
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString('id-ID', { day: 'numeric', month: 'short', year: 'numeric' });
};

export const nf = n => Number(n || 0).toLocaleString('id-ID', { maximumFractionDigits: 2 });

export const itemSummary = d => {
  const n = Number(d.item_count || 0);
  if (!n) return '—';
  return `${n} item · ${nf(d.total_qty)} qty`;
};

/* Files are stored under uploads/ with a random name; the API returns the path. */
export const photoUrl = path => '/uploads/' + encodeURIComponent(String(path).split('/').pop());

export function classNames(...parts) {
  return parts.filter(Boolean).join(' ');
}

import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { api } from './api.js';
import { STATUS_LABEL, fmtDate, nf, itemSummary } from './lib.js';
import { Icon } from './icons.jsx';
import UploadDialog from './UploadDialog.jsx';
import DetailDialog from './DetailDialog.jsx';
import EmployeesDialog from './EmployeesDialog.jsx';
import PasswordDialog from './PasswordDialog.jsx';

const FILTERS = [
  { key: '', label: 'Semua' },
  { key: 'menunggu', label: 'Menunggu' },
  { key: 'perlu_cek', label: 'Perlu cek' },
  { key: 'diterima', label: 'Diterima' },
  { key: 'ditolak', label: 'Ditolak' },
];

export default function App({ user, onLogout }) {
  const finance = user.role === 'finance';
  const [status, setStatus] = useState('');
  const [q, setQ] = useState('');
  const [from, setFrom] = useState('');
  const [to, setTo] = useState('');
  const [employee, setEmployee] = useState('');
  const [emps, setEmps] = useState([]);
  const [rows, setRows] = useState([]);
  const [stats, setStats] = useState(null);
  const [detailId, setDetailId] = useState(null);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [manualOpen, setManualOpen] = useState(false);
  const [empOpen, setEmpOpen] = useState(false);
  const [pwOpen, setPwOpen] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [exportErr, setExportErr] = useState('');
  const [approveErr, setApproveErr] = useState('');
  const approveRef = useRef(null);

  async function exportExcel() {
    setExporting(true); setExportErr('');
    try {
      const { blob, name } = await api.exportXlsx({ status, q, from, to, employee });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url; a.download = name;
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 4000);
    } catch (ex) {
      setExportErr(ex.message);
    } finally {
      setExporting(false);
    }
  }

  async function approveByPhoto(e) {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    setApproveErr('');
    try {
      await api.approveByPhoto(file);
      await load();
    } catch (ex) {
      setApproveErr(ex.message);
    }
  }

  const load = useCallback(async () => {
    try {
      const data = await api.list({ status, q, from, to, employee });
      setRows(data.deliveries || []);
      setStats(await api.stats());
    } catch (ex) {
      if (ex.code === 401) onLogout();
    }
  }, [status, q, from, to, employee, onLogout]);

  useEffect(() => {
    if (finance) api.employees().then(d => setEmps(d.employees || [])).catch(() => {});
  }, [finance]);

  useEffect(() => {
    const t = setTimeout(load, q ? 250 : 0);
    return () => clearTimeout(t);
  }, [load, q]);

  const s = stats || { n: 0, items: 0, total_qty: 0, perlu_cek: 0, diterima: 0 };

  const cards = useMemo(() => rows.map(d => {
    const bad = d.status === 'ditolak';
    return (
      <button className="row" key={d.id} type="button" onClick={() => setDetailId(d.id)}>
        <div className="top">
          <div className={`thumb${bad ? ' rejected' : ''}`}>{Icon.doc()}</div>
          <div className="meta">
            <div className="vendor">{d.company || 'Tanpa perusahaan'}</div>
            <div className="cat">{itemSummary(d)}</div>
          </div>
          <div className="amt num">{nf(d.total_qty)}</div>
        </div>
        <hr className="rule" />
        <div className="bottom">
          <span className="no">{Icon.tag()}{d.sj_no || '—'}</span>
          <span className={`pill p-${d.status}`}>{STATUS_LABEL[d.status] || d.status}</span>
          <span className="date">{fmtDate(d.sj_date)}</span>
        </div>
      </button>
    );
  }), [rows]);

  return (
    <>
      <aside className="side">
        <div className="brand">
          <img className="brand-mark" src="/static/logo-mark@2x.png" alt="" />
          <span>Perspic</span>
        </div>

        <div className="me">
          <div className="av">{user.name.slice(0, 2).toUpperCase()}</div>
          <div className="who">
            <b>{user.name}</b>
            <small>{finance ? 'Admin Keuangan' : user.employee_no}</small>
          </div>
          <button type="button" aria-label="Ganti kata sandi" title="Ganti kata sandi"
                  onClick={() => setPwOpen(true)}>{Icon.key()}</button>
          <button type="button" aria-label="Keluar" onClick={onLogout}>{Icon.logout()}</button>
        </div>

        <p className="nav-label">Menu</p>
        <nav className="nav">
          <button aria-current={status === '' ? 'page' : undefined} type="button" onClick={() => setStatus('')}>
            {Icon.grid()}Semua Dokumen <em className="badge">{s.n}</em>
          </button>
          <button data-filter="perlu_cek" aria-current={status === 'perlu_cek' ? 'page' : undefined}
                  type="button" onClick={() => setStatus('perlu_cek')}>
            {Icon.clock()}Perlu Dicek <em className="badge">{s.perlu_cek}</em>
          </button>
          <button aria-current={status === 'diterima' ? 'page' : undefined}
                  type="button" onClick={() => setStatus('diterima')}>
            {Icon.check()}Diterima <em className="badge">{s.diterima}</em>
          </button>
          {finance && (
            <button type="button" onClick={() => setEmpOpen(true)}>{Icon.users()}Karyawan</button>
          )}
        </nav>
      </aside>

      <main>
        {/* One action row: title, search, the two add-actions and Export Excel.
            Status filters drop to their own line directly above the table. */}
        <div className="topbar">
          <h1>Dashboard</h1>
          <div className="search">
            {Icon.search()}
            <input type="search" placeholder="Cari perusahaan, no. SJ, atau PO"
                   aria-label="Cari dokumen" value={q} onChange={e => setQ(e.target.value)} />
          </div>
          <div className="topbar-right">
            <button className="icon-btn" type="button" aria-label="Muat ulang" onClick={load}>
              {Icon.refresh()}
            </button>
            <button className="btn-ghost2" type="button" onClick={() => setManualOpen(true)}>
              {Icon.plus()}Tambah Manual
            </button>
            <button className="btn-primary" type="button" onClick={() => setUploadOpen(true)}>
              {Icon.plus()}Upload Surat Jalan
            </button>
            <input ref={approveRef} type="file" accept="image/*,application/pdf" hidden
                   onChange={approveByPhoto} />
            <button className="btn-ghost2" type="button" onClick={() => approveRef.current?.click()}>
              {Icon.check()} Dokument Approve
            </button>
            {finance && (
              <button className="ghost" type="button" onClick={exportExcel} disabled={exporting}>
                {Icon.download()}{exporting ? 'Menyiapkan…' : 'Export Excel'}
              </button>
            )}
          </div>
        </div>

        <section className="kpis">
          <div className="kpi k-total">
            <span className="ki">{Icon.doc()}</span>
            <div>
              <div className="k">Dokumen</div>
              <div className="v num">{s.n}<small>dokumen</small></div>
            </div>
          </div>
          <div className="kpi k-qty">
            <span className="ki">{Icon.box()}</span>
            <div>
              <div className="k">Total qty</div>
              <div className="v num">{nf(s.total_qty)}<small>unit</small></div>
            </div>
          </div>
          <div className="kpi k-items">
            <span className="ki">{Icon.rows()}</span>
            <div>
              <div className="k">Baris barang</div>
              <div className="v num">{s.items}<small>baris</small></div>
            </div>
          </div>
          <div className="kpi k-check">
            <span className="ki">{Icon.clock()}</span>
            <div>
              <div className="k">Perlu dicek</div>
              <div className="v num">{s.perlu_cek}<small>dokumen</small></div>
            </div>
          </div>
        </section>

        <div className="bar filterbar">
          <div className="filters" role="group" aria-label="Filter status">
            {FILTERS.map(f => (
              <button className="chip" key={f.key} aria-pressed={String(status === f.key)}
                      data-filter={f.key} type="button" onClick={() => setStatus(f.key)}>
                {f.label}
                {f.key === '' && <em>{s.n}</em>}
                {f.key === 'perlu_cek' && <em>{s.perlu_cek}</em>}
              </button>
            ))}
          </div>
          <div className="dfilters">
            <input type="date" aria-label="Dari tanggal" value={from} max={to || undefined}
                   onChange={e => setFrom(e.target.value)} />
            <span>–</span>
            <input type="date" aria-label="Sampai tanggal" value={to} min={from || undefined}
                   onChange={e => setTo(e.target.value)} />
            {finance && (
              <select aria-label="Filter karyawan" value={employee}
                      onChange={e => setEmployee(e.target.value)}>
                <option value="">Semua karyawan</option>
                {emps.map(e => (
                  <option key={e.id} value={e.id}>{e.name}</option>
                ))}
              </select>
            )}
            {(from || to || employee) && (
              <button className="btn-ghost2 mini" type="button"
                      onClick={() => { setFrom(''); setTo(''); setEmployee(''); }}>Reset</button>
            )}
          </div>
        </div>
        {approveErr && <div className="banner warn">{Icon.warn()}<div>{approveErr}</div></div>}
        {exportErr && <div className="banner warn">{Icon.warn()}<div>{exportErr}</div></div>}

        <div className="list">{cards}</div>

        <section className="panel">
          <div className="panel-head">
            <h2>Dokumen Terbaru</h2>
            <small>{rows.length} dokumen</small>
          </div>
          <table>
            <thead>
              <tr>
                <th scope="col">Perusahaan</th><th scope="col">No. Surat Jalan</th>
                <th scope="col">Tanggal</th><th scope="col">No. PO</th>
                <th scope="col" className="right">Barang</th>
                <th scope="col">Status</th>
              </tr>
            </thead>
            <tbody>
              {rows.map(d => (
                <tr key={d.id} onClick={() => setDetailId(d.id)}>
                  <td>
                    <div className="cell-vendor">
                      <div className={`sq${d.status === 'ditolak' ? ' bad' : ''}`}>
                        {(d.company || '—').slice(0, 2).toUpperCase()}
                      </div>
                      <div className="who">
                        <b>{d.company || '—'}</b>
                        <small>{d.employee_name || '—'}</small>
                      </div>
                    </div>
                  </td>
                  <td className="nowrap mono">{d.sj_no || '—'}</td>
                  <td className="nowrap">{fmtDate(d.sj_date)}</td>
                  <td className="nowrap mono">{d.po_no || '—'}</td>
                  <td className="num">{itemSummary(d)}</td>
                  <td><span className={`pill p-${d.status}`}>{STATUS_LABEL[d.status] || d.status}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="foot-row">
            {rows.length ? `Menampilkan 1–${rows.length} dari ${rows.length}` : 'Tidak ada data'}
          </div>
        </section>

        {rows.length === 0 && (
          <div className="empty">
            {Icon.doc()}
            <p>Belum ada surat jalan. Tekan Upload Surat Jalan untuk memulai.</p>
          </div>
        )}
      </main>

      <div className="dock-wrap">
        <nav className="dock" aria-label="Navigasi utama">
          <button type="button" aria-current={status === '' ? 'page' : undefined}
                  aria-label="Dokumen" onClick={() => setStatus('')}>{Icon.doc()}</button>
          <button type="button" aria-label="Perlu dicek" onClick={() => setStatus('perlu_cek')}>{Icon.clock()}</button>
          {finance && (
            <button type="button" aria-label="Export"
                    onClick={exportExcel} disabled={exporting}>{Icon.download()}</button>
          )}
          <button type="button" aria-label="Profil">{Icon.user()}</button>
        </nav>
        <button className="fab" type="button" aria-label="Upload surat jalan"
                onClick={() => setUploadOpen(true)}>{Icon.plus()}</button>
      </div>

      <UploadDialog open={uploadOpen} onClose={() => setUploadOpen(false)} onSaved={load} />
      <UploadDialog open={manualOpen} manual onClose={() => setManualOpen(false)} onSaved={load} />
      <DetailDialog open={detailId !== null} id={detailId} finance={finance} canEdit={true}
                    onClose={() => setDetailId(null)} onChanged={load} />
      {finance && <EmployeesDialog open={empOpen} onClose={() => setEmpOpen(false)} />}
      <PasswordDialog open={pwOpen} onClose={() => setPwOpen(false)} />
    </>
  );
}

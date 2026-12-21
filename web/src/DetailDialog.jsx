import { useEffect, useRef, useState } from 'react';
import { api } from './api.js';
import { STATUS_LABEL, fmtDate, nf, photoUrl } from './lib.js';
import { Icon } from './icons.jsx';
import ItemEditor from './ItemEditor.jsx';

const cleanItems = items => (items || [])
  .filter(it => it.name && it.name.trim())
  .map(it => ({
    name: it.name.trim(),
    qty: Number(it.qty || 1),
    unit: (it.unit || '').trim() || null,
    size: (it.size || '').trim() || null,
    material: (it.material || '').trim() || null,
  }));

export default function DetailDialog({ open, id, canEdit, finance, onClose, onChanged }) {
  const [doc, setDoc] = useState(null);
  const [editing, setEditing] = useState(false);
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);
  const dlgRef = useRef(null);
  const approveRef = useRef(null);

  async function approve(e) {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    setBusy(true); setErr('');
    try {
      await api.approveById(id, file);
      await reload();
      onChanged();
    } catch (ex) {
      setErr(ex.message);
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    const d = dlgRef.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);

  useEffect(() => {
    if (!open || !id) return;
    setDoc(null); setEditing(false); setErr('');
    api.detail(id).then(setDoc).catch(ex => setErr(ex.message));
  }, [open, id]);

  async function reload() {
    try { setDoc(await api.detail(id)); } catch (ex) { setErr(ex.message); }
  }

  async function save() {
    setBusy(true); setErr('');
    try {
      await api.update(id, {
        sj_no: doc.sj_no || null, sj_date: doc.sj_date || null, company: doc.company || null,
        ship_to: doc.ship_to || null, po_no: doc.po_no || null, jo_no: doc.jo_no || null,
      });
      await api.setItems(id, cleanItems(doc.items));
      setEditing(false);
      await reload();
      onChanged();
    } catch (ex) {
      setErr(ex.message);
    } finally {
      setBusy(false);
    }
  }

  async function act(fn) {
    setBusy(true); setErr('');
    try {
      await fn();
      onClose();
      onChanged();
    } catch (ex) {
      setErr(ex.message);
    } finally {
      setBusy(false);
    }
  }

  const set = (k, v) => setDoc({ ...doc, [k]: v });

  return (
    <dialog ref={dlgRef} onClick={e => { if (e.target === dlgRef.current) onClose(); }}>
      <div className="sheet">
        <div className="sheet-head">
          <h3>Detail Surat Jalan</h3>
          <button type="button" aria-label="Tutup" onClick={onClose}>{Icon.close()}</button>
        </div>

        <div className="sheet-body">
          {!doc && !err && <p style={{ color: 'var(--ink-2)', fontSize: 14 }}>Memuat…</p>}
          {err && <div className="err-note">{err}</div>}

          {doc && (
            <>
              <div style={{ display: 'flex', gap: 12, alignItems: 'center', marginBottom: 16 }}>
                <span className={`pill p-${doc.status}`}>{STATUS_LABEL[doc.status] || doc.status}</span>
                <span style={{ fontSize: 12, color: 'var(--ink-3)' }}>
                  Diunggah oleh {doc.employee_name || '—'}
                </span>
              </div>

              {editing ? (
                <>
                  <div className="grid2">
                    <div className="fld">
                      <label>No. Surat Jalan</label>
                      <input value={doc.sj_no || ''} onChange={e => set('sj_no', e.target.value)} />
                    </div>
                    <div className="fld">
                      <label>Tanggal</label>
                      <input type="date" value={doc.sj_date || ''} onChange={e => set('sj_date', e.target.value)} />
                    </div>
                  </div>
                  <div className="fld">
                    <label>Perusahaan</label>
                    <input value={doc.company || ''} onChange={e => set('company', e.target.value)} />
                  </div>
                  <div className="fld">
                    <label>Alamat kirim</label>
                    <input value={doc.ship_to || ''} onChange={e => set('ship_to', e.target.value)} />
                  </div>
                  <div className="grid2">
                    <div className="fld">
                      <label>No. PO</label>
                      <input value={doc.po_no || ''} onChange={e => set('po_no', e.target.value)} />
                    </div>
                    <div className="fld">
                      <label>No. JO</label>
                      <input value={doc.jo_no || ''} onChange={e => set('jo_no', e.target.value)} />
                    </div>
                  </div>
                  <div className="fld">
                    <label>Rincian barang</label>
                    <ItemEditor items={doc.items || []} onChange={items => set('items', items)} />
                  </div>                </>
              ) : (
                <>
                  <div className="grid2">
                    <div className="fld"><label>No. Surat Jalan</label><div>{doc.sj_no || '—'}</div></div>
                    <div className="fld"><label>Tanggal</label><div>{fmtDate(doc.sj_date)}</div></div>
                  </div>
                  <div className="fld"><label>Perusahaan</label><div>{doc.company || '—'}</div></div>
                  {doc.ship_to && <div className="fld"><label>Alamat kirim</label><div>{doc.ship_to}</div></div>}
                  <div className="grid2">
                    <div className="fld"><label>No. PO</label><div>{doc.po_no || '—'}</div></div>
                    <div className="fld"><label>No. JO</label><div>{doc.jo_no || '—'}</div></div>
                  </div>
                  {(doc.items || []).length > 0 && (
                    <div className="fld">
                      <label>Rincian barang</label>
                      <div className="items">
                        {doc.items.map(it => (
                          <div className="it" key={it.id}>
                            <span className="nm">{it.name}</span>
                            <span className="q">
                              {nf(it.qty)} {it.unit || ''}{it.size ? ` · ${it.size}` : ''}
                            </span>
                            <span className="am">{it.material || ''}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </>
              )}

              {doc.note && <div className="fld"><label>Catatan</label><div>{doc.note}</div></div>}

              {(doc.audit || []).length > 0 && (
                <div className="fld">
                  <label>Riwayat perubahan</label>
                  <div className="items">
                    {doc.audit.map(a => (
                      <div className="it" key={a.id}>
                        <span className="nm">{a.field}: {a.old_value} → {a.new_value}</span>
                        <span className="q">{a.actor}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {doc.image_path && (
                <div className="fld">
                  <label>Berkas asli</label>
                  <a href={photoUrl(doc.image_path)} target="_blank" rel="noopener noreferrer"
                     style={{ fontSize: 13, color: 'var(--blue)' }}>Buka foto dokumen</a>
                </div>
              )}
              {doc.approval_path && (
                <div className="fld">
                  <label>Bukti diterima</label>
                  <a href={photoUrl(doc.approval_path)} target="_blank" rel="noopener noreferrer"
                     style={{ fontSize: 13, color: 'var(--blue)' }}>Buka foto bukti</a>
                  {doc.approved_at && <div style={{ fontSize: 12, color: 'var(--ink-3)' }}>
                    {doc.approved_at}</div>}
                </div>
              )}
              {err && <div className="err-note">{err}</div>}
            </>
          )}
        </div>

        {doc && (
          <div className="sheet-foot">
            {!editing && canEdit && (
              <button className="btn-ghost2" type="button" onClick={() => setEditing(true)}>Perbaiki angka</button>
            )}
            {editing && (
              <button className="btn-primary" type="button" disabled={busy} onClick={save}>Simpan Perubahan</button>
            )}
            {!editing && finance && doc.status !== 'diterima' && (
              <>
                <input ref={approveRef} type="file" accept="image/*,application/pdf"
                       hidden onChange={approve} />
                <button className="btn-primary" type="button" disabled={busy}
                        onClick={() => approveRef.current?.click()}>
                  Diterima
                </button>
              </>
            )}
            {!editing && finance && doc.status !== 'ditolak' && (
              <button className="btn-ghost2" type="button" disabled={busy} onClick={() => {
                const note = window.prompt('Alasan ditolak (opsional):');
                if (note === null) return;
                act(() => api.reject(id, note.trim()));
              }}>Tolak</button>
            )}
            {!editing && finance && (
              <button className="btn-ghost2 danger" type="button" disabled={busy} onClick={() => {
                if (!window.confirm('Hapus dokumen ini? Foto aslinya ikut terhapus.')) return;
                act(() => api.remove(id));
              }}>Hapus</button>
            )}
          </div>
        )}
      </div>
    </dialog>
  );
}

import { useEffect, useRef, useState } from 'react';
import { api } from './api.js';
import { photoUrl } from './lib.js';
import { Icon } from './icons.jsx';
import ItemEditor from './ItemEditor.jsx';

const MAX_BATCH = 20;
const MAX_BYTES = 10 * 1024 * 1024;

const isPdf = p => String(p).toLowerCase().endsWith('.pdf');

function RowFields({ fields, onChange }) {
  const set = (k, v) => onChange({ ...fields, [k]: v });
  return (
    <>
      <div className="grid2">
        <div className="fld">
          <label>No. Surat Jalan</label>
          <input value={fields.sj_no || ''} onChange={e => set('sj_no', e.target.value)} />
        </div>
        <div className="fld">
          <label>Tanggal</label>
          <input type="date" value={fields.sj_date || ''} onChange={e => set('sj_date', e.target.value)} />
        </div>
      </div>
      <div className="fld">
        <label>Perusahaan tujuan</label>
        <input value={fields.company || ''} onChange={e => set('company', e.target.value)} />
      </div>
      <div className="fld">
        <label>Alamat kirim</label>
        <input value={fields.ship_to || ''} onChange={e => set('ship_to', e.target.value)} />
      </div>
      <div className="grid2">
        <div className="fld">
          <label>No. PO</label>
          <input value={fields.po_no || ''} onChange={e => set('po_no', e.target.value)} />
        </div>
        <div className="fld">
          <label>No. JO</label>
          <input value={fields.jo_no || ''} onChange={e => set('jo_no', e.target.value)} />
        </div>
      </div>
    </>
  );
}

export default function UploadDialog({ open, onClose, onSaved }) {
  const [batch, setBatch] = useState([]);        // [{image, fields, problems, duplicate, saved}]
  const [editing, setEditing] = useState(-1);
  const [busy, setBusy] = useState(false);
  const [picked, setPicked] = useState(0);
  const [err, setErr] = useState('');
  const [note, setNote] = useState('');
  const fileRef = useRef(null);
  const dlgRef = useRef(null);

  useEffect(() => {
    const d = dlgRef.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);

  function reset() {
    setBatch([]); setEditing(-1); setBusy(false); setPicked(0); setErr(''); setNote('');
    if (fileRef.current) fileRef.current.value = '';
  }
  function close() { reset(); onClose(); }

  async function pick(e) {
    const files = [...(e.target.files || [])];
    if (!files.length) return;
    if (files.length > MAX_BATCH) { setErr(`Maks ${MAX_BATCH} foto sekali unggah.`); return; }
    const big = files.find(f => f.size > MAX_BYTES);
    if (big) { setErr(`"${big.name}" terlalu besar (maks 10 MB).`); return; }
    setErr(''); setPicked(files.length); setBusy(true);
    try {
      const data = await api.extract(files);
      setBatch((data.results || []).map(r => ({ ...r, saved: false })));
    } catch (ex) {
      setErr(ex.message);
    } finally {
      setBusy(false);
    }
  }

  // A row without a stored image cannot be created; failed rows are report-only.
  const pending = batch.filter(b => !b.saved && !b.duplicate && !b.error && b.image);
  const done = batch.filter(b => b.saved).length;
  const skipped = batch.filter(b => b.duplicate && !b.saved).length;

  async function saveAll() {
    setBusy(true); setErr('');
    const failed = [];
    let ok = 0;
    for (let i = 0; i < batch.length; i++) {
      const b = batch[i];
      if (b.saved || b.duplicate || b.error || !b.image) continue;
      const f = b.fields || {};
      try {
        await api.create({
          sj_no: f.sj_no || null, sj_date: f.sj_date || null, company: f.company || null,
          ship_to: f.ship_to || null, po_no: f.po_no || null, jo_no: f.jo_no || null,
          items: (f.items || []).filter(it => it.name && it.name.trim()),
          image_path: b.image, source: f.source || 'manual',
          status: (b.problems || []).length ? 'perlu_cek' : 'menunggu',
        });
        setBatch(prev => prev.map((x, idx) => (idx === i ? { ...x, saved: true } : x)));
        ok++;
      } catch (ex) {
        failed.push(`Foto ${i + 1}: ${ex.message}`);
      }
    }
    setBusy(false);
    setNote(`${ok} tersimpan` + (skipped ? ` · ${skipped} dilewati karena duplikat` : ''));
    if (failed.length) setErr(failed.join('\n'));
    onSaved();
    if (!failed.length) setTimeout(close, 900);
  }

  function setFields(i, fields) {
    setBatch(prev => prev.map((x, idx) => (idx === i ? { ...x, fields } : x)));
  }

  return (
    <dialog ref={dlgRef} onClose={reset} onClick={e => { if (e.target === dlgRef.current) close(); }}>
      <div className="sheet">
        <div className="sheet-head">
          <h3>{batch.length ? `${batch.length} surat jalan terbaca` : 'Upload Surat Jalan'}</h3>
          <button type="button" aria-label="Tutup" onClick={close}>{Icon.close()}</button>
        </div>

        <div className="sheet-body">
          <input ref={fileRef} type="file" accept="image/*,application/pdf" multiple hidden
                 onChange={pick} />
          <div className={`drop${picked ? ' compact' : ''}`} role="button" tabIndex={0}
               aria-label="Pilih foto surat jalan, bisa banyak sekaligus"
               onClick={() => fileRef.current?.click()}
               onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); fileRef.current?.click(); } }}>
            <div className="circ">{Icon.camera()}</div>
            <div style={{ textAlign: picked ? 'left' : 'center' }}>
              <b>{picked ? `${picked} foto dipilih` : 'Ambil / pilih foto surat jalan'}</b>
              <small>{picked ? 'menunggu hasil baca…' : 'Bisa banyak sekaligus — tiap foto jadi satu dokumen'}</small>
            </div>
          </div>

          {busy && (
            <div className="progress">
              <span>Membaca dokumen…</span>
              <div className="bar-i"><i /></div>
            </div>
          )}

          {batch.length > 0 && (
            <>
              <p className="batch-hint">Klik satu baris untuk memperbaiki hasil bacanya.</p>
              <div className="batch">
                {batch.map((b, i) => {
                  const f = b.fields || {};
                  const dup = b.duplicate && !b.saved;
                  const gaps = (b.problems || []).length;
                  const bad = !!b.error;
                  const cls = bad || dup ? 'b-dup' : gaps ? 'b-warn' : 'b-ok';
                  const tag = b.saved ? 'Tersimpan' : bad ? 'Gagal' : dup ? 'Duplikat'
                    : gaps ? `${gaps} perlu dicek` : 'Siap';
                  const sub = b.error || [f.company, f.sj_date,
                    (f.items || []).length ? `${f.items.length} item` : null]
                    .filter(Boolean).join(' · ') || 'belum terbaca';
                  return (
                    <button className={`brow ${cls}`} type="button" key={i} onClick={() => setEditing(i)}>
                      <span className="bimg">
                        {b.image && !isPdf(b.image) ? <img alt="" src={photoUrl(b.image)} /> : Icon.doc()}
                      </span>
                      <span className="bmeta">
                        <b>{f.sj_no || b.name || `Foto ${i + 1}`}</b><small>{sub}</small>
                      </span>
                      <span className="btag">{tag}</span>
                    </button>
                  );
                })}
              </div>
            </>
          )}

          {editing >= 0 && batch[editing] && (
            <div className="ed">
              <div className="ed-head">
                <b>Foto {editing + 1}</b>
                <button className="btn-ghost2 mini" type="button" onClick={() => setEditing(-1)}>Tutup</button>
              </div>
              {batch[editing].image && isPdf(batch[editing].image)
                ? <a className="ed-link" href={photoUrl(batch[editing].image)} target="_blank"
                     rel="noopener noreferrer">Buka dokumen PDF</a>
                : batch[editing].image
                  ? <img className="ed-photo" alt="Foto surat jalan" src={photoUrl(batch[editing].image)} />
                  : <div className="err-note">{batch[editing].error || 'File tidak terbaca'}</div>}
              {(batch[editing].problems || []).length > 0 && (
                <div className="err-note">{batch[editing].problems.join(' · ')}</div>
              )}              {batch[editing].duplicate && (
                <div className="err-note">
                  Nomor surat jalan sudah ada (dokumen #{batch[editing].duplicate.id}) — baris ini dilewati saat simpan.
                </div>
              )}
              <RowFields fields={batch[editing].fields || {}} onChange={f => setFields(editing, f)} />
              <div className="fld">
                <label>Rincian barang</label>
                <ItemEditor items={(batch[editing].fields || {}).items || []}
                            onChange={items => setFields(editing, { ...batch[editing].fields, items })} />
              </div>
            </div>
          )}

          {note && <div className="saved-note">{note}</div>}
          {err && <div className="err-note" style={{ whiteSpace: 'pre-line' }}>{err}</div>}
        </div>

        {batch.length > 0 && (
          <div className="sheet-foot">
            <button className="btn-ghost2" type="button" onClick={reset}>Pilih ulang</button>
            <button className="btn-primary" type="button" disabled={busy || pending.length === 0}
                    onClick={saveAll}>
              {pending.length ? `Simpan ${pending.length} dokumen` : 'Semua tersimpan'}
            </button>
          </div>
        )}
      </div>
    </dialog>
  );
}

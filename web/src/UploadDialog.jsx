import { useEffect, useRef, useState } from 'react';
import { api } from './api.js';
import { photoUrl } from './lib.js';
import { Icon } from './icons.jsx';
import ItemEditor, { blankItem } from './ItemEditor.jsx';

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

export default function UploadDialog({ open, onClose, onSaved, manual = false }) {
  const [batch, setBatch] = useState([]);        // [{image, fields, problems, duplicate, saved}]
  const [editing, setEditing] = useState(-1);
  const [busy, setBusy] = useState(false);
  const [picked, setPicked] = useState(0);
  const [err, setErr] = useState('');
  const [note, setNote] = useState('');
  const fileRef = useRef(null);
  const photoRef = useRef(null);
  const dlgRef = useRef(null);

  useEffect(() => {
    const d = dlgRef.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);

  // Manual mode starts with one blank typed row instead of a file picker.
  useEffect(() => {
    if (open && manual && batch.length === 0) {
      setBatch([{ image: null, manual: true, fields: { items: [blankItem()] },
                  problems: [], saved: false }]);
      setEditing(0);
    }
  }, [open, manual]);

  function reset() {
    setBatch([]); setEditing(-1); setBusy(false); setPicked(0); setErr(''); setNote('');
    if (fileRef.current) fileRef.current.value = '';
  }
  function close() { reset(); onClose(); }

  function addManual() {
    setBatch(prev => [...prev, {
      image: null, manual: true, fields: { items: [blankItem()] },
      problems: [], saved: false,
    }]);
    setEditing(batch.length);
  }

  // Manual row: attach a photo without reading it. The row is typed, so the
  // picture is evidence on the record, not a source of fields.
  async function attachPhoto(e) {
    const file = (e.target.files || [])[0];
    e.target.value = '';
    const i = editing;
    if (!file || i < 0) return;
    if (file.size > MAX_BYTES) { setErr(`"${file.name}" terlalu besar (maks 10 MB).`); return; }
    setErr(''); setBusy(true);
    try {
      const { image } = await api.upload(file);
      setBatch(prev => prev.map((x, idx) => (idx === i ? { ...x, image } : x)));
    } catch (ex) {
      setErr(ex.message);
    } finally {
      setBusy(false);
    }
  }

  function detachPhoto() {
    setBatch(prev => prev.map((x, idx) => (idx === editing ? { ...x, image: null } : x)));
  }

  async function pick(e) {
    const files = [...(e.target.files || [])];
    if (!files.length) return;
    if (files.length > MAX_BATCH) { setErr(`Maks ${MAX_BATCH} foto sekali unggah.`); return; }
    const big = files.find(f => f.size > MAX_BYTES);
    if (big) { setErr(`"${big.name}" terlalu besar (maks 10 MB).`); return; }
    setErr(''); setPicked(files.length); setBusy(true);
    setBatch([]);

    // One request per photo. A single vision call here ranges from 9 s to 130 s, so
    // a batch response would leave every row blank until the slowest photo lands.
    // Four at a time keeps the shared API from rate-limiting a big pick.
    const rows = files.map(f => ({ image: null, name: f.name, fields: {},
                                   problems: [], pending: true, saved: false }));
    setBatch(rows);
    let next = 0;
    async function worker() {
      while (next < files.length) {
        const i = next++;
        let row;
        try {
          row = { ...(await api.extractOne(files[i])), saved: false };
        } catch (ex) {
          row = { image: null, name: files[i].name, fields: {}, saved: false,
                  error: ex.message, problems: [ex.message], duplicate: null };
        }
        rows[i] = row;
        setBatch([...rows]);
      }
    }
    try {
      await Promise.all(Array.from({ length: Math.min(4, files.length) }, worker));
    } finally {
      setBusy(false);
    }
  }

  // A failed row is report-only. A manual row has no photo on purpose, so it is
  // still saveable.
  const pending = batch.filter(b => !b.saved && !b.duplicate &&
    (b.manual || (!b.error && b.image)));
  const done = batch.filter(b => b.saved).length;
  const skipped = batch.filter(b => b.duplicate && !b.saved).length;

  async function saveAll() {
    setBusy(true); setErr('');
    const failed = [];
    let ok = 0;
    for (let i = 0; i < batch.length; i++) {
      const b = batch[i];
      if (b.saved || b.duplicate || (!b.manual && (b.error || !b.image))) continue;
      const f = b.fields || {};
      try {
        await api.create({
          sj_no: f.sj_no || null, sj_date: f.sj_date || null, company: f.company || null,
          ship_to: f.ship_to || null, po_no: f.po_no || null, jo_no: f.jo_no || null,
          items: (f.items || []).filter(it => it.name && it.name.trim()),
          image_path: b.image || null, source: b.manual ? 'manual' : 'ocr',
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
          <h3>{manual ? 'Tambah Surat Jalan'
            : batch.length ? `${batch.length} surat jalan terbaca` : 'Upload Surat Jalan'}</h3>
          <button type="button" aria-label="Tutup" onClick={close}>{Icon.close()}</button>
        </div>

        <div className="sheet-body">
          <input ref={fileRef} type="file" accept="image/*,application/pdf" multiple hidden
                 onChange={pick} />
          {!manual && (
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
          )}

          {busy && (
            <div className="progress">
              <span>Membaca dokumen…</span>
              <div className="bar-i"><i /></div>
            </div>
          )}

          {batch.length > 0 && (
            <>
              <p className="batch-hint">
                {manual ? 'Isi kolom di bawah, lalu simpan.'
                  : 'Klik satu baris untuk memperbaiki hasil bacanya.'}
              </p>
              <div className="batch">
                {batch.map((b, i) => {
                  const f = b.fields || {};
                  const dup = b.duplicate && !b.saved;
                  const gaps = (b.problems || []).length;
                  const bad = !!b.error;
                  const cls = bad || dup ? 'b-dup' : gaps ? 'b-warn' : 'b-ok';
                  const tag = b.saved ? 'Tersimpan' : b.pending ? 'Membaca…'
                    : b.manual ? 'Manual'
                    : bad ? 'Gagal' : dup ? 'Duplikat'
                    : gaps ? `${gaps} perlu dicek` : 'Siap';
                  const sub = b.error || [f.company, f.sj_date,
                    (f.items || []).length ? `${f.items.length} item` : null]
                    .filter(Boolean).join(' · ') || (b.pending ? 'menunggu hasil baca…'
                    : b.manual ? 'diisi tangan' : 'belum terbaca');
                  return (
                    <button className={`brow ${cls}`} type="button" key={i} onClick={() => setEditing(i)}>
                      <span className="bimg">
                        {b.image && !isPdf(b.image) ? <img alt="" src={photoUrl(b.image)} /> : Icon.doc()}
                      </span>
                      <span className="bmeta">
                        <b>{f.sj_no || b.name || (b.manual ? 'Dokumen manual' : `Foto ${i + 1}`)}</b>
                        <small>{sub}</small>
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
                <b>{batch[editing].manual ? 'Dokumen manual' : `Foto ${editing + 1}`}</b>
                <button className="btn-ghost2 mini" type="button" onClick={() => setEditing(-1)}>Tutup</button>
              </div>
              {batch[editing].manual ? (
                <>
                  <input ref={photoRef} type="file" accept="image/*,application/pdf" hidden
                         onChange={attachPhoto} />
                  {batch[editing].image
                    ? <div className="photo-attached">
                        {isPdf(batch[editing].image)
                          ? <a className="ed-link" href={photoUrl(batch[editing].image)}
                               target="_blank" rel="noopener noreferrer">Buka dokumen PDF</a>
                          : <img className="ed-photo" alt="Foto surat jalan"
                                 src={photoUrl(batch[editing].image)} />}
                        <button className="btn-ghost2 mini" type="button" onClick={detachPhoto}>
                          Hapus foto</button>
                      </div>
                    : <button className="attach" type="button" disabled={busy}
                              onClick={() => photoRef.current?.click()}>
                        {Icon.camera()}
                        <span><b>Lampirkan foto</b><small>opsional</small></span>
                      </button>}
                </>
              ) : batch[editing].image && isPdf(batch[editing].image)
                  ? <a className="ed-link" href={photoUrl(batch[editing].image)} target="_blank"
                       rel="noopener noreferrer">Buka dokumen PDF</a>
                  : batch[editing].image
                    ? <img className="ed-photo" alt="Foto surat jalan" src={photoUrl(batch[editing].image)} />
                    : <div className="err-note">{batch[editing].error || 'File tidak terbaca'}</div>}
              {(batch[editing].problems || []).length > 0 && (
                <div className="err-note">{batch[editing].problems.join(' · ')}</div>
              )}
              {batch[editing].duplicate && (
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
            <button className="btn-ghost2" type="button" onClick={manual ? close : reset}>
              {manual ? 'Batal' : 'Pilih ulang'}</button>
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

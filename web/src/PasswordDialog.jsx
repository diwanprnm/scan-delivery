import { useEffect, useRef, useState } from 'react';
import { api } from './api.js';
import { Icon } from './icons.jsx';

export default function PasswordDialog({ open, onClose }) {
  const [cur, setCur] = useState('');
  const [next, setNext] = useState('');
  const [confirm, setConfirm] = useState('');
  const [err, setErr] = useState('');
  const [ok, setOk] = useState('');
  const [busy, setBusy] = useState(false);
  const dlgRef = useRef(null);

  useEffect(() => {
    const d = dlgRef.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);

  useEffect(() => {
    if (open) { setCur(''); setNext(''); setConfirm(''); setErr(''); setOk(''); }
  }, [open]);

  async function save() {
    setErr(''); setOk('');
    if (next.length < 6) { setErr('Kata sandi baru minimal 6 karakter'); return; }
    if (next !== confirm) { setErr('Konfirmasi tidak cocok'); return; }
    setBusy(true);
    try {
      await api.changePassword(cur, next);
      setCur(''); setNext(''); setConfirm('');
      setOk('Kata sandi diganti.');
    } catch (ex) {
      setErr(ex.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <dialog ref={dlgRef} onCancel={e => e.preventDefault()}>
      <div className="sheet">
        <div className="sheet-head">
          <h3>Ganti Kata Sandi</h3>
          <button type="button" aria-label="Tutup" onClick={onClose}>{Icon.close()}</button>
        </div>
        <div className="sheet-body">
          <div className="fld">
            <label>Kata sandi lama</label>
            <input type="password" autoComplete="current-password" value={cur}
                   onChange={e => setCur(e.target.value)} />
          </div>
          <div className="fld">
            <label>Kata sandi baru</label>
            <input type="password" autoComplete="new-password" value={next}
                   onChange={e => setNext(e.target.value)} />
          </div>
          <div className="fld">
            <label>Ulangi kata sandi baru</label>
            <input type="password" autoComplete="new-password" value={confirm}
                   onChange={e => setConfirm(e.target.value)} />
          </div>
          {err && <div className="err-note">{err}</div>}
          {ok && <div className="saved-note">{ok}</div>}
        </div>
        <div className="sheet-foot">
          <button className="btn-primary" type="button" disabled={busy} onClick={save}>
            {busy ? 'Menyimpan…' : 'Simpan Kata Sandi'}
          </button>
        </div>
      </div>
    </dialog>
  );
}

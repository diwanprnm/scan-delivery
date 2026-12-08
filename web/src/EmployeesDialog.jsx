import { useEffect, useRef, useState } from 'react';
import { api } from './api.js';
import { Icon } from './icons.jsx';

export default function EmployeesDialog({ open, onClose }) {
  const [rows, setRows] = useState([]);
  const [no, setNo] = useState('');
  const [name, setName] = useState('');
  const [pw, setPw] = useState('ganti-saya');
  const [err, setErr] = useState('');
  const dlgRef = useRef(null);

  useEffect(() => {
    const d = dlgRef.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);

  async function load() {
    try { setRows((await api.employees()).employees || []); } catch (ex) { setErr(ex.message); }
  }
  useEffect(() => { if (open) load(); }, [open]);

  async function toggle(e) {
    try {
      await api.patchEmployee(e.id, { active: e.active ? 0 : 1 });
      await load();
    } catch (ex) { setErr(ex.message); }
  }
  async function changePw(e) {
    const next = window.prompt('Kata sandi baru untuk karyawan ini:');
    if (!next) return;
    if (next.length < 6) { setErr('Minimal 6 karakter'); return; }
    try { await api.patchEmployee(e.id, { password: next }); window.alert('Sandi diganti.'); }
    catch (ex) { setErr(ex.message); }
  }
  async function add() {
    setErr('');
    try {
      await api.addEmployee({ employee_no: no.trim(), name: name.trim(), password: pw });
      setNo(''); setName('');
      await load();
    } catch (ex) { setErr(ex.message); }
  }

  return (
    <dialog ref={dlgRef} onClick={ev => { if (ev.target === dlgRef.current) onClose(); }}>
      <div className="sheet">
        <div className="sheet-head">
          <h3>Karyawan</h3>
          <button type="button" aria-label="Tutup" onClick={onClose}>{Icon.close()}</button>
        </div>
        <div className="sheet-body">
          <div className="items">
            {rows.map(e => (
              <div className="it" key={e.id}>
                <span className="nm" style={{ opacity: e.active ? 1 : 0.45 }}>{e.name}</span>
                <span className="q">{e.employee_no}</span>
                <span className="q">{e.role === 'finance' ? 'finance' : 'karyawan'}</span>
                <button className="btn-ghost2 mini" type="button" onClick={() => toggle(e)}>
                  {e.active ? 'Nonaktifkan' : 'Aktifkan'}
                </button>
                <button className="btn-ghost2 mini" type="button" onClick={() => changePw(e)}>Sandi</button>
              </div>
            ))}
          </div>

          <div style={{ marginTop: 18 }}>
            <div className="grid2">
              <div className="fld">
                <label>Nomor pegawai</label>
                <input placeholder="KRY-00124" value={no} onChange={e => setNo(e.target.value)} />
              </div>
              <div className="fld">
                <label>Nama</label>
                <input value={name} onChange={e => setName(e.target.value)} />
              </div>
            </div>
            <div className="fld">
              <label>Kata sandi awal</label>
              <input value={pw} onChange={e => setPw(e.target.value)} />
            </div>
            {err && <div className="err-note">{err}</div>}
          </div>
        </div>
        <div className="sheet-foot">
          <button className="btn-primary" type="button" onClick={add}>Tambah Karyawan</button>
        </div>
      </div>
    </dialog>
  );
}

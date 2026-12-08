import { useState } from 'react';
import { api } from './api.js';
import { Icon } from './icons.jsx';

export default function Login({ onLogin }) {
  const [no, setNo] = useState('');
  const [pw, setPw] = useState('');
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setErr('');
    setBusy(true);
    try {
      onLogin(await api.login(no.trim(), pw));
    } catch (ex) {
      setErr(ex.message === 'unauthorized' ? 'Sesi habis, coba lagi.' : ex.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="login-body">
      <aside className="login-side" aria-hidden="true">
        <div className="ls-brand">
          <div className="tile">{Icon.doc()}</div>
          <span>Rekap Surat Jalan</span>
        </div>
        <div className="ls-copy">
          <h2>Semua surat jalan<br />dalam satu rekap.</h2>
          <p>Foto dokumen, biarkan OCR membaca nomornya, lalu verifikasi. Tanpa input ulang manual.</p>
          <ul>
            <li>{Icon.plus()}Upload banyak foto sekaligus</li>
            <li>{Icon.check()}Nomor SJ, PO, dan rincian barang terbaca otomatis</li>
            <li>{Icon.download()}Export rekap ke Excel kapan saja</li>
          </ul>
        </div>
        <p className="ls-foot">Rekap Surat Jalan · internal</p>
      </aside>

      <div className="wrap">
        <div className="mark" aria-hidden="true">{Icon.doc()}</div>
        <h1>Selamat datang</h1>
        <p className="lede">Masuk untuk mulai mengumpulkan surat jalan</p>

        <form className="card" onSubmit={submit}>
          <h2>Masuk</h2>
          <p className="hint">Gunakan nomor pegawai yang diberikan admin</p>
          {err && <div className="err" role="alert">{err}</div>}

          <div className="field">
            <label htmlFor="emp">Nomor pegawai</label>
            <input id="emp" type="text" autoComplete="username" placeholder="contoh: KRY-00124"
                   value={no} onChange={e => setNo(e.target.value)} required autoFocus />
          </div>

          <div className="field">
            <label htmlFor="pw">Kata sandi</label>
            <input id="pw" type="password" autoComplete="current-password"
                   placeholder="Masukkan kata sandi"
                   value={pw} onChange={e => setPw(e.target.value)} required />
          </div>

          <button className="btn-login" type="submit" disabled={busy}>
            {busy ? 'Memeriksa…' : 'Masuk'}
          </button>
        </form>

        <p className="foot">Butuh bantuan? Hubungi admin keuangan</p>
      </div>
    </div>
  );
}

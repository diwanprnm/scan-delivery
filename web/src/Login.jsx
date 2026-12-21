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
        {/* Mobile only: the desktop panel carries the full lockup instead. */}
        <div className="ls-brand">
          <img className="ls-mark" src="/static/logo-mark@2x.png" alt="" />
          <span>Perspic</span>
        </div>
        {/* The mark carries the panel; no marketing copy under it. */}
        <div className="ls-logo">
          <picture>
            <source media="(min-width: 900px)" srcSet="/static/logo-full-white.png" />
            <img src="/static/logo-full.png" alt="Perspic" />
          </picture>
        </div>
        <p className="ls-foot">Perspic · internal</p>
      </aside>

      <div className="wrap">
        <div className="mark" aria-hidden="true">
          <img src="/static/logo-mark@2x.png" alt="" />
        </div>
        <h1>Masuk</h1>
        <p className="lede">Nomor pegawai dan kata sandi dari admin keuangan</p>

        <form className="card" onSubmit={submit}>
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

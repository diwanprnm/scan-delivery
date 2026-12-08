import { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { api } from './api.js';
import App from './App.jsx';
import Login from './Login.jsx';
import './tokens.css';
import './styles.css';

function Root() {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    api.me().then(setUser).catch(() => setUser(null)).finally(() => setReady(true));
  }, []);

  function logout() {
    api.logout().finally(() => setUser(null));
  }

  // The app is a two-column flex layout (sidebar + main). Rendering it inside a
  // wrapper div would add an extra flex item without display:contents, so the
  // shell owns its own fragment instead.
  if (!ready) return null;
  if (!user) return <Login onLogin={setUser} />;
  return <App user={user} onLogout={logout} />;
}

createRoot(document.getElementById('root')).render(<Root />);

// PWA shell cache; API and uploads always go to the network.
if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => navigator.serviceWorker.register('/sw.js').catch(() => {}));
}

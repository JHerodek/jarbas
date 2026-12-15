// Must stay the first import: fills in crypto.randomUUID before any module uses it.
import './lib/polyfills';
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router';
import { ErrorBoundary } from './components/ErrorBoundary';
import App from './App';
import { initApiBase, limparApiUrlAntigo } from './lib/api';
import { relatarAoLog } from './lib/diagnostico';
import './index.css';

function applyTheme() {
  try {
    const raw = localStorage.getItem('openjarvis-settings');
    const settings = raw ? JSON.parse(raw) : {};
    const theme = settings.theme || 'dark';
    if (theme === 'dark') {
      document.documentElement.classList.add('dark');
      document.documentElement.classList.remove('light');
    } else if (theme === 'light') {
      document.documentElement.classList.add('light');
      document.documentElement.classList.remove('dark');
    }
  } catch { /* use system default */ }
}

applyTheme();
limparApiUrlAntigo();

// Erros que ninguém tratou vão para o log do servidor (Configurações > Baixar log).
window.addEventListener('error', (evento) => relatarAoLog('interface', evento.error ?? evento.message));
window.addEventListener('unhandledrejection', (evento) => relatarAoLog('interface', evento.reason));

// Versões antigas registravam um service worker (PWA) que podia servir a tela
// sem o servidor. Remove o que sobrou, para a tela nunca abrir "de cache".
if ('serviceWorker' in navigator) {
  navigator.serviceWorker
    .getRegistrations()
    .then((registros) => registros.forEach((r) => void r.unregister()))
    .catch(() => {});
  if ('caches' in window) {
    caches.keys().then((chaves) => chaves.forEach((c) => void caches.delete(c))).catch(() => {});
  }
}

// Fetch the API base URL from the Tauri backend before rendering.
// This ensures JARVIS_PORT is defined in one place (the Rust backend).
// In non-Tauri environments this is a no-op.
initApiBase().finally(() => {
  createRoot(document.getElementById('root')!).render(
    <StrictMode>
      <ErrorBoundary>
        <BrowserRouter>
          <App />
        </BrowserRouter>
      </ErrorBoundary>
    </StrictMode>,
  );
});

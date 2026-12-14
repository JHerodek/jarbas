import { useEffect, useState } from 'react';
import { Outlet, useNavigate } from 'react-router';
import { Menu } from 'lucide-react';
import { ApprovalBell } from './ApprovalBell';
import { IndicadorMotor } from './IndicadorMotor';
import { SystemPulse } from './SystemPulse';
import { ColunaTelemetria } from '../layout/ColunaTelemetria';
import { MenuLateral } from '../layout/MenuLateral';
import { PainelAvatar } from '../layout/PainelAvatar';
import { useAppStore } from '../lib/store';
import { checkHealth } from '../lib/api';
import { central } from '../i18n/pt-BR/central';
import { navegacao } from '../i18n/pt-BR/navegacao';

/** Central de comando: cabeçalho, menu, área central, avatar e telemetria. */
export function Layout() {
  const sidebarOpen = useAppStore((s) => s.sidebarOpen);
  const setSidebarOpen = useAppStore((s) => s.setSidebarOpen);
  const [apiReachable, setApiReachable] = useState<boolean | null>(null);
  const [avatarAberto, setAvatarAberto] = useState(true);

  useEffect(() => {
    const check = () => checkHealth().then(setApiReachable);
    check();
    const interval = setInterval(check, 30000);
    const onFocus = () => check();
    window.addEventListener('focus', onFocus);
    return () => {
      clearInterval(interval);
      window.removeEventListener('focus', onFocus);
    };
  }, []);

  const navigate = useNavigate();

  return (
    <div className="flex flex-col h-full w-full overflow-hidden relative" style={{ paddingTop: '3px' }}>
      <div className="hud-backdrop" aria-hidden="true" />
      <SystemPulse apiReachable={apiReachable} />
      <ApprovalBell />

      <header className="flex items-center gap-3 px-4 py-2 shrink-0 border-b border-[var(--color-border)] relative z-10">
        <button
          type="button"
          onClick={() => setSidebarOpen(!sidebarOpen)}
          aria-label={sidebarOpen ? central.menu.fecharMenu : central.menu.abrirMenu}
          className="md:hidden rounded-md p-1 text-[var(--color-text-tertiary)]"
        >
          <Menu className="h-5 w-5" aria-hidden="true" />
        </button>
        <span className="titulo-painel">{central.titulo}</span>
        <span className="ml-2">
          <IndicadorMotor />
        </span>
        <span className="ml-auto text-xs text-[var(--color-text-tertiary)]" data-status>
          {apiReachable === false ? central.statusOffline : central.statusOnline}
        </span>
      </header>

      {/* Health check banner */}
      {apiReachable === false && (
        <div
          className="flex items-center gap-3 px-4 py-2 text-sm shrink-0"
          style={{
            background: 'color-mix(in srgb, var(--color-error) 8%, transparent)',
            borderBottom: '1px solid color-mix(in srgb, var(--color-error) 15%, transparent)',
            color: 'var(--color-text)',
          }}
        >
          <span
            className="w-1.5 h-1.5 rounded-full shrink-0"
            style={{ background: 'var(--color-error)' }}
          />
          <span>{navegacao.layout.semConexao}</span>
          <button
            onClick={() => navigate('/settings')}
            className="text-sm underline cursor-pointer ml-auto shrink-0"
            style={{ color: 'var(--color-accent)' }}
          >
            {navegacao.layout.alterarUrl}
          </button>
        </div>
      )}

      <div className="flex flex-1 min-h-0 relative z-10">
        <div className="hidden md:flex h-full">
          <MenuLateral />
        </div>
        {sidebarOpen && (
          <>
            <div
              className="fixed inset-0 z-20 bg-black/40 md:hidden"
              onClick={() => setSidebarOpen(false)}
            />
            <div className="fixed inset-y-0 left-0 z-30 flex md:hidden">
              <MenuLateral />
            </div>
          </>
        )}
        <main className="flex-1 flex flex-col min-w-0 h-full relative overflow-hidden" style={{ background: 'transparent' }}>
          <div className="flex-1 flex flex-col min-w-0 min-h-0 relative z-[2]">
            <Outlet />
          </div>
        </main>
        <PainelAvatar aberto={avatarAberto} onAlternar={() => setAvatarAberto(!avatarAberto)}>
          <ColunaTelemetria />
        </PainelAvatar>
      </div>
    </div>
  );
}

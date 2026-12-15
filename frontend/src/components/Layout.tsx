import { useCallback, useEffect, useState } from 'react';
import { Outlet } from 'react-router';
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
import { BannerSemServidor } from './BannerSemServidor';
import { IndicadorEscuta } from './IndicadorEscuta';
import { useEscutaPorNome } from '../hooks/useEscutaPorNome';

/** Central de comando: cabeçalho, menu, área central, avatar e telemetria. */
export function Layout() {
  const sidebarOpen = useAppStore((s) => s.sidebarOpen);
  const setSidebarOpen = useAppStore((s) => s.setSidebarOpen);
  const [apiReachable, setApiReachable] = useState<boolean | null>(null);
  const [avatarAberto, setAvatarAberto] = useState(true);
  useEscutaPorNome();

  const verificar = useCallback(() => checkHealth().then(setApiReachable), []);

  useEffect(() => {
    const check = verificar;
    check();
    const interval = setInterval(check, 30000);
    const onFocus = () => check();
    window.addEventListener('focus', onFocus);
    return () => {
      clearInterval(interval);
      window.removeEventListener('focus', onFocus);
    };
  }, []);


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
        <span className="ml-auto mr-20 text-xs text-[var(--color-text-tertiary)]" data-status>
          {apiReachable === false ? central.statusOffline : central.statusOnline}
        </span>
      </header>

      <div className="px-4 empty:hidden">
        <IndicadorEscuta />
      </div>

      <BannerSemServidor visivel={apiReachable === false} onTentar={verificar} />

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
          <div data-testid="area-pagina" className="flex-1 flex flex-col min-w-0 min-h-0 relative z-[2] overflow-y-auto">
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

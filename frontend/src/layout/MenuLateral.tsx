import { NavLink, useLocation, useNavigate } from 'react-router';
import { Bot, BrainCircuit, ExternalLink, Mail, MessageCircle, MessageSquare, Plus, Settings, Wrench, BarChart3, type LucideIcon } from 'lucide-react';
import { toast } from 'sonner';
import { abrirClaudeAlfred } from '../lib/chat-alfred';
import { alfredChat } from '../i18n/pt-BR/alfred-chat';
import { ConversationList } from '../components/Sidebar/ConversationList';
import { useAppStore } from '../lib/store';
import { central } from '../i18n/pt-BR/central';

interface ItemMenu {
  path: string;
  icon: LucideIcon;
  label: string;
  descricao: string;
}

export const ITENS_MENU: readonly ItemMenu[] = [
  { path: '/', icon: MessageSquare, label: central.menu.chat, descricao: central.menu.chatDescricao },
  { path: '/agents', icon: Bot, label: central.menu.agentes, descricao: central.menu.agentesDescricao },
  { path: '/memoria', icon: BrainCircuit, label: central.menu.memoria, descricao: central.menu.memoriaDescricao },
  { path: '/ferramentas', icon: Wrench, label: central.menu.ferramentas, descricao: central.menu.ferramentasDescricao },
  { path: '/whatsapp', icon: MessageCircle, label: central.menu.whatsapp, descricao: central.menu.whatsappDescricao },
  { path: '/microsoft-365', icon: Mail, label: central.menu.microsoft365, descricao: central.menu.microsoft365Descricao },
  { path: '/dashboard', icon: BarChart3, label: central.menu.telemetria, descricao: central.menu.telemetriaDescricao },
];

/** Menu da central: sete áreas principais, Configurações no rodapé. */
export function MenuLateral() {
  const location = useLocation();
  const navigate = useNavigate();
  const createConversation = useAppStore((s) => s.createConversation);
  const selectedModel = useAppStore((s) => s.selectedModel);
  const messages = useAppStore((s) => s.messages);

  const novaConversa = () => {
    if (messages.length > 0) createConversation(selectedModel);
    navigate('/');
  };

  return (
    <nav aria-label={central.titulo} className="flex h-full w-64 shrink-0 flex-col gap-2 overflow-y-auto bg-[var(--color-sidebar)] p-3">
      <ul className="flex flex-col gap-1">
        {ITENS_MENU.map((item) => {
          const Icone = item.icon;
          const ativo = location.pathname === item.path;
          return (
            <li key={item.path}>
              <NavLink
                to={item.path}
                aria-current={ativo ? 'page' : undefined}
                className={`flex items-start gap-3 rounded-md px-3 py-2 text-left ${
                  ativo ? 'bg-[var(--color-bg-tertiary)] text-[var(--color-accent)]' : 'text-[var(--color-text)]'
                }`}
              >
                <Icone className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                <span className="flex flex-col">
                  <span className="text-sm font-medium">{item.label}</span>
                  <span className="text-xs text-[var(--color-text-tertiary)]">{item.descricao}</span>
                </span>
              </NavLink>
            </li>
          );
        })}
      </ul>

      {location.pathname === '/' && (
        <div className="flex flex-col gap-2 border-t border-[var(--color-border)] pt-2">
          <button
            type="button"
            onClick={novaConversa}
            className="flex items-center gap-2 rounded-md px-3 py-1.5 text-sm text-[var(--color-accent)]"
          >
            <Plus className="h-4 w-4" aria-hidden="true" />
            {central.menu.novaConversa}
          </button>
          <p className="px-3 text-xs uppercase text-[var(--color-text-tertiary)]">{central.menu.conversas}</p>
          <ConversationList searchQuery="" />
        </div>
      )}

      <button
        type="button"
        onClick={() =>
          void abrirClaudeAlfred()
            .then((r) => toast.success(r.mensagem))
            .catch(() => toast.error(alfredChat.abrirClaudeFalha))
        }
        className="flex items-center gap-3 rounded-md px-3 py-2 text-sm text-[var(--color-text)]"
      >
        <ExternalLink className="h-4 w-4 shrink-0" aria-hidden="true" />
        {alfredChat.abrirClaude}
      </button>

      <div className="mt-auto border-t border-[var(--color-border)] pt-2">
        <NavLink
          to="/configuracoes-alfred"
          className="flex items-center gap-3 rounded-md px-3 py-2 text-sm text-[var(--color-text)]"
        >
          <Settings className="h-4 w-4 shrink-0" aria-hidden="true" />
          {central.menu.configuracoes}
        </NavLink>
      </div>
    </nav>
  );
}

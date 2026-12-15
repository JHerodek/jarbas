import { PainelAutomacoes } from '../components/Automacoes/PainelAutomacoes';
import { agentes as tx } from '../i18n/pt-BR/ferramentas';

/** Agentes do Alfred = as automações. O gerenciador genérico de agentes do OpenJarvis não faz parte do app. */
export function AgentesAlfredPage() {
  return (
    <div className="flex-1 min-h-0 overflow-auto p-4">
      <div className="mx-auto max-w-3xl">
        <h1 className="titulo-painel mb-1">{tx.titulo}</h1>
        <p className="mb-4 text-sm opacity-70">{tx.descricao}</p>
        <PainelAutomacoes />
      </div>
    </div>
  );
}

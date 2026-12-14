/** Dados simulados dos cartões de telemetria. Trocados por dados reais na F6-T08. */
export interface CartaoTelemetria {
  id: 'carga' | 'vazao' | 'voz' | 'ferramentas';
  valor: string;
  detalhe: string;
}

export const CARTOES_TELEMETRIA: readonly CartaoTelemetria[] = [
  { id: 'carga', valor: '42%', detalhe: 'CPU 38% · RAM 61%' },
  { id: 'vazao', valor: '31 tok/s', detalhe: 'primeiro token em 0,4 s' },
  { id: 'voz', valor: 'Pronta', detalhe: 'fala e escuta disponíveis' },
  { id: 'ferramentas', valor: '0 ativas', detalhe: 'nenhuma em uso' },
];

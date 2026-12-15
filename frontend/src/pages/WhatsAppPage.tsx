import { useEffect, useState } from 'react';
import { fetchPareamentoWhatsApp, type EstadoPareamentoWhatsApp } from '../lib/api';
import { InterruptorIntegracao } from '../components/configuracoes/InterruptorIntegracao';
import { whatsapp } from '../i18n/pt-BR/whatsapp';

const INTERVALO_MS = 5_000;

export function PainelPareamentoWhatsApp({
  estado,
  aoMudar,
}: {
  estado: EstadoPareamentoWhatsApp;
  aoMudar?: () => void;
}) {
  const mensagem =
    estado.estado === 'conectado'
      ? whatsapp.conectado
      : estado.estado === 'aguardando_qr'
        ? whatsapp.aguardandoQr
        : estado.estado === 'desligado'
          ? whatsapp.desligado
          : whatsapp.desconectado;
  return (
    <div className="flex flex-col gap-4 p-4">
      <h1 className="titulo-painel">{whatsapp.titulo}</h1>
      <p className="rounded border border-[var(--color-error)] p-3 text-sm">{estado.aviso}</p>
      <p className="text-sm text-[var(--color-text-secondary)]">{mensagem}</p>
      {estado.erro && (
        <p role="alert" className="text-sm text-[var(--color-error)]">
          {estado.erro}
        </p>
      )}
      <InterruptorIntegracao nome="whatsapp_baileys" aoMudar={aoMudar} />
      {estado.estado === 'aguardando_qr' && estado.qr && (
        <img src={estado.qr} alt={whatsapp.imagemQr} width={256} height={256} />
      )}
    </div>
  );
}

export function WhatsAppPage() {
  const [estado, setEstado] = useState<EstadoPareamentoWhatsApp | null>(null);
  const [falha, setFalha] = useState(false);
  const [rodada, setRodada] = useState(0);

  useEffect(() => {
    let ativo = true;
    const consultar = () =>
      fetchPareamentoWhatsApp()
        .then((e) => {
          if (ativo) {
            setEstado(e);
            setFalha(false);
          }
        })
        .catch(() => ativo && setFalha(true));
    consultar();
    const id = window.setInterval(consultar, INTERVALO_MS);
    return () => {
      ativo = false;
      window.clearInterval(id);
    };
  }, [rodada]);

  if (falha) return <p className="p-4 text-sm">{whatsapp.falhaCarregar}</p>;
  if (!estado) return null;
  return <PainelPareamentoWhatsApp estado={estado} aoMudar={() => setRodada((n) => n + 1)} />;
}

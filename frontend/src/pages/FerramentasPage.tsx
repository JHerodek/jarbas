import { useCallback, useEffect, useState } from 'react';
import { ListaFerramentas, type EstadoFerramentas } from '../components/Ferramentas/ListaFerramentas';
import { listarFerramentas } from '../lib/ferramentas-api';
import { ferramentas as tx } from '../i18n/pt-BR/ferramentas';

export function FerramentasPage() {
  const [estado, setEstado] = useState<EstadoFerramentas>({ fase: 'carregando' });

  const carregar = useCallback(() => {
    setEstado({ fase: 'carregando' });
    listarFerramentas()
      .then((lista) => setEstado({ fase: 'pronto', lista }))
      .catch((erro: Error) => setEstado({ fase: 'erro', mensagem: erro.message || tx.erro }));
  }, []);

  useEffect(() => {
    carregar();
  }, [carregar]);

  return (
    <div className="flex-1 min-h-0 overflow-auto p-4">
      <div className="mx-auto max-w-3xl">
        <h1 className="titulo-painel mb-1">{tx.titulo}</h1>
        <p className="mb-4 text-sm opacity-70">{tx.descricao}</p>
        <ListaFerramentas estado={estado} aoTentarDeNovo={carregar} />
      </div>
    </div>
  );
}

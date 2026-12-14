# Telas de Ferramentas e Agentes

- **Tarefa do plano:** FU-T18
- **Status:** rascunho

## Objetivo
O usuário abre **Ferramentas** e vê tudo o que o Alfred pode fazer (a lista fechada), o que cada item faz, se só lê ou age fora do Alfred (e então pede confirmação na tela), de qual integração depende e se ela está ligada. Abre **Agentes** e vê as automações do Alfred (briefing diário e resumos agendados) com estado, horário, próxima e última execução, podendo ligar, desligar, editar e apagar como já é possível hoje.

## Fora do escopo
- Rodar ferramenta pela tela (só o chat, com o portão de confirmação, aciona ferramentas).
- Criar ferramenta nova ou mudar a lista fechada.
- Os "agentes gerenciados" do OpenJarvis (assistentes genéricos com canais e aprendizado): não fazem parte do Alfred e saem da tela. O código antigo fica para a limpeza de `/validar-e-limpar`.
- Novas funções agendáveis além do briefing.

## Fluxo
1. A tela de Ferramentas chama `GET /alfred/ferramentas`; o servidor monta a lista a partir do catálogo fechado (`alfred.tools.catalogo.criar_catalogo`), sem executar nenhuma ferramenta nem abrir navegador.
2. Cada item traz: nome, descrição (pt-BR), `tipo` (`leitura` ou `externa`), `pede_confirmacao`, integração exigida (ou nenhuma), `integracao_ligada` e uma nota opcional.
3. A tela agrupa em "Só leem e resumem" e "Agem fora do Alfred (pedem confirmação)", e marca com aviso e link para Configurações os itens cuja integração está desligada.
4. A tela de Agentes mostra o painel de automações existente (`/alfred/automacoes*`), com título e texto do Alfred, e nada do gerenciador do OpenJarvis.

## Reuso do OpenJarvis
Nenhum novo. A tela de Agentes deixa de usar `AgentsPage` do OpenJarvis; o painel de automações é do Alfred.

## Dados
- Leitura de `servicos.integracao_ligada(...)` (SQLite local, tabela de configurações). Nada é gravado.
- **Nada vai ao motor de IA:** a lista é só metadados fixos do código.

## Confirmações na tela
Nenhuma nova: a tela não executa ferramentas. Ligar, editar e apagar automações segue como já é (a confirmação de apagar existe).

## Textos em pt-BR
Arquivo `frontend/src/i18n/pt-BR/ferramentas.ts` (títulos, grupos, "Integração desligada", "Ligar em Configurações", vazio, erro) e ajustes em `central.ts` e `automacoes.ts`. Descrições das ferramentas vêm do catálogo (pt-BR).

## Critérios de aceite
- **CA-1:** `GET /alfred/ferramentas` devolve exatamente as ferramentas do catálogo fechado, cada uma com nome, descrição, tipo, `pede_confirmacao`, integração e `integracao_ligada` (`uv run pytest tests/test_rotas_ferramentas.py`).
- **CA-2:** ferramenta `externa` tem `pede_confirmacao: true`; `leitura`, `false`; ferramenta de integração desligada traz `integracao_ligada: false` e passa a `true` ao ligar a integração.
- **CA-3:** a rota recusa origem estranha, como as outras rotas `/alfred/*`, e não executa ferramenta nem abre navegador (teste com executor que falha se chamado).
- **CA-4:** `responder_email` traz a nota de que o envio real está desligado nesta versão.
- **CA-5:** `FerramentasPage` mostra carregando, erro com "Tentar de novo", e a lista agrupada com aviso nas integrações desligadas (`npm --prefix frontend test`).
- **CA-6:** a rota `/agents` renderiza a página de Agentes do Alfred (automações), sem o gerenciador do OpenJarvis (`npm --prefix frontend test`).
- **CA-7 (manual/Playwright):** no app real, as duas telas mostram os itens e rolam com janela baixa.

## Riscos
- A lista repete a descrição do esquema enviado ao motor: se as duas divergirem o usuário vê uma coisa e o motor outra. Mitigação: a rota lê a descrição do mesmo `ESQUEMAS`.
- Remover a tela do OpenJarvis tira recursos que o Alfred nunca usou (canais, aprendizado). Se algum for desejado depois, entra por nova spec.

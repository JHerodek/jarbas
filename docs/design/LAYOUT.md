# Layout de referência: central de comando do Alfred

Referência visual enviada pelo usuário em 14/12/2026 (mockup). A imagem do avatar está em `docs/design/referencia-avatar.png` (e o avatar atual em `avatar-atual.png`); esta descrição continua sendo a fonte para as tarefas F1-T07, F1-T08, F2-T04 e F6-T06 a F6-T08.

## Estilo

- Tema escuro azul-petróleo (fundo quase preto, painéis com borda fina ciano), destaques em **ciano** e **âmbar**.
- Tipografia monoespaçada em títulos de painel, em caixa alta, com separador `//` (ex.: `ALFRED // CENTRAL DE COMANDO`, `INTERFACE NEURAL // AVATAR`).
- Cantos levemente arredondados, linhas finas, ar de HUD de ficção científica, sem exagero de brilho.
- Todos os textos em **pt-BR** (o mockup está em inglês).
- **Logo próprio do Alfred.** O mockup usa um morcego que lembra a marca do Batman (DC): não usar.

## Estrutura (desktop, da esquerda para a direita)

1. **Cabeçalho (faixa superior)**
   - Esquerda: logo + `ALFRED // CENTRAL DE COMANDO` e o status (`LOCAL • ONLINE` / `OFFLINE`).
   - Centro: chip do motor ativo (ex.: `gemini / gemini-flash-latest`), com latência em verde, e chip de uso de contexto (`8,2k / 32k ctx`).
   - Direita: hora e endereço do servidor local.
2. **Menu lateral (esquerda)**: itens com ícone, título e subtítulo:
   - Chat;
   - Agentes (tarefas autônomas e automações);
   - Memória;
   - Ferramentas;
   - Telemetria (desempenho e logs).
   No rodapé ficam Configurações e um seletor do motor e modelo ativos.
3. **Chat (coluna central)**: título da sessão; balões do usuário à direita; respostas do Alfred à esquerda, com ícone e nome `ALFRED`. A caixa de mensagem tem placeholder `Mensagem para o Alfred (Ctrl + Espaço)…`, botão de microfone, anexo e enviar.
4. **Painel do avatar (centro-direita)**: título `INTERFACE NEURAL // AVATAR`, botões de expandir e fechar.
   - **Cabeça humana em malha wireframe low-poly** (vértices como pontos, arestas finas), ciano com alguns vértices âmbar, de frente, com anéis de HUD ao redor.
   - **A boca se move quando o Alfred fala** (sincronizada com o áudio da fala).
   - Estados visuais: em repouso, ouvindo, pensando e falando.
   - Sobreposições de texto pequeno nos cantos (status) e mini forma de onda no rodapé.
5. **Coluna de telemetria (direita)**: miniaturas de gráficos no topo e cartões:
   - **Carga de processamento**: CPU, RAM e temperatura, se disponível. A máquina-alvo não tem GPU dedicada, então não há GPU nem VRAM.
   - **Vazão de tokens**: tokens por segundo, latência até o primeiro token e gráfico da geração.
   - **Síntese de voz**: forma de onda e status da voz (fala e escuta prontas).
   - **Ferramentas ativas**: lista das ferramentas em uso ou ociosas.

## Mapa para as tarefas

| Parte | Tarefa |
|---|---|
| Rebatizar, pt-BR e tema | F1-T05 |
| Estrutura de painéis | F1-T07 |
| Avatar wireframe com estados e boca | F1-T08 |
| Motor ativo no cabeçalho | F2-T04 |
| Fala (TTS) com movimento da boca | F6-T06 |
| Escuta (microfone, STT) | F6-T07 |
| Telemetria com dados reais | F6-T08 |

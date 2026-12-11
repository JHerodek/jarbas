# Glossário

Termos usados no código, nas specs e na interface.

- **Motor**: quem raciocina e responde. Há três: o **motor principal** (Claude, pelo Agent SDK), o **motor reserva** (Gemini, pela API do Google AI Studio) e o **motor local** (IA local, rodando no PC pelo Foundry Local; modelo padrão `qwen3-4b`). Todos atrás da mesma interface em `src/jarbas/engines/`.
- **Motor ativo**: o motor que responde no momento. Aparece na interface.
- **Roteador de motores**: escolhe o motor conforme o modo (`claude`, `gemini`, `gemma` ou `auto`); em `auto`, a ordem é Claude → Gemini → Gemma.
- **Troca automática**: passagem do motor principal para o reserva quando o principal esgota a cota.
- **Ferramenta**: ação que o Jarbas sabe executar (ex.: `get_time`, `list_dir`, `run_script`). Registrada uma vez, usada por todos os motores.
- **Registro de ferramentas**: conjunto fechado de ferramentas disponíveis. Ver **lista fechada**.
- **Lista fechada**: o conjunto fixo de ferramentas do registro. Nada fora dela é executado, nem por voz, nem por motor.
- **Comando de voz**: frase transcrita que casa com a tabela de comandos e aciona uma ferramenta sem passar pelo motor.
- **Script registrado**: programa cadastrado pelo usuário na configuração. É o único tipo de programa que o Jarbas executa por ferramenta.
- **Pasta permitida**: pasta do computador do usuário onde as ferramentas de arquivo podem agir. Lista vazia por padrão.
- **Observação**: coleta de ações do usuário (apps, janelas, arquivos, navegador). Só existe quando o usuário liga; tem indicador visível.
- **Sessão de observação**: período entre ligar e desligar a observação.
- **Coletor**: componente que registra um tipo de evento durante a sessão de observação.
- **Resumo agregado**: síntese dos eventos (frequências, horários, padrões) sem títulos de janela, caminhos completos nem URLs completas. É o único dado de observação que vai ao motor.
- **Automação**: tarefa recorrente com passos (script registrado ou pedido ao motor), agenda e log de execução.
- **Agendador interno**: componente do Jarbas que dispara automações enquanto o app está aberto.
- **Execução perdida**: automação cujo horário passou com o Jarbas fechado; é recuperada ao iniciar, conforme a regra da spec.
- **Rascunho de automação**: automação sugerida pelo motor, criada desativada até o usuário confirmar.
- **Rosto**: a figura em rede neural da interface. Recebe só estado (`idle`, `thinking`, `speaking`) e amplitude da fala.
- **Amplitude**: nível de volume da fala, de 0 a 1, usado para abrir a boca do rosto.
- **Modo leve**: configuração que reduz nós e taxa de quadros do rosto para computadores intermediários.
- **Widget**: pequena janela utilitária (relógio, calculadora, pomodoro, editor Markdown, terminal).
- **Diretório de dados**: pasta do usuário onde ficam o banco SQLite e o `config.toml`. Fica fora do repositório.
- **Migração**: alteração numerada e reversível do esquema do banco, com `up` e `down`.

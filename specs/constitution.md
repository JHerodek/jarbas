# Constituição do Jarbas

Regras invioláveis. Toda feature, widget, app e revisão de código as respeita. Mudar uma regra exige decisão explícita do usuário e atualização deste arquivo.

1. **Local e offline primeiro.** O núcleo (interface, rosto, widgets, voz) funciona sem nenhuma API externa. Integrações começam desligadas.
2. **Script antes de LLM.** Ação determinística é código comum. Só vai ao motor o que exige raciocínio.
3. **Voz nunca vira shell.** Texto transcrito só aciona ações da lista fechada do registro de ferramentas. Nunca chega a `subprocess`, `os.system`, `eval` ou similar. Exceção consciente: o terminal (`run_powershell`, F9-T12) só existe com `shell_enabled = true`, roda só com confirmação na tela e é recusado pelo registro enquanto houver pedido de voz em andamento.
4. **Spec antes do código.** Feature, widget ou app novo começa por uma spec em `specs/`.
5. **Mesmas regras para todos os motores.** O Gemini e o Gemma local, quando ativos, têm os mesmos poderes e as mesmas restrições do Claude. A exceção de F8-T01 (resumos de e-mail e Teams sem o Gemini) foi retirada pelo usuário em F9-T11.
6. **Segredos fora do repositório.** Podem vir de variável de ambiente (`GEMINI_API_KEY`, `ANTHROPIC_API_KEY` se usada) ou ser digitados na tela de configurações e guardados no SQLite local (tabela `settings`). Nunca em arquivo versionado, log ou mensagem ao motor. O repositório é público.
7. **Ferramentas com escopo.** Ferramentas que leem, escrevem ou executam só agem dentro das pastas permitidas na configuração.
8. **Sistema do Windows intocável.** Nada em `C:\Windows`, no registro do Windows, em `schtasks` ou em `Program Files`. O hook do projeto bloqueia.
9. **Dados reais do usuário são sagrados.** Testes nunca leem nem escrevem no diretório de dados real. Mudança de banco só por migração numerada e reversível, dentro de PR.
10. **Testes sem APIs reais.** Nenhum teste chama Claude, Gemini, Google ou o Foundry Local, nem usa a conta do usuário.
11. **Mapeamento de ações só com consentimento.** Coleta só com a observação ligada pelo usuário, com indicador visível. Ao motor só vai resumo agregado, sem títulos de janela, caminhos completos nem URLs completas.
12. **Interface nunca bloqueia.** Chamadas a motores, voz e disco rodam fora da thread da interface.

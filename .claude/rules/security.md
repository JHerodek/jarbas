# Segurança do Jarbas

O Jarbas executa ações no computador do usuário a partir de texto e voz, com três motores de IA (Claude, Gemini e Gemma local). Este é o modelo de ameaça que todo código e toda revisão consideram.

## Regras invioláveis

1. **Local e offline primeiro.** O núcleo (interface, rosto, widgets, voz) funciona sem nenhuma API externa. Integrações são opcionais e começam desligadas.
2. **Voz nunca vira shell.** Texto transcrito só aciona ações da **lista fechada** do registro de ferramentas. Nunca é passado para `subprocess`, `os.system`, `eval` ou similar. Exceção consciente: o terminal (`run_powershell`, F9-T12) só existe com `shell_enabled = true`, roda só com confirmação na tela e é recusado pelo registro enquanto houver pedido de voz em andamento.
3. **Ferramentas com escopo.** Ferramentas que leem, escrevem ou executam só agem dentro das pastas permitidas na configuração. Nada em `C:\Windows`, `Program Files`, registro do Windows nem fora das pastas permitidas.
4. **Segredos fora do repositório.** Podem vir de variável de ambiente (`GEMINI_API_KEY`, `ANTHROPIC_API_KEY` se usada) ou ser digitados na tela de configurações e guardados no SQLite local (tabela `settings`, fora do repositório). Nunca em código, configuração versionada, log ou mensagem ao motor. O repositório é **público**.
5. **Mesmas regras para todos os motores.** O Gemini e o Gemma, quando ativos, passam pelas mesmas permissões e pela mesma lista fechada que o Claude.

## Ameaças a considerar

| Ameaça | Mitigação esperada |
|---|---|
| Inserção de instruções maliciosas (prompt injection) vinda de página web, arquivo ou e-mail lido por uma ferramenta | Conteúdo externo é dado, nunca instrução; ações destrutivas pedem confirmação na tela |
| Voz mal transcrita disparando ação errada | Lista fechada e confirmação para ações irreversíveis |
| Outro processo ou site falando com servidor local do Jarbas | Servidor MCP do Jarbas roda dentro do processo, sem porta de rede aberta |
| Vazamento de dados ao motor reserva | No plano gratuito do Gemini o Google pode usar os dados para melhorar produtos (confira os termos atuais); a interface mostra qual motor está ativo |
| Dados do mapeamento de ações (janelas, arquivos, navegador) | Coleta só com observação ligada pelo usuário e indicador visível; eventos brutos ficam no SQLite local; ao motor só vai resumo agregado, sem títulos de janela, caminhos completos nem URLs completas |
| Motor local (Foundry Local) | O Jarbas só fala com o servidor em `localhost`; endereço remoto é rejeitado na configuração e na descoberta pelo `foundry status`; o CLI só roda com argumentos fixos |
| Custo de tokens | Script antes de LLM, cache de respostas repetidas e troca para o motor reserva ao atingir o limite |

## Dados locais

- Banco SQLite e configuração ficam no diretório de dados do usuário (definido em F1), fora do repositório.
- Mudança de esquema só por migração numerada e reversível (com `up` e `down`) dentro do PR. Nunca altere o banco real do usuário por comando avulso.

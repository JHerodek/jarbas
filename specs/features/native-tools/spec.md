# Ferramentas equivalentes às nativas do Claude Code — spec

- **Tipo:** feature
- **Status:** implementada
- **Tarefas no plano:** F9-T12

## Objetivo

Dar ao Gemini e à IA local as mesmas capacidades que o Claude tem pelas ferramentas nativas do Claude Code (Read, Glob, Grep, Edit, Write e Bash, liberadas em F3-T04). Assim o Jarbas faz o mesmo trabalho com qualquer motor. Na rede do notebook de referência, só o Gemini está liberado.

## Escopo

- **Dentro:**
  - `find_files` (como o Glob);
  - `search_text` (como o Grep);
  - `edit_file` (como o Edit);
  - `run_powershell` (como o Bash).
  - Todas ficam no registro único, para os três motores. `list_dir`, `read_file` e `write_file` já existem desde F3-T02.
- **Fora:**
  - Busca e leitura na web (WebSearch e WebFetch): o Claude também não as tem no Jarbas.
  - Terminal por voz.
  - Tirar as nativas do Claude (continuam como decidido em F3-T04).
  - Mudar a confirmação de `write_file`, que segue sem confirmação como em F3-T02.

## Histórias de usuário

- Como usuário com o Gemini, quero pedir "procure nas minhas notas onde falei do orçamento" e receber os trechos.
- Como usuário, quero pedir uma correção num arquivo e ver exatamente o que muda antes de confirmar.
- Como usuário, quero pedir um comando do PowerShell por texto e confirmar o comando exato antes de ele rodar.

## Comportamento

| Ferramenta | Equivale a | O que faz | Confirma? |
|---|---|---|---|
| `find_files(pattern, path)` | Glob | Acha arquivos por padrão (`**/*.md`) numa pasta permitida; devolve caminhos relativos, no máximo 200 | Não |
| `search_text(query, path, file_pattern, regex)` | Grep | Procura texto (ou expressão regular) em arquivos de texto de uma pasta permitida; devolve `caminho:linha: trecho`, no máximo 100 linhas, trecho cortado em 300 caracteres; pula arquivos acima de 2 MB ou que não são texto | Não |
| `edit_file(path, old_text, new_text)` | Edit | Troca um trecho que aparece **exatamente uma vez** num arquivo de pasta permitida; zero ou várias ocorrências são recusadas | Sim: a tela mostra o arquivo, o trecho antigo e o novo |
| `run_powershell(command)` | Bash | Roda um comando do PowerShell e devolve código de saída e saída | Sim: a tela mostra o comando exato |

### Terminal (`run_powershell`)

- **Desligado por padrão:** `shell_enabled = false` no `config.toml` (regra 1 da constituição: integrações começam desligadas). Desligado, a ferramenta nem é registrada.
- **PowerShell, não bash:** o Windows não traz bash. É a mesma escolha do terminal embutido (F5-T07). Roda `powershell.exe -NoProfile -NonInteractive -Command <comando>`, sem perfil do usuário.
- **Onde e por quanto tempo:**
  - roda na primeira pasta permitida; sem pasta permitida, recusa;
  - tempo limite `shell_timeout_seconds` (padrão 60);
  - saída cortada em 8000 caracteres.
- **Ambiente:** as variáveis com cara de segredo (nomes com `KEY`, `TOKEN`, `SECRET`, `PASSWORD`, `CREDENTIAL`, `ANTHROPIC` ou `GEMINI`) são retiradas antes de rodar.
- **Nunca por voz:** pedido que começou pela voz não roda o terminal, mesmo que o motor tente. O Jarbas responde: "Por segurança, o terminal não roda por comando de voz. Digite o pedido."
- **Sistema do Windows:** são recusados comandos que citem:
  - o registro do Windows (`HKLM:`, `HKCU:`, `reg ` ou `regedit`);
  - `schtasks`;
  - `bcdedit`;
  - as pastas `C:\Windows` e `Program Files`;
  - formatar disco (`Format-Volume`, `diskpart`).

  É uma proteção a mais (regra 8 da constituição), não uma garantia: a confirmação na tela continua sendo a defesa principal.

## Critérios de aceite

- **AC001:** `find_files` acha por padrão dentro da pasta permitida, devolve caminhos relativos e recusa pasta fora das permitidas, com `..` ou caminho absoluto — verificado por `tests/tools/test_dev_tools.py`.
- **AC002:** `search_text` devolve `caminho:linha: trecho` dos arquivos de texto, aceita expressão regular, respeita os limites e pula arquivos binários e grandes — verificado por `tests/tools/test_dev_tools.py`.
- **AC003:** `edit_file` pede confirmação, troca o trecho único e recusa trecho ausente ou repetido sem alterar o arquivo — verificado por `tests/tools/test_dev_tools.py`.
- **AC004:** `run_powershell` só existe com `shell_enabled`, pede confirmação com o comando exato, roda na primeira pasta permitida, sem variáveis de segredo, com tempo limite e saída cortada — verificado por `tests/tools/test_dev_tools.py` (executor simulado).
- **AC005:** com um pedido de voz em andamento, `run_powershell` é recusado sem pedir confirmação nem rodar nada; com pedido digitado, segue para a confirmação — verificado por `tests/tools/test_dev_tools.py` e `tests/tools/test_registry.py`.
- **AC006:** comando que cita registro do Windows, `schtasks`, `bcdedit`, `C:\Windows`, `Program Files` ou formatação de disco é recusado antes da confirmação — verificado por `tests/tools/test_dev_tools.py`.
- **AC007:** `shell_enabled` (padrão falso) e `shell_timeout_seconds` (padrão 60) são lidos e validados no `config.toml` — verificado por `tests/test_config.py`.
- **AC008:** as quatro ferramentas aparecem no registro usado pelos três motores — verificado por `tests/test_app_wiring.py`.

## Motores e ferramentas

Cria quatro ferramentas no registro único. Claude, Gemini e IA local recebem as mesmas, com as mesmas confirmações (regra 5 da constituição). Funcionam offline.

## Segurança

- **O terminal executa qualquer comando que você confirmar.** É uma exceção consciente à lista fechada, pedida pelo usuário: o mesmo poder que o Bash do Claude já tinha desde F3-T04, agora para os três motores. Defesas:
  - desligado por padrão;
  - confirmação com o comando exato;
  - nunca por voz;
  - pasta permitida como diretório de trabalho;
  - ambiente sem segredos;
  - tempo limite;
  - recusa de comandos de sistema.
- **Prompt injection:** texto de e-mail, página ou arquivo pode pedir ao motor que rode um comando. A confirmação mostra o comando real, e é você quem decide.
- **Dados ao motor:** a saída do terminal volta ao motor e pode conter caminhos completos e outros dados do PC. Com o Gemini, isso vai ao Google (plano gratuito). O indicador mostra o motor ativo.
- **Busca e edição:** só nas pastas permitidas, com o mesmo `scoped_path` das ferramentas de arquivo. A busca devolve caminhos relativos.

## Dados

- Chaves novas no `config.toml`: `shell_enabled` (padrão `false`) e `shell_timeout_seconds` (padrão 60).
- Nenhuma tabela nova.

## Questões em aberto

Nenhuma.

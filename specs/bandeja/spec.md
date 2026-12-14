# Bandeja do Windows e início automático

- **Tarefa do plano:** F7-T13
- **Status:** aprovada

## Objetivo

O Alfred inicia junto com o Windows, sem abrir janela nem navegador, e fica na bandeja (canto inferior direito) com um ícone. Um clique no ícone abre a tela do Alfred; o menu do ícone também permite ver o registro e sair.

## Fora do escopo

- Notificações do Windows (balões) além do aviso de falha na subida.
- Ícone próprio com estados (ouvindo, falando) na bandeja.
- Início automático para todos os usuários do PC (exigiria administrador).
- Bandeja em macOS ou Linux.

## Fluxo

1. O instalador (`install.ps1`) cria o atalho `Alfred` na pasta Inicializar do usuário, com `-Minimizado`.
2. No login, `start.ps1 -Minimizado` sobe o servidor em segundo plano e mostra o ícone na bandeja. Nenhum navegador abre.
3. Clique no ícone, ou **Abrir o Alfred** no menu, abre `http://127.0.0.1:8765/` no navegador padrão.
4. Os atalhos do menu Iniciar e da área de trabalho rodam `start.ps1` sem `-Minimizado`: o ícone aparece e a tela abre quando o servidor estiver pronto.
5. Se o Alfred já está rodando, abrir de novo só abre a tela (uma instância só).
6. **Ver o registro** abre `%APPDATA%\Alfred\logs\alfred.log` no Bloco de Notas.
7. **Sair** encerra o servidor (e as automações agendadas) e remove o ícone.
8. Se o servidor cair, aparece uma caixa de erro com o caminho do registro e o ícone sai.

## Reuso do OpenJarvis

Nada. É código do Windows no `scripts/start.ps1`; o app só ganha a variável `ALFRED_SEM_NAVEGADOR`.

## Dados

- Lê apenas a variável de ambiente `ALFRED_SEM_NAVEGADOR=1`, definida pelo `start.ps1`.
- Escreve o registro em `%APPDATA%\Alfred\logs\alfred.log` e `alfred-erros.log` (fora do repositório). O registro não recebe conteúdo de e-mail, chat ou documento.
- **Nada vai ao motor de IA** nesta feature.

## Confirmações na tela

Nenhuma ação externa. Sair só encerra o próprio Alfred.

## Textos em pt-BR

- Menu: "Abrir o Alfred", "Ver o registro", "Sair".
- Dica do ícone: "Alfred".
- Falha: "O Alfred não abriu. Detalhes em <caminho do registro>".

## Critérios de aceite

- **CA-1:** com `ALFRED_SEM_NAVEGADOR=1` o app não agenda a abertura do navegador (`uv run pytest tests/test_navegador_ao_subir.py::test_sem_navegador_quando_a_bandeja_cuida_disso`).
- **CA-2:** sem a variável, o app agenda a abertura de `http://127.0.0.1:8765/` (`...::test_abre_o_navegador_por_padrao`).
- **CA-3:** `install.ps1` cria o atalho de início automático com `-Minimizado` e o `alfred.iss` o remove na desinstalação (conferido pelo teste `tests/test_scripts_windows.py`).
- **CA-4:** passo manual no Windows: reiniciar a sessão, ver o ícone na bandeja sem navegador aberto, clicar e ver a tela, usar Sair e conferir que a porta 8765 fecha.

## Riscos

- O `NotifyIcon` (Windows Forms) só roda em PowerShell com `-STA`; o `start.ps1` se reabre em STA quando preciso.
- Sem o administrador, o início automático depende da pasta Inicializar do usuário; políticas da empresa podem bloqueá-la.
- A bandeja do Windows 11 esconde ícones novos no menu "^"; o usuário pode fixá-lo.

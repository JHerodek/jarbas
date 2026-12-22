# Configuração de implantação do Alfred

Sem segredos neste arquivo. Valores marcados `[PREENCHER]` ainda não foram definidos.

## Plataforma

- Produto: aplicativo Windows (Electron + servidor Python) empacotado como `Alfred-Setup-<versão>.exe` (Inno Setup).
- Distribuição: GitHub Releases do repositório `JHerodek/jarbas`.
- Versão: tag `vX.Y.Z` (ex.: `v0.1.0`), gerada pelo `release.yml`.

## Ambientes

| Ambiente | O que é | Como chega |
|---|---|---|
| Teste (pré-release) | `.exe` gerado pela tag, publicado como pré-release | `release.yml` com `prerelease: true` |
| Produção | `.exe` marcado como release estável | `gh release edit --prerelease=false` |
| Homologação | `[PREENCHER]`: ainda não existe; por ora, o próprio pré-release instalado em uma máquina de teste | tarefa na Fase 1 |

## Comandos

- Gerar: `git tag vX.Y.Z && git push origin vX.Y.Z` (o `git tag` pede confirmação; o push da tag é feito pelo passo 4 da skill).
- Publicar: `gh release edit vX.Y.Z --prerelease=false`.
- Reverter: `gh release edit vX.Y.Z --prerelease=true` na versão com problema, e reinstalar a versão anterior pelo instalador dela.

## Verificação

1. CI do `release.yml` verde (instalação silenciosa, voz Piper, `/health`, desinstalação).
2. Instalação real no Windows do usuário: app abre, `http://127.0.0.1:8765/health` responde 200, o servidor escuta só em `127.0.0.1`.
3. Fluxo principal da EF passa sem alterar dados reais (resumo de e-mail sem envio, nada de ação externa).
4. Acompanhar o log do servidor (`servidor.log`, gravado pelo próprio servidor; ver `src/alfred/logs.py` para o local) por 24 h. Erro novo vira tarefa de correção.

## Plano de volta

1. Marcar a versão ruim como pré-release.
2. Orientar o usuário a reinstalar a versão anterior pelo instalador dela (o instalador sobrescreve a pasta do app; os dados em `%APPDATA%\Alfred` ficam).
3. Se a migração do banco foi aplicada, restaurar o backup feito antes dela (`[PREENCHER]`: caminho do backup gerado pela aplicação).

## Dados do usuário

Banco SQLite, perfis de navegador e sessão do WhatsApp ficam em `%APPDATA%\Alfred`, fora do instalador. Nenhuma versão apaga esses dados. Toda migração tem `up` e `down` e é aplicada pela própria aplicação, depois de backup.

## Segredos

`GEMINI_API_KEY` e outras chaves ficam em variável de ambiente ou na tela de configurações do Alfred. Nunca no instalador, no repositório, no release ou no log.

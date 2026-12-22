#!/usr/bin/env bash
# Hook PreToolUse de Bash do Alfred.
# Filtro por padrão de texto é rede de proteção, não fronteira de segurança:
# a barreira real são as permissões `deny` do settings.json e credenciais de escopo mínimo.
#
# Bloqueia: force push, push direto na main/master e rm -rf fora do projeto.
# Não bloqueia merge, tag, release nem migração: esses ficam em `ask` no settings.json.

set -euo pipefail

if ! command -v jq >/dev/null 2>&1; then
  echo "validate-bash: jq não encontrado; comando liberado sem checagem (instale jq)." >&2
  exit 0
fi

entrada="$(cat)"
comando="$(printf '%s' "$entrada" | jq -r '.tool_input.command // empty')"

[ -z "$comando" ] && exit 0

bloquear() {
  echo "Bloqueado pelo hook validate-bash: $1" >&2
  echo "Comando: $comando" >&2
  exit 2
}

# Só casa comandos que começam uma instrução (início, ou depois de ; & | ( ou $( ),
# para não pegar texto dentro de aspas, corpo de PR ou mensagens de commit.
INICIO='(^|[;&|(]|\$\()[[:space:]]*'

# Force push em qualquer forma (--force, --force-with-lease, -f).
if printf '%s' "$comando" | grep -Eq "${INICIO}git[[:space:]]+push([[:space:]]+[^;&|]*)?[[:space:]](--force|--force-with-lease|-f)([[:space:]]|\$)"; then
  bloquear "force push reescreve o histórico remoto."
fi

# Push direto para main ou master.
if printf '%s' "$comando" | grep -Eq "${INICIO}git[[:space:]]+push([[:space:]]+[^;&|]*)?[[:space:]](origin[[:space:]]+)?(HEAD:)?(refs/heads/)?(main|master)([[:space:]]|\$)"; then
  bloquear "push direto na branch principal. Mudanças entram só por PR."
fi

# rm -rf com alvo absoluto ou home, fora do diretório do projeto.
if printf '%s' "$comando" | grep -Eq "${INICIO}rm[[:space:]]+-[a-zA-Z]*r[a-zA-Z]*f|${INICIO}rm[[:space:]]+-[a-zA-Z]*f[a-zA-Z]*r"; then
  dono="${CLAUDE_PROJECT_DIR:-$PWD}"
  if printf '%s' "$comando" | grep -Eq '(^|[[:space:]])(/|~|\$HOME|%APPDATA%)'; then
    bloquear "rm -rf fora do projeto pode apagar dados do usuário ($dono é o projeto)."
  fi
fi

exit 0

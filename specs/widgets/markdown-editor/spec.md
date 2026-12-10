# Editor Markdown — spec

- **Tipo:** widget
- **Status:** rascunho
- **Tarefas no plano:** F5-T06

## Objetivo

Editar e ler arquivos Markdown (`.md`) dentro do Jarbas, mas só nas pastas que o usuário já liberou na configuração.

## Escopo

- **Dentro:** abrir um `.md` de uma pasta permitida, editar em texto puro, pré-visualizar em modo de leitura, salvar por clique; recusar qualquer caminho fora das pastas permitidas.
- **Fora:** criar pastas; renomear ou apagar arquivos; abrir outros formatos; imagens e links remotos (não são carregados); edição colaborativa.

## Histórias de usuário

- Como usuário, quero abrir uma anotação em Markdown e editá-la no Jarbas, para não trocar de programa.
- Como usuário, quero ver a versão formatada enquanto escrevo, para conferir o resultado.
- Como usuário, quero que o Jarbas recuse arquivos fora das pastas que eu liberei, para que nada escape do que permiti.

## Comportamento

- Abre um arquivo escolhido em uma pasta de `allowed_folders`. O caminho é resolvido com `Path.resolve()` antes da conferência; links simbólicos que saem da pasta são recusados.
- Edita em texto puro. Pré-visualização mostra o Markdown formatado (títulos, listas, negrito, código).
- Salvar só acontece por clique em "Salvar". Sem salvamento automático nesta versão.
- Raw HTML dentro do Markdown é mostrado como texto, não interpretado. Imagens e links não são carregados nem abertos automaticamente.
- Arquivo fora das pastas permitidas: mensagem "Esta pasta não está entre as que posso acessar." e nada é lido nem gravado.
- Arquivo que mudou no disco desde a abertura: salvar pede confirmação antes de sobrescrever.

## Critérios de aceite

- **AC001:** abre, edita e salva um `.md` em `tmp_path` que está em `allowed_folders` — verificado por `tests/widgets/test_markdown_editor.py`.
- **AC002:** recusa caminho fora de `allowed_folders`, `..` e link simbólico que sai da pasta, sem ler nem gravar — verificado por `tests/widgets/test_markdown_editor.py`.
- **AC003:** a pré-visualização não interpreta HTML bruto e não carrega imagem nem link remoto — verificado por `tests/widgets/test_markdown_editor.py`.
- **AC004:** salvar um arquivo alterado no disco pede confirmação antes de sobrescrever — verificado por `tests/widgets/test_markdown_editor.py`.

## Motores e ferramentas

- Não usa motor nesta versão.
- Reusa a regra de escopo de `src/jarbas/tools/files.py` (F3-T02), para que a pasta permitida seja a mesma em todo o Jarbas.
- Funciona offline.

## Segurança

- **Lê:** arquivos `.md` nas pastas permitidas, só o que o usuário abriu.
- **Grava:** só quando o usuário clica em "Salvar", e só na pasta permitida.
- **Executa ações:** nenhuma. Não executa código nem abre links.
- **Confirmação:** sobrescrita de arquivo alterado no disco.
- **Nunca vai ao motor:** o conteúdo do arquivo, a menos que o usuário peça ao motor explicitamente em outra tela, o que não faz parte desta spec.

## Dados

- Nenhum dado novo. Não precisa de migração.

## Questões em aberto

- Nenhuma.

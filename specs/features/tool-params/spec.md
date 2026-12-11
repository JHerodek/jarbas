# Spec: descrição dos parâmetros das ferramentas

Tarefa: F9-T14. Decisão do usuário (2026-12-11): próxima tarefa da IA local.

## Por quê

No notebook de referência, o `qwen3-4b` inventou argumentos quando o esquema só trazia o tipo de cada parâmetro: `path: ".md"` no teste com `curl` e `path: "meus_arquivos"` no app, o que gastou rodadas extras de cerca de 10 s cada. Com descrição e exemplo em cada parâmetro, o mesmo modelo acertou de primeira (`query: "reuniao"`, `file_pattern: "**/*.md"`, sem `path`).

## Comportamento

- `ToolRegistry.add` e `register` aceitam `params`: nome do parâmetro → descrição em pt-BR, com exemplo e, nos opcionais, o que o vazio significa.
- A descrição entra no esquema JSON (`properties.<nome>.description`) que os três motores recebem.
- Descrição de parâmetro que a função não tem é erro no registro (evita descrição esquecida depois de renomear).
- Todas as ferramentas com parâmetros ganham descrição.

## Critérios de aceite

- AC001: o esquema de um parâmetro descrito tem `type` e `description`; o de um não descrito, só `type`.
- AC002: `params` com nome inexistente levanta `ValueError` no registro.
- AC003: com a IA local no notebook, "Procure nos meus arquivos .md onde aparece a palavra reuniao" chama `search_text` sem `path` inventado na primeira rodada (checagem manual).

## Fora do escopo

Ferramentas por assunto (F9-T06) e mudança nas descrições das ferramentas em si.

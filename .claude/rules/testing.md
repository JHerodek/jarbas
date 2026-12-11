---
paths:
  - "tests/**/*.py"
  - "src/**/*.py"
---

# Testes

- Framework: **pytest**, com testes em `tests/` espelhando `src/jarbas/`. Testes de tela usam **pytest-qt** com `QT_QPA_PLATFORM=offscreen`.
- Sem meta de cobertura. Cada tarefa do plano entrega o teste que prova o seu critério de aceite.
- Comando: `uv run pytest`. Um arquivo: `uv run pytest tests/<caminho> -q`.

## Regras

- Testes nunca chamam APIs reais (Claude, Gemini, Google, Foundry Local) nem usam a conta do usuário. Use os motores falsos (`FakeEngine`) e simule os erros de limite para testar a troca de motor.
- Testes nunca leem nem escrevem no diretório de dados real do Jarbas. Use `tmp_path` e injete o caminho de dados pela configuração.
- Testes de voz usam áudio gerado ou arquivos pequenos em `tests/fixtures/`, nunca o microfone.
- Testes do mapeamento de ações usam eventos sintéticos, nunca o histórico real de janelas, arquivos ou navegador.
- O que só roda no Windows (janela ativa, build com PyInstaller) é marcado com `@pytest.mark.windows` e pulado nos outros sistemas.

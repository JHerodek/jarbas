# Checagem manual da observação no Windows (F7-T10)

Esta checagem não roda no Linux de desenvolvimento. Precisa de uma máquina Windows com o Jarbas instalado e com o Google Chrome.

Resultado da tarefa: **[ ] pendente** (preencher a tabela no fim e marcar a tarefa no plano só quando todos os itens passarem, ou registrar o que falhou).

## Preparação

1. Instalar as dependências: `uv sync`.
2. Rodar os testes marcados como `windows`: `uv run pytest -m windows -q`. Anotar o resultado na tabela.
3. Abrir o Chrome e deixar uma aba com um site qualquer aberta (para o histórico ter visitas recentes).
4. Escolher uma pasta de teste dentro de uma pasta permitida pela configuração, por exemplo `Documentos\jarbas-teste`, e criá-la vazia.
5. Iniciar o app com `uv run jarbas`.

## Roteiro

### 1. Janela ativa vira evento

- Na tela de observação, marcar a fonte **apps** e iniciar.
- Trocar de janela algumas vezes (Bloco de Notas, Explorador, navegador), esperando uns 5 segundos em cada uma.
- Parar a observação.
- Esperado: eventos do tipo `janela` com o nome do processo e a duração. Não deve aparecer o título da janela no resumo enviado ao motor.

### 2. Histórico do Chrome com o navegador aberto

- Com o Chrome aberto, marcar a fonte **navegador** e iniciar.
- Abrir um site novo no Chrome e esperar até o próximo ciclo de leitura (cerca de 5 minutos) ou parar e iniciar de novo.
- Esperado: nenhum erro de "arquivo em uso" (a leitura é de uma cópia) e um evento `visita` com o domínio do site novo. Não deve aparecer a URL completa.

### 3. Criação, movimentação e abertura de arquivo

- Marcar a fonte **arquivos**, escolher a pasta de teste e iniciar.
- Criar um arquivo `.txt` na pasta. Esperado: evento `arquivo` com `operacao` = criado.
- Renomear ou mover o arquivo dentro da pasta. Esperado: evento com `operacao` = movido.
- Abrir o arquivo com o Bloco de Notas. Esperado: evento com `operacao` = aberto.
- **Ponto em aberto:** o watchdog pode não emitir o evento de abertura no Windows. Se o item 3c não gerar evento, registrar "não gerou" e seguir a decisão já tomada no plano: tirar "aberto" da spec (`specs/features/observe/spec.md`) e ficar só com criado e movido.

### 4. A interface não trava durante a leitura do histórico

- Com o navegador observado e o Chrome com muitas abas ou histórico grande, iniciar a observação.
- Enquanto a leitura acontece, digitar e mover a janela do Jarbas.
- Esperado: a janela responde sem congelar. A leitura roda fora da thread da interface (`asyncio.to_thread`), então não deve haver travamento visível.

## Tabela de resultados

| Item | Resultado (OK / falhou / não gerou) | Observação |
|---|---|---|
| Testes `windows` (`uv run pytest -m windows -q`) | | |
| 1. Janela ativa vira evento com processo e duração | | |
| 2. Histórico lido com o Chrome aberto | | |
| 3a. Criação de arquivo gera evento | | |
| 3b. Movimentação gera evento | | |
| 3c. Abertura gera evento | | |
| 4. Interface não trava durante a leitura | | |

Data da checagem: ______  Máquina e versão do Windows: ______

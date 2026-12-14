# Textos do Alfred (pt-BR)

Todo texto que o usuário vê fica em `src/i18n/pt-BR/<área>.ts`, e não no meio do componente (`.claude/rules/code-style.md`).

## Como usar

```ts
// src/i18n/pt-BR/configuracoes.ts
export const configuracoes = {
  titulo: 'Configurações',
  salvo: (nome: string) => `${nome} salvo.`,
} as const;
```

```tsx
// src/pages/SettingsPage.tsx
import { configuracoes as t } from '../i18n/pt-BR/configuracoes';
import { comum } from '../i18n/pt-BR/comum';

<h1>{t.titulo}</h1>
<button>{comum.salvar}</button>
```

- Um arquivo por área (tela ou grupo de componentes). Nomes de arquivo e de chave em português, sem acento no nome do arquivo.
- Textos com variável: função que devolve a string (`salvo: (nome) => ...`).
- `comum.ts` é de uso compartilhado: não edite por área; use o que já existe ou crie a string na sua área.
- Só texto visível. Não traduza: nomes técnicos de API, chaves de `localStorage`, URLs, valores de enum, nomes de modelos, nomes de produtos de terceiros (Gemini, Foundry, Tauri, Outlook, Teams, WhatsApp).
- Marca: nome do produto é **Alfred**. "OpenJarvis" só aparece em créditos e em links para o projeto de origem.

## Glossário (use sempre estes termos)

| Inglês | pt-BR |
|---|---|
| Agent | Agente |
| Chat | Chat |
| Conversation | Conversa |
| Message | Mensagem |
| Model | Modelo |
| Engine | Motor |
| Provider | Provedor |
| Memory | Memória |
| Tools | Ferramentas |
| Settings | Configurações |
| Dashboard | Painel |
| Logs | Registros |
| Telemetry | Telemetria |
| Savings | Economia |
| Energy | Energia |
| Learning | Aprendizado |
| Data source | Fonte de dados |
| Setup | Configuração inicial |
| Save | Salvar |
| Cancel | Cancelar |
| Delete | Excluir |
| Edit | Editar |
| Close | Fechar |
| Retry | Tentar de novo |
| Loading… | Carregando… |
| Search | Buscar |
| Send | Enviar |
| Copy | Copiar |
| Approve / Deny | Aprovar / Recusar |
| Enable / Disable | Ativar / Desativar |
| Connect | Conectar |

## Estilo

- Português do Brasil, tom direto e cordial, tratando o usuário por "você" quando couber.
- Botões e ações no infinitivo ou imperativo curto: "Salvar", "Excluir conversa", "Tentar de novo".
- Mensagens de erro dizem o que aconteceu e o que fazer, sem culpar o usuário.
- Títulos curtos, em frase com inicial maiúscula ("Fontes de dados").

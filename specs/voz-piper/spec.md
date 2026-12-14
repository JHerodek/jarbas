# Voz neural offline embutida (Piper)

- **Tarefa do plano:** FU-T06
- **Status:** implementada; licença da voz e do Piper aguardam conferência do autor

## Objetivo
O Alfred fala em pt-BR sem depender da voz do Windows: o instalador traz uma voz neural (Piper) e o app a usa primeiro; sem ela, cai para a voz pt-BR do Windows (SAPI).

## Fora do escopo
- Escolher entre várias vozes na tela; clonar voz; escuta (FU-T07).

## Fluxo
1. O CI baixa a voz `pt_BR-faber-medium` (revisão fixada) do `rhasspy/piper-voices` e a põe no pacote (`modelos\piper`) com o MODEL_CARD.
2. `install.ps1` copia o modelo para `%APPDATA%\Alfred\voz\piper`.
3. `/alfred/voz/falar` usa `MotorVoz`: Piper se o modelo existe; senão SAPI.
4. O Piper roda em processo separado (`python -m piper`), texto pela entrada padrão, sem shell.

## Reuso do OpenJarvis
`TTSBackend` (via `TTSSapi`), interface `MotorSapi` já existente.

## Dados
- Texto de fala fica só na máquina (processo local). Nada vai ao motor de IA além do que já ia.
- Dependência nova: `piper-tts` (GPL-3.0-or-later) e `onnxruntime`. Licença registrada no `NOTICE`.

## Confirmações na tela
Nenhuma nova (fala não é ação externa).

## Textos em pt-BR
Mensagens de erro de fala já existentes em `voice/tts.py` e `voice/rotas.py`.

## Critérios de aceite
- **CA-1:** `tests/voice/test_piper_local.py` (modelo, escala, texto só pela entrada padrão, erro sem derrubar o app, escolha Piper/SAPI).
- **CA-2:** teste de instalação do CI (Windows) sintetiza uma frase real com o modelo instalado e confere o WAV.
- **CA-3 (manual):** no PC do usuário, o avatar fala e a boca se mexe.

## Riscos
- O `piper-tts` é GPL-3.0 e o Alfred é Apache-2.0: mitigado por rodar como processo separado, mas a decisão final é do autor.
- A licença da voz pt-BR não foi conferida daqui (huggingface.co bloqueado no contêiner); o MODEL_CARD aparece no log do CI.
- O instalador cresce algumas dezenas de MB.

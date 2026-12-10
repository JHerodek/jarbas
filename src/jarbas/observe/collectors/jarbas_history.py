"""Coletor do histórico do Jarbas: mensagens enviadas e ações executadas (fonte `historico`).

Só guarda o que é do próprio Jarbas e nunca o texto livre: uma mensagem vira um evento sem
conteúdo, e uma ação vira o nome da ferramenta e o resultado (ok ou falhou). Argumentos não
são gravados, porque podem conter caminhos completos ou texto digitado.
"""

from jarbas.observe.session import ObservationSession

SOURCE = "historico"


class JarbasHistoryCollector:
    def __init__(self, session: ObservationSession) -> None:
        self._session = session

    def record_message(self) -> bool:
        """Uma mensagem foi enviada ao Jarbas (texto ou voz). Sem o conteúdo."""
        return self._session.record(SOURCE, "mensagem", {})

    def record_action(self, tool: str, ok: bool) -> None:
        """Uma ação do registro foi executada. Sem os argumentos. Formato do ouvinte do registro."""
        self._session.record(
            SOURCE,
            "acao",
            {"nome": tool, "resultado": "ok" if ok else "falhou"},
        )

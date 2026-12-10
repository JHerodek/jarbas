"""Contrato de um widget do painel (ver specs/widgets/panel/spec.md).

Um widget é um objeto Python com id, título e tamanho do cartão. A tela desenha o
cartão; `open` e `close` são os ganchos para o widget criar e liberar o que usa.
Os widgets concretos chegam nas tarefas F5-T03 a F5-T07.
"""


class Widget:
    """Base dos widgets. Subclasses definem `widget_id`, `title` e o tamanho do cartão."""

    widget_id: str = ""
    title: str = ""
    width: int = 280
    height: int = 200

    def open(self) -> None:
        """Chamado quando o cartão abre. Pode levantar exceção: o painel isola a falha."""

    def close(self) -> None:
        """Chamado quando o cartão fecha. Libera o que foi aberto em `open`."""

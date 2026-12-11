"""AC012: nada de e-mail, telefone nem caminho absoluto vai ao motor no texto dos resumos."""

from jarbas.tools.summaries import redact


def test_redact_troca_e_mail_por_marca() -> None:
    texto = "Fale com joao.herodek@edensys.com.br amanhã"

    assert "@" not in redact(texto)
    assert "[e-mail]" in redact(texto)


def test_redact_troca_telefone_por_marca() -> None:
    texto = "Me liga no (11) 98765-4321 depois"

    assert "98765" not in redact(texto)
    assert "[telefone]" in redact(texto)


def test_redact_troca_caminho_absoluto_por_marca() -> None:
    texto = "Arquivo em /home/user/jarbas/dados/relatorio.docx"

    assert "/home/user" not in redact(texto)
    assert "[caminho]" in redact(texto)


def test_redact_deixa_texto_comum_intacto() -> None:
    texto = "Reunião de revisão do projeto na sexta, às 14h."

    assert redact(texto) == texto

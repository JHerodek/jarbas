import os
from pathlib import Path

import pytest

from jarbas.widgets.markdown_editor import (
    CHANGED_ON_DISK,
    NOT_ALLOWED,
    EditorError,
    MarkdownEditorWidget,
    render_preview,
)


@pytest.fixture
def pastas(tmp_path: Path) -> tuple[Path, Path]:
    permitida = tmp_path / "permitida"
    fora = tmp_path / "fora"
    permitida.mkdir()
    fora.mkdir()
    return permitida, fora


def test_abre_edita_e_salva_dentro_da_pasta_permitida(pastas: tuple[Path, Path]) -> None:
    permitida, _ = pastas
    nota = permitida / "nota.md"
    nota.write_text("# Oi\n", encoding="utf-8")
    editor = MarkdownEditorWidget([permitida])

    editor.open_file(str(nota))
    editor.edit("# Oi de novo\n")
    editor.save()

    assert nota.read_text(encoding="utf-8") == "# Oi de novo\n"


def test_recusa_pasta_fora_da_permitida(pastas: tuple[Path, Path]) -> None:
    permitida, fora = pastas
    secreta = fora / "secreta.md"
    secreta.write_text("segredo", encoding="utf-8")
    editor = MarkdownEditorWidget([permitida])

    with pytest.raises(EditorError) as erro:
        editor.open_file(str(secreta))

    assert str(erro.value) == NOT_ALLOWED
    assert editor.text == ""


def test_recusa_caminho_com_dois_pontos(pastas: tuple[Path, Path]) -> None:
    permitida, fora = pastas
    (fora / "x.md").write_text("x", encoding="utf-8")
    editor = MarkdownEditorWidget([permitida])

    with pytest.raises(EditorError):
        editor.open_file(str(permitida / ".." / "fora" / "x.md"))


def test_recusa_link_simbolico_que_sai_da_pasta(pastas: tuple[Path, Path]) -> None:
    permitida, fora = pastas
    alvo = fora / "alvo.md"
    alvo.write_text("fora", encoding="utf-8")
    atalho = permitida / "atalho.md"
    try:
        os.symlink(alvo, atalho)
    except OSError:
        pytest.skip("sistema sem permissão para criar link simbólico")
    editor = MarkdownEditorWidget([permitida])

    with pytest.raises(EditorError):
        editor.open_file(str(atalho))


def test_recusa_arquivo_que_nao_e_markdown(pastas: tuple[Path, Path]) -> None:
    permitida, _ = pastas
    (permitida / "dados.txt").write_text("x", encoding="utf-8")
    editor = MarkdownEditorWidget([permitida])

    with pytest.raises(EditorError):
        editor.open_file(str(permitida / "dados.txt"))


def test_pre_visualizacao_nao_interpreta_html_nem_carrega_remotos() -> None:
    texto = "<script>alert(1)</script>\n\n![foto](http://exemplo.invalido/a.png)\n[site](http://x)"

    html_saida = render_preview(texto)

    assert "<script" not in html_saida
    assert "<img" not in html_saida
    assert "<a " not in html_saida
    assert "&lt;script&gt;" in html_saida
    assert "foto (http://exemplo.invalido/a.png)" in html_saida


def test_pre_visualizacao_formata_titulos_listas_negrito_e_codigo() -> None:
    texto = "# Título\n\n- **forte** e *leve*\n- `código`\n\nParágrafo"

    html_saida = render_preview(texto)

    assert "<h1>Título</h1>" in html_saida
    assert "<li><b>forte</b> e <i>leve</i></li>" in html_saida
    assert "<li><code>código</code></li>" in html_saida
    assert "<p>Parágrafo</p>" in html_saida


def test_salvar_arquivo_alterado_no_disco_pede_confirmacao(pastas: tuple[Path, Path]) -> None:
    permitida, _ = pastas
    nota = permitida / "nota.md"
    nota.write_text("original", encoding="utf-8")
    editor = MarkdownEditorWidget([permitida])
    editor.open_file(str(nota))
    nota.write_text("mudado por outro programa", encoding="utf-8")
    later = nota.stat().st_mtime_ns + 5_000_000_000
    os.utime(nota, ns=(later, later))
    editor.edit("minha versão")

    with pytest.raises(EditorError) as erro:
        editor.save()
    assert str(erro.value) == CHANGED_ON_DISK
    assert nota.read_text(encoding="utf-8") == "mudado por outro programa"

    editor.save(confirm_overwrite=True)
    assert nota.read_text(encoding="utf-8") == "minha versão"


def test_arquivo_fora_de_utf8_vira_mensagem_na_tela(pastas: tuple[Path, Path]) -> None:
    permitida, _ = pastas
    nota = permitida / "latin1.md"
    nota.write_bytes("# Ação\n".encode("latin-1"))
    editor = MarkdownEditorWidget([permitida])

    with pytest.raises(EditorError, match="UTF-8"):
        editor.open_file(str(nota))


def test_falha_ao_gravar_vira_mensagem_na_tela(
    pastas: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    permitida, _ = pastas
    nota = permitida / "nota.md"
    nota.write_text("# Oi\n", encoding="utf-8")
    editor = MarkdownEditorWidget([permitida])
    editor.open_file(str(nota))

    def recusa(*_args: object, **_kwargs: object) -> int:
        raise PermissionError("arquivo em uso")  # somente leitura ou aberto em outro programa

    monkeypatch.setattr(Path, "write_text", recusa)
    with pytest.raises(EditorError, match="gravar"):
        editor.save()

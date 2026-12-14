"""Testes da criação de relatório a partir de modelo: plano, prévia, confirmação, recusa."""

import os
from pathlib import Path

import pytest
from docx import Document

from alfred.connectors.onedrive_folder import PastaOneDrive
from alfred.tools.confirm import ChamadaFerramenta, EstadoAcao, PortaoConfirmacao
from alfred.tools.documents import (
    NOME_FERRAMENTA,
    ErroDocumento,
    copia_de_seguranca,
    criar_ferramenta_relatorio,
    criar_relatorio,
    planejar_relatorio,
    previa_relatorio,
)
from alfred.tools.registry import TipoFerramenta


@pytest.fixture
def pasta(tmp_path: Path) -> PastaOneDrive:
    raiz = tmp_path / "OneDrive"
    raiz.mkdir()
    modelo = Document()
    modelo.add_paragraph("Relatório de {{cliente}} referente a {{mes}}.")
    tabela = modelo.add_table(rows=1, cols=1)
    tabela.rows[0].cells[0].text = "Responsável: {{responsavel}}"
    modelo.save(raiz / "modelo.docx")
    (raiz / "outro.txt").write_text("texto", encoding="utf-8")
    return PastaOneDrive(raiz)


CAMPOS = {"cliente": "Acme", "mes": "abril", "responsavel": "Ana"}


def _criar(pasta: PastaOneDrive, destino: str, campos: dict[str, object] | None = None) -> Path:
    plano = planejar_relatorio(pasta, "modelo.docx", destino, campos or CAMPOS)
    return criar_relatorio(pasta, plano)


def _textos(caminho: Path) -> list[str]:
    documento = Document(str(caminho))
    return [p.text for p in documento.paragraphs] + [
        c.text for t in documento.tables for linha in t.rows for c in linha.cells
    ]


def _argumentos(destino: str = "relatorios/abril.docx") -> dict[str, object]:
    return {"modelo": "modelo.docx", "destino": destino, "campos": CAMPOS}


def _portao(pasta: PastaOneDrive) -> PortaoConfirmacao:
    return PortaoConfirmacao({NOME_FERRAMENTA: criar_ferramenta_relatorio(pasta)})


def test_ferramenta_e_externa(pasta: PastaOneDrive) -> None:
    assert criar_ferramenta_relatorio(pasta).tipo is TipoFerramenta.EXTERNA


def test_previa_mostra_destino_modelo_e_campos(pasta: PastaOneDrive) -> None:
    texto = previa_relatorio(planejar_relatorio(pasta, "modelo.docx", "abril.docx", CAMPOS))

    assert "abril.docx" in texto
    assert "modelo.docx" in texto
    assert "cliente: Acme" in texto


def test_previa_mostra_campo_que_nao_sera_usado(pasta: PastaOneDrive) -> None:
    plano = planejar_relatorio(pasta, "modelo.docx", "x.docx", {**CAMPOS, "extra": "1"})

    assert "extra" in previa_relatorio(plano)
    assert "extra" not in plano.campos


def test_previa_e_o_que_e_gravado_com_quebra_de_linha_e_campo_extra(pasta: PastaOneDrive) -> None:
    campos = {**CAMPOS, "cliente": "Acme\nLtda", "sem_marcador": "x"}
    plano = planejar_relatorio(pasta, "modelo.docx", "abril.docx", campos)

    criado = criar_relatorio(pasta, plano)

    textos = _textos(criado)
    assert "Relatório de Acme Ltda referente a abril." in textos
    assert plano.campos["cliente"] == "Acme Ltda"
    assert "sem_marcador" not in plano.campos
    assert "Acme Ltda" in previa_relatorio(plano)


def test_valor_nao_e_reprocessado_na_substituicao(pasta: PastaOneDrive) -> None:
    criado = _criar(pasta, "x.docx", {**CAMPOS, "cliente": "{{mes}}"})

    assert "Relatório de {{mes}} referente a abril." in _textos(criado)


def test_solicitar_nao_cria_nada_ate_a_confirmacao(pasta: PastaOneDrive) -> None:
    portao = _portao(pasta)

    resultado = portao.solicitar(ChamadaFerramenta(NOME_FERRAMENTA, _argumentos()))

    assert resultado.executada is False
    assert resultado.acao is not None
    assert not (pasta.raiz / "relatorios" / "abril.docx").exists()


def test_previa_de_destino_existente_avisa_que_nao_sera_criado(pasta: PastaOneDrive) -> None:
    (pasta.raiz / "abril.docx").write_bytes(b"importante")
    portao = _portao(pasta)

    resultado = portao.solicitar(ChamadaFerramenta(NOME_FERRAMENTA, _argumentos("abril.docx")))

    assert resultado.acao is not None
    assert "Não será criado" in resultado.acao.texto


def test_confirmacao_cria_o_relatorio_preenchido(pasta: PastaOneDrive) -> None:
    portao = _portao(pasta)
    pendente = portao.solicitar(ChamadaFerramenta(NOME_FERRAMENTA, _argumentos())).acao
    assert pendente is not None

    saida = portao.confirmar(pendente.id)

    assert "abril.docx" in saida
    textos = _textos(pasta.raiz / "relatorios" / "abril.docx")
    assert "Relatório de Acme referente a abril." in textos
    assert "Responsável: Ana" in textos


def test_recusar_nao_cria_nada(pasta: PastaOneDrive) -> None:
    portao = _portao(pasta)
    pendente = portao.solicitar(ChamadaFerramenta(NOME_FERRAMENTA, _argumentos())).acao
    assert pendente is not None

    portao.recusar(pendente.id)

    assert portao.estado_de(pendente.id) is EstadoAcao.RECUSADA
    assert not (pasta.raiz / "relatorios").exists()


def test_nunca_sobrescreve_arquivo_existente(pasta: PastaOneDrive) -> None:
    (pasta.raiz / "abril.docx").write_bytes(b"importante")

    with pytest.raises(ErroDocumento, match="Já existe"):
        _criar(pasta, "abril.docx")
    assert (pasta.raiz / "abril.docx").read_bytes() == b"importante"


def test_arquivo_que_aparece_depois_do_plano_nao_e_sobrescrito(pasta: PastaOneDrive) -> None:
    plano = planejar_relatorio(pasta, "modelo.docx", "abril.docx", CAMPOS)
    (pasta.raiz / "abril.docx").write_bytes(b"sincronizado agora")

    with pytest.raises(ErroDocumento, match="Já existe"):
        criar_relatorio(pasta, plano)
    assert (pasta.raiz / "abril.docx").read_bytes() == b"sincronizado agora"


@pytest.mark.parametrize(
    "destino",
    [
        "../fora.docx",
        "/tmp/fora.docx",
        "C:\\fora.docx",
        "C:fora.docx",
        "\\\\servidor\\compartilhamento\\x.docx",
        "sub/../../fora.docx",
    ],
)
def test_recusa_destino_fora_da_pasta(pasta: PastaOneDrive, destino: str) -> None:
    with pytest.raises(ErroDocumento):
        planejar_relatorio(pasta, "modelo.docx", destino, CAMPOS)


@pytest.mark.parametrize("destino", ["CON.docx", "nul.docx", "abril:oculto.docx"])
def test_recusa_nome_invalido_no_windows(pasta: PastaOneDrive, destino: str) -> None:
    with pytest.raises(ErroDocumento, match="inválido|Destino"):
        planejar_relatorio(pasta, "modelo.docx", destino, CAMPOS)


def test_recusa_link_na_pasta_de_destino_que_aponta_para_fora(
    pasta: PastaOneDrive, tmp_path: Path
) -> None:
    fora = tmp_path / "fora"
    fora.mkdir()
    try:
        os.symlink(fora, pasta.raiz / "atalho")
    except (OSError, NotImplementedError):
        pytest.skip("sistema sem suporte a links simbólicos")

    with pytest.raises(ErroDocumento):
        planejar_relatorio(pasta, "modelo.docx", "atalho/novo.docx", CAMPOS)
    assert not (fora / "novo.docx").exists()


def test_recusa_link_quebrado_no_destino(pasta: PastaOneDrive, tmp_path: Path) -> None:
    try:
        os.symlink(tmp_path / "nao-existe.docx", pasta.raiz / "quebrado.docx")
    except (OSError, NotImplementedError):
        pytest.skip("sistema sem suporte a links simbólicos")

    with pytest.raises(ErroDocumento, match="fora da pasta|Já existe"):
        planejar_relatorio(pasta, "modelo.docx", "quebrado.docx", CAMPOS)


def test_recusa_destino_que_nao_e_docx(pasta: PastaOneDrive) -> None:
    with pytest.raises(ErroDocumento, match="docx"):
        planejar_relatorio(pasta, "modelo.docx", "abril.txt", CAMPOS)


def test_recusa_modelo_fora_da_pasta_ou_que_nao_e_docx(pasta: PastaOneDrive) -> None:
    with pytest.raises(ErroDocumento):
        planejar_relatorio(pasta, "../modelo.docx", "x.docx", {})
    with pytest.raises(ErroDocumento, match="modelo precisa"):
        planejar_relatorio(pasta, "outro.txt", "x.docx", {})


def test_recusa_campo_grande_demais_ou_tipo_estranho(pasta: PastaOneDrive) -> None:
    with pytest.raises(ErroDocumento, match="passa de"):
        planejar_relatorio(pasta, "modelo.docx", "x.docx", {"cliente": "a" * 600})
    with pytest.raises(ErroDocumento, match="texto ou número"):
        planejar_relatorio(pasta, "modelo.docx", "x.docx", {"cliente": {"a": 1}})


def test_copia_de_seguranca_guarda_a_versao_anterior(tmp_path: Path) -> None:
    original = tmp_path / "relatorio.docx"
    original.write_bytes(b"versao 1")

    copia = copia_de_seguranca(original, tmp_path / "copias")

    assert copia.parent == tmp_path / "copias"
    assert copia.read_bytes() == b"versao 1"
    assert copia.name.startswith("relatorio.")
    assert copia.suffix == ".docx"


@pytest.mark.parametrize("campos", [["a", "b"], "texto", 3])
def test_campos_em_lista_viram_pendencia_recusada(pasta: PastaOneDrive, campos: object) -> None:
    resultado = _portao(pasta).solicitar(
        ChamadaFerramenta(
            NOME_FERRAMENTA, {"modelo": "modelo.docx", "destino": "n.docx", "campos": campos}
        )
    )

    assert resultado.executada is False
    assert resultado.acao is not None
    assert "Não será criado" in resultado.acao.texto

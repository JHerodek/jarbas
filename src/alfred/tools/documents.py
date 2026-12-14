"""Criação de relatório .docx a partir de modelo na pasta do OneDrive, com confirmação (F5-T05).

Ferramenta `external`: o motor só propõe. Um único plano (`planejar_relatorio`) define o que
será criado; a prévia mostra esse plano e a gravação usa o mesmo plano. Só a confirmação na
tela cria o arquivo. Nunca sobrescreve: a criação é exclusiva (`xb`), então um arquivo que
apareça entre a checagem e a gravação faz a operação falhar, sem sobrescrever.

`copia_de_seguranca` é uma função de apoio para as ferramentas que alteram arquivos
existentes (ainda não existem); este fluxo não altera nada.
"""

from __future__ import annotations

import io
import re
import shutil
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

from docx import Document

from alfred.connectors.onedrive_folder import ErroArquivo, PastaOneDrive
from alfred.tools.registry import Ferramenta, TipoFerramenta

NOME_FERRAMENTA = "criar_relatorio_de_modelo"
MAX_CAMPOS = 30
MAX_VALOR = 500
_MARCADOR = re.compile(r"\{\{(\w+)\}\}")
_PROIBIDOS = set('<>:"|?*\x00')
_RESERVADOS = {"CON", "PRN", "AUX", "NUL"} | {f"COM{n}" for n in range(1, 10)}
_RESERVADOS |= {f"LPT{n}" for n in range(1, 10)}


class ErroDocumento(Exception):
    """Pedido de documento recusado: destino inválido, já existente ou campos fora do limite."""


@dataclass(frozen=True)
class PlanoRelatorio:
    """O que será criado. A prévia e a gravação usam este mesmo objeto."""

    modelo: str
    destino: str
    campos: dict[str, str]
    ignorados: list[str] = field(default_factory=list)


def _validar_componente(nome: str) -> None:
    base = nome.split(".")[0].upper()
    if (
        not nome
        or any(c in _PROIBIDOS for c in nome)
        or nome.endswith((" ", "."))
        or base in _RESERVADOS
    ):
        raise ErroDocumento(f"Nome de arquivo inválido no Windows: {nome!r}.")


def _caminho_destino(pasta: PastaOneDrive, relativo: str) -> Path:
    texto = relativo.replace("\\", "/").strip()
    if (
        not texto
        or PurePosixPath(texto).is_absolute()
        or PureWindowsPath(texto).drive
        or ".." in PurePosixPath(texto).parts
    ):
        raise ErroDocumento("Destino fora da pasta do OneDrive.")
    if not texto.lower().endswith(".docx"):
        raise ErroDocumento("O relatório novo precisa ser um arquivo .docx.")
    for parte in PurePosixPath(texto).parts:
        _validar_componente(parte)
    raiz = pasta.raiz.resolve()
    candidato = (raiz / texto).resolve()
    if not candidato.is_relative_to(raiz):
        raise ErroDocumento("Destino fora da pasta do OneDrive.")
    if candidato.exists() or candidato.is_symlink():
        raise ErroDocumento("Já existe um arquivo com esse nome. Escolha outro nome.")
    return candidato


def _validar_campos(campos: Mapping[str, Any]) -> dict[str, str]:
    if not isinstance(campos, Mapping):
        raise ErroDocumento("Os campos precisam ser pares de nome e valor.")
    if len(campos) > MAX_CAMPOS:
        raise ErroDocumento(f"Use no máximo {MAX_CAMPOS} campos.")
    limpos: dict[str, str] = {}
    for chave, valor in campos.items():
        if not isinstance(valor, (str, int, float)):
            raise ErroDocumento(f"O campo {chave} precisa ser texto ou número.")
        texto = " ".join(str(valor).split())
        if len(texto) > MAX_VALOR:
            raise ErroDocumento(f"O campo {chave} passa de {MAX_VALOR} caracteres.")
        limpos[str(chave)] = texto
    return limpos


def planejar_relatorio(
    pasta: PastaOneDrive, modelo: str, destino: str, campos: Mapping[str, Any]
) -> PlanoRelatorio:
    """Valida tudo e diz o que será criado. Não grava nada."""
    try:
        caminho_modelo = pasta.resolver(modelo)
    except ErroArquivo as erro:
        raise ErroDocumento(str(erro)) from erro
    if caminho_modelo.suffix.lower() != ".docx":
        raise ErroDocumento("O modelo precisa ser um arquivo .docx.")
    _caminho_destino(pasta, destino)
    limpos = _validar_campos(campos)
    marcadores = set(_MARCADOR.findall(_texto_modelo(caminho_modelo)))
    ignorados = sorted(set(limpos) - marcadores)
    return PlanoRelatorio(
        modelo=modelo.replace("\\", "/"),
        destino=destino.replace("\\", "/"),
        campos={k: v for k, v in limpos.items() if k in marcadores},
        ignorados=ignorados,
    )


def previa_relatorio(plano: PlanoRelatorio) -> str:
    """Texto exato que o usuário vê antes de confirmar: o mesmo plano que será gravado."""
    linhas = [f"Criar o arquivo {plano.destino} a partir do modelo {plano.modelo}, com:"]
    linhas.extend(f"  {chave}: {valor}" for chave, valor in plano.campos.items())
    if plano.ignorados:
        sem_marcador = ", ".join(plano.ignorados)
        linhas.append(f"Campos sem marcador no modelo (não serão usados): {sem_marcador}")
    return "\n".join(linhas)


def _texto_modelo(caminho: Path) -> str:
    documento = Document(str(caminho))
    partes = [p.text for p in documento.paragraphs]
    partes += [c.text for t in documento.tables for linha in t.rows for c in linha.cells]
    return "\n".join(partes)


def copia_de_seguranca(caminho: Path, pasta_copias: Path) -> Path:
    """Copia `caminho` para `pasta_copias` com data e hora no nome. Devolve o caminho da cópia."""
    pasta_copias.mkdir(parents=True, exist_ok=True)
    carimbo = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    destino = pasta_copias / f"{caminho.stem}.{carimbo}{caminho.suffix}"
    shutil.copy2(caminho, destino)
    return destino


def _trocar(paragrafo: Any, campos: Mapping[str, str]) -> None:
    """Troca os marcadores em uma passada só: o valor de um campo nunca é reprocessado."""
    if "{{" not in paragrafo.text:
        return
    texto = _MARCADOR.sub(lambda m: campos.get(m.group(1), m.group(0)), paragrafo.text)
    for execucao in paragrafo.runs[1:]:
        execucao.text = ""
    if paragrafo.runs:
        paragrafo.runs[0].text = texto
    else:
        paragrafo.add_run(texto)


def criar_relatorio(pasta: PastaOneDrive, plano: PlanoRelatorio) -> Path:
    """Grava o plano. O arquivo nasce na memória e é criado com `xb`, sem sobrescrever."""
    caminho_modelo = pasta.resolver(plano.modelo)
    caminho_destino = _caminho_destino(pasta, plano.destino)

    documento = Document(str(caminho_modelo))
    for paragrafo in documento.paragraphs:
        _trocar(paragrafo, plano.campos)
    for tabela in documento.tables:
        for linha in tabela.rows:
            for celula in linha.cells:
                for paragrafo in celula.paragraphs:
                    _trocar(paragrafo, plano.campos)
    buffer = io.BytesIO()
    documento.save(buffer)

    caminho_destino.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(caminho_destino, "xb") as arquivo:
            arquivo.write(buffer.getvalue())
    except FileExistsError as erro:
        raise ErroDocumento("Já existe um arquivo com esse nome. Escolha outro nome.") from erro
    return caminho_destino


def criar_ferramenta_relatorio(pasta: PastaOneDrive) -> Ferramenta:
    """Ferramenta `external`: o executor só roda depois da confirmação do usuário."""

    def planejar(argumentos: Mapping[str, Any]) -> PlanoRelatorio:
        return planejar_relatorio(
            pasta,
            str(argumentos.get("modelo", "")),
            str(argumentos.get("destino", "")),
            argumentos.get("campos") or {},
        )

    def descrever(argumentos: Mapping[str, Any]) -> str:
        try:
            return previa_relatorio(planejar(argumentos))
        except ErroDocumento as erro:
            return f"Não será criado: {erro}"

    def executor(argumentos: Mapping[str, Any]) -> str:
        criado = criar_relatorio(pasta, planejar(argumentos))
        return f"Relatório criado: {criado.name}."

    return Ferramenta(
        nome=NOME_FERRAMENTA,
        tipo=TipoFerramenta.EXTERNA,
        descricao="Cria um relatório .docx a partir de um modelo da pasta do OneDrive.",
        executor=executor,
        descrever=descrever,
    )

"""`send_email`: envia e-mail pelo Outlook clássico (COM), com contato por nome e anexo permitido.

Envio sempre pede confirmação na tela (decisão F8-T01). O endereço do contato fica dentro do
backend: a ferramenta devolve só o nome de exibição. O anexo precisa estar numa pasta permitida
e ter extensão de documento ou imagem. Não se contorna o aviso de segurança do Outlook.

O backend padrão usa `win32com` e só funciona no Windows, com o Outlook clássico instalado.
"""

import importlib
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

from jarbas.tools.contacts import Chooser, Contact, resolve_contact
from jarbas.tools.desktop_open import OPENABLE_EXTENSIONS
from jarbas.tools.files import scoped_path
from jarbas.tools.registry import ToolError, ToolRegistry

MAX_SUBJECT_CHARS = 200
MAX_BODY_CHARS = 10000
NO_CLASSIC_OUTLOOK = "Não encontrei o Outlook clássico; o novo Outlook não permite automação local."


@dataclass(frozen=True)
class MailItem:
    """Item da caixa de entrada. O endereço do remetente não sai daqui: só o nome."""

    sender: str
    subject: str
    received: datetime
    body: str


class OutlookBackend(Protocol):
    def classic_available(self) -> bool: ...

    def contacts(self) -> list[Contact]: ...

    def send(self, address: str, subject: str, body: str, attachment: str | None) -> None: ...

    def inbox_since(self, since: datetime) -> list[MailItem]: ...


def check_attachment(raw: str, roots: Sequence[Path]) -> Path | None:
    """Anexo dentro de uma pasta permitida, com extensão de documento ou imagem. Vazio: nenhum."""
    if not raw.strip():
        return None
    if not roots:
        raise ToolError("nenhuma pasta permitida na configuração")
    try:
        target = scoped_path(raw, roots)
    except ToolError as exc:
        raise ToolError("anexo fora das pastas permitidas") from exc
    if not target.is_file():
        raise ToolError("anexo não encontrado")
    if target.suffix.lower() not in OPENABLE_EXTENSIONS:
        raise ToolError(f"tipo de anexo não enviado pelo Jarbas: {target.suffix or 'sem extensão'}")
    return target


def build_outlook_tools(
    registry: ToolRegistry,
    allowed_folders: Sequence[Path],
    *,
    backend: OutlookBackend | None = None,
    chooser: Chooser | None = None,
) -> ToolRegistry:
    """Registra `send_email` (pede confirmação na tela)."""
    roots = tuple(folder.resolve() for folder in allowed_folders)
    outlook: OutlookBackend = backend if backend is not None else Win32OutlookBackend()

    def send_email(contact: str, subject: str, body: str, attachment: str = "") -> str:
        """Envia um e-mail pelo Outlook clássico para um contato, com anexo opcional."""
        if not outlook.classic_available():
            raise ToolError(NO_CLASSIC_OUTLOOK)
        if len(subject) > MAX_SUBJECT_CHARS:
            raise ToolError(f"assunto acima de {MAX_SUBJECT_CHARS} caracteres")
        if len(body) > MAX_BODY_CHARS:
            raise ToolError(f"corpo acima de {MAX_BODY_CHARS} caracteres")
        target = resolve_contact(contact, outlook.contacts(), chooser)
        if not target.address:
            raise ToolError(f"contato sem e-mail: {target.name}")
        anexo = check_attachment(attachment, roots)
        outlook.send(target.address, subject, body, str(anexo) if anexo else None)
        return f"e-mail enviado para {target.name}"

    def describe_send(contact: str, subject: str, body: str, attachment: str = "") -> str:
        """Texto da confirmação: o destinatário já resolvido e o assunto."""
        target = resolve_contact(contact, outlook.contacts(), chooser)
        return f"Para {target.name}, assunto: {subject[:MAX_SUBJECT_CHARS]}"

    registry.add(
        send_email,
        "Envia um e-mail pelo Outlook clássico para um contato, com anexo de pasta permitida.",
        confirms=True,
        describe=describe_send,
        params={
            "contact": "Nome do contato no Outlook, ex.: Maria Silva",
            "subject": "Assunto do e-mail",
            "body": "Texto do e-mail",
            "attachment": "Caminho do anexo numa pasta permitida. Opcional; vazio = sem anexo.",
        },
    )
    return registry


class Win32OutlookBackend:
    """Outlook clássico por COM, carregado na primeira ação. Não testado neste sistema."""

    def _app(self) -> Any:
        try:
            win32 = importlib.import_module("win32com.client")
            return win32.Dispatch("Outlook.Application")
        except Exception as exc:
            raise ToolError(NO_CLASSIC_OUTLOOK) from exc

    def classic_available(self) -> bool:
        try:
            self._app()
        except ToolError:
            return False
        return True

    def contacts(self) -> list[Contact]:
        app = self._app()
        found: list[Contact] = []
        items = app.GetNamespace("MAPI").GetDefaultFolder(10).Items  # 10 = contatos
        for item in items:
            name = str(getattr(item, "FullName", "") or "")
            if not name:
                continue
            found.append(
                Contact(
                    name=name,
                    alias=str(getattr(item, "NickName", "") or ""),
                    address=str(getattr(item, "Email1Address", "") or ""),
                )
            )
        return found

    def inbox_since(self, since: datetime) -> list[MailItem]:
        """Itens recebidos depois de `since`, do mais novo para o mais antigo."""
        items = self._app().GetNamespace("MAPI").GetDefaultFolder(6).Items  # 6 = caixa de entrada
        items.Sort("[ReceivedTime]", True)
        found: list[MailItem] = []
        for item in items:
            received = _aware(item.ReceivedTime)
            if received <= since:
                break
            found.append(
                MailItem(
                    sender=str(getattr(item, "SenderName", "") or ""),
                    subject=str(getattr(item, "Subject", "") or ""),
                    received=received,
                    body=str(getattr(item, "Body", "") or ""),
                )
            )
        return found

    def send(self, address: str, subject: str, body: str, attachment: str | None) -> None:
        mail = self._app().CreateItem(0)  # 0 = e-mail
        mail.To = address
        mail.Subject = subject
        mail.Body = body
        if attachment:
            mail.Attachments.Add(attachment)
        mail.Send()


def _aware(value: Any) -> datetime:
    """Data do COM como datetime com fuso. Sem fuso, o COM usa a hora local."""
    moment = datetime(value.year, value.month, value.day, value.hour, value.minute, value.second)
    return moment.astimezone(UTC)

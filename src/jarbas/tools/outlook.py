"""E-mail pelo Outlook clássico, por COM (F8-T06).

- `send_email(contact, subject, body, attachment)`: procura o contato nos contatos do Outlook
  (nome ou apelido), mostra destinatário, assunto, texto e anexo na tela e só envia depois do
  Sim. Anexo só de pasta permitida (mesmo `scoped_path` dos arquivos).
- O novo Outlook não tem COM: o Jarbas avisa e não tenta outro caminho.

O backend real usa pywin32 (importado sob demanda, só no Windows). Os testes usam um
backend simulado; nenhum teste abre o Outlook.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol

from jarbas.tools.contacts import ContactRecord, resolve_contact
from jarbas.tools.files import scoped_path
from jarbas.tools.registry import ToolError, ToolRegistry

OUTLOOK_MISSING = "Não encontrei o Outlook clássico; o novo Outlook não permite automação local."
OLK_FOLDER_CONTACTS = 10  # olFolderContacts
OLK_MAIL_ITEM = 0  # olMailItem
OLK_FOLDER_INBOX = 6  # olFolderInbox
# Teto de leitura da caixa de entrada: o resumo usa só os mais recentes (o resto é contado).
INBOX_SCAN_LIMIT = 500
PREVIEW_TEXT_LIMIT = 500


@dataclass(frozen=True)
class MailRecord:
    """Um e-mail recebido, só com o que o resumo usa: nome do remetente, assunto e texto."""

    sender: str
    subject: str
    received: datetime
    body: str


class OutlookBackend(Protocol):
    """O que o Jarbas precisa do Outlook clássico. Os testes usam uma versão simulada."""

    def contacts(self) -> list[ContactRecord]:
        """Contatos da pasta de contatos padrão (com e-mail principal)."""
        ...

    def inbox_since(self, since: datetime) -> list[MailRecord]:
        """E-mails da caixa de entrada recebidos depois de `since`, do mais novo ao mais antigo.

        Não marca nenhum e-mail como lido.
        """
        ...

    def send(self, email: str, subject: str, body: str, attachment: Path | None) -> None:
        """Monta e envia a mensagem."""
        ...


class ComOutlookBackend:
    """Backend real por COM (pywin32). Só funciona no Windows com o Outlook clássico."""

    def _app(self) -> Any:  # COM devolve objetos dinâmicos; não há tipo útil para eles.
        try:
            import pythoncom
            import win32com.client

            pythoncom.CoInitialize()  # a chamada roda numa thread de trabalho
            return win32com.client.Dispatch("Outlook.Application")
        except Exception as exc:
            # Sem o pacote, sem o Outlook ou com o novo Outlook: sempre a mesma mensagem.
            raise ToolError(OUTLOOK_MISSING) from exc

    def contacts(self) -> list[ContactRecord]:
        folder = self._app().GetNamespace("MAPI").GetDefaultFolder(OLK_FOLDER_CONTACTS)
        records: list[ContactRecord] = []
        for item in folder.Items:
            email = getattr(item, "Email1Address", "") or ""
            if not email:
                continue
            nickname = getattr(item, "NickName", "") or ""
            name = getattr(item, "FullName", "") or ""
            records.append(
                ContactRecord(name=name, aliases=(nickname,) if nickname else (), email=email)
            )
        return records

    def inbox_since(self, since: datetime) -> list[MailRecord]:
        folder = self._app().GetNamespace("MAPI").GetDefaultFolder(OLK_FOLDER_INBOX)
        items = folder.Items
        items.Sort("[ReceivedTime]", True)  # mais novos primeiro
        records: list[MailRecord] = []
        for item in items:
            received = item.ReceivedTime
            if received <= since or len(records) >= INBOX_SCAN_LIMIT:
                break
            records.append(
                MailRecord(
                    sender=getattr(item, "SenderName", "") or "",
                    subject=getattr(item, "Subject", "") or "",
                    received=received,
                    body=getattr(item, "Body", "") or "",
                )
            )
        return records

    def send(self, email: str, subject: str, body: str, attachment: Path | None) -> None:
        mail = self._app().CreateItem(OLK_MAIL_ITEM)
        mail.To = email
        mail.Subject = subject
        mail.Body = body
        if attachment is not None:
            mail.Attachments.Add(str(attachment))
        mail.Send()


def build_outlook_tools(
    registry: ToolRegistry,
    allowed_folders: Sequence[Path],
    backend: OutlookBackend | None = None,
) -> ToolRegistry:
    """Registra `send_email` (pede confirmação; a tela mostra o destinatário resolvido)."""
    roots = tuple(folder.resolve() for folder in allowed_folders)
    device: OutlookBackend = backend if backend is not None else ComOutlookBackend()

    def prepare(
        contact: str, subject: str, body: str, attachment: str
    ) -> tuple[ContactRecord, Path | None]:
        if not subject.strip():
            raise ToolError("diga o assunto do e-mail")
        record = resolve_contact(device.contacts(), contact)
        attached: Path | None = None
        if attachment.strip():
            attached = scoped_path(attachment, roots)
            if not attached.is_file():
                raise ToolError(f"anexo não encontrado: {attachment}")
        return record, attached

    def preview(contact: str, subject: str, body: str, attachment: str = "") -> dict[str, str]:
        record, attached = prepare(contact, subject, body, attachment)
        return {
            "para": f"{record.name} <{record.email}>",
            "assunto": subject,
            "texto": body[:PREVIEW_TEXT_LIMIT],
            "anexo": attached.name if attached is not None else "",
        }

    def send_email(contact: str, subject: str, body: str, attachment: str = "") -> str:
        """Envia um e-mail pelo Outlook clássico para um contato (nome ou apelido)."""
        record, attached = prepare(contact, subject, body, attachment)
        device.send(record.email, subject, body, attached)
        return f"E-mail enviado para {record.name}."

    registry.add(
        send_email,
        "Envia um e-mail pelo Outlook clássico a um contato (nome ou apelido), com anexo opcional "
        "de uma pasta permitida. A tela mostra o destinatário antes de enviar.",
        confirms=True,
        preview=preview,
    )
    return registry

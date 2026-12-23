"""Authenticated mail transports. Approval and suppression remain worker decisions."""

from __future__ import annotations

import imaplib
import re
import smtplib
import socket
import ssl
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from email import policy
from email.headerregistry import Address
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from urllib.parse import urlsplit

from . import _net
from ._net import Config, Data, ProviderError, hostname, required
from .oauth import RefreshHandler, access_token

_TIMEOUT = 20
IMAP_BYTES = 256 * 1024
_ID = re.compile(r"<[a-zA-Z0-9.!#$%&'*+/=?^_{}|~-]{1,150}@[a-zA-Z0-9.-]{1,253}>")
_MAIL_LOCAL = re.compile(r"[a-zA-Z0-9.!#$%&'*+/=?^_{}|~-]{1,64}")


def address(value: str) -> str:
    """One plain ASCII mailbox only. Never accept an address list or header value."""
    if not isinstance(value, str) or len(value) > 254 or value.count("@") != 1:
        raise ProviderError("Use a single email address without a display name.")
    local, domain = value.split("@")
    if not _MAIL_LOCAL.fullmatch(local) or ".." in local or local[0] == "." or local[-1] == ".":
        raise ProviderError("Check the email address.")
    canonical = f"{local}@{hostname(domain)}"
    if len(canonical) > 254:
        raise ProviderError("The email address is too long after domain normalization.")
    return canonical


@dataclass(frozen=True, repr=False)
class _Account:
    email: str
    smtp_host: str
    smtp_port: int
    imap_host: str
    username: str
    password: str
    oauth: bool

    @property
    def auth_string(self) -> str:
        return f"user={self.username}\x01auth=Bearer {self.password}\x01\x01"


def _resolve(config: Config, on_refresh: RefreshHandler) -> _Account:
    sender = address(required(config, "email"))
    provider = config.get("provider") or "smtp"
    if provider in ("google", "microsoft"):
        smtp, imap = (
            ("smtp.gmail.com", "imap.gmail.com")
            if provider == "google"
            else ("smtp.office365.com", "outlook.office365.com")
        )
        # Neither a custom username nor a custom host may receive an OAuth token.
        return _Account(sender, smtp, 587, imap, sender, access_token(config, on_refresh), True)
    if provider != "smtp":
        raise ProviderError("Choose SMTP, Google Workspace or Microsoft 365.")
    smtp = hostname(required(config, "smtp_host"))
    port = str(config.get("smtp_port", 587))
    if port not in ("465", "587"):
        raise ProviderError("Choose TLS on port 465 or STARTTLS on port 587.")
    imap = hostname(required(config, "imap_host")) if config.get("imap_host") else ""
    if imap and str(config.get("imap_port", 993)) != "993":
        raise ProviderError("IMAP requires TLS on port 993.")
    username = required(config, "username", maxlen=320) if config.get("username") else sender
    password = required(config, "password")
    if not username.isascii() or not password.isascii():
        raise ProviderError("This server requires an ASCII login. Try an app password.")
    return _Account(sender, smtp, int(port), imap, username, password, False)


def _secure_socket(host: str, port: int, timeout: float) -> socket.socket:
    raw = _net.connect(host, port, timeout)
    try:
        return _net.tls().wrap_socket(raw, server_hostname=host)
    except BaseException:
        raw.close()
        raise


class _ReplyReader:
    """Bound the total bytes in multiline SMTP replies, including the greeting."""

    def __init__(self, sock: socket.socket):
        self.stream = sock.makefile("rb")
        self.remaining = 128 * 1024

    def readline(self, limit: int) -> bytes:
        line = self.stream.readline(limit)
        self.remaining -= len(line)
        if self.remaining < 0:
            raise smtplib.SMTPServerDisconnected("SMTP reply limit exceeded.")
        return line

    def close(self) -> None:
        self.stream.close()


class _SMTP(smtplib.SMTP):
    def _get_socket(self, host: str, port: int, timeout: float) -> socket.socket:
        if port == 465:
            return _secure_socket(host, port, timeout)
        return _net.connect(host, port, timeout)

    def getreply(self) -> tuple[int, bytes]:
        if self.file is None:
            self.file = _ReplyReader(self.sock)
        return super().getreply()


class _IMAP(imaplib.IMAP4_SSL):
    remaining = 12 * 1024 * 1024

    def _create_socket(self, timeout: float) -> socket.socket:
        return _secure_socket(self.host, self.port, timeout)

    def read(self, size: int) -> bytes:
        if size < 0 or size > IMAP_BYTES or size > self.remaining:
            raise ProviderError("The IMAP literal exceeded the safety limit.")
        self.remaining -= size
        return super().read(size)

    def readline(self) -> bytes:
        line = super().readline()
        self.remaining -= len(line)
        if self.remaining < 0:
            raise ProviderError("The IMAP response exceeded the safety limit.")
        return line

    def _log(self, line: bytes) -> None:
        # Discard imaplib's rolling debug history. It can include LOGIN credentials.
        pass


def _response_error(code: int, action: str) -> ProviderError:
    if 400 <= code < 500:
        return ProviderError(f"SMTP temporarily declined {action} ({code}).", retryable=True)
    if 500 <= code < 600:
        return ProviderError(
            f"SMTP declined {action} ({code}). Check the account, recipient and relay policy."
        )
    return ProviderError(
        "Unexpected SMTP response. Check the relay log before retrying.", uncertain=True
    )


@contextmanager
def _smtp(account: _Account) -> Iterator[_SMTP]:
    client = None
    try:
        client = _SMTP(
            account.smtp_host,
            account.smtp_port,
            timeout=_TIMEOUT,
            local_hostname=account.email.rsplit("@", 1)[1],
        )
        if account.smtp_port == 587:
            client.starttls(context=_net.tls())
        client.ehlo()
        if account.oauth:
            if "XOAUTH2" not in client.esmtp_features.get("auth", "").upper().split():
                raise ProviderError("Enable authenticated SMTP and OAuth for this mailbox.")
            client.auth(
                "XOAUTH2", lambda challenge=None: account.auth_string if challenge is None else ""
            )
        else:
            client.login(account.username, account.password)
        yield client
    except smtplib.SMTPAuthenticationError as error:
        raise ProviderError(
            f"SMTP authentication failed ({error.smtp_code}). Check permissions and credentials.",
            retryable=400 <= error.smtp_code < 500,
        ) from None
    except smtplib.SMTPNotSupportedError:
        raise ProviderError("The server must support encrypted, authenticated SMTP.") from None
    except smtplib.SMTPResponseException as error:
        raise _response_error(error.smtp_code, "the connection") from None
    except ssl.SSLError:
        raise ProviderError("SMTP TLS failed. Check the server hostname and certificate.") from None
    except smtplib.SMTPServerDisconnected:
        raise ProviderError("The SMTP connection closed before handoff.", retryable=True) from None
    except (smtplib.SMTPException, ValueError):
        raise ProviderError(
            "SMTP authentication or protocol error. Check the account settings."
        ) from None
    except OSError:
        raise ProviderError("Could not reach the SMTP server.", retryable=True) from None
    finally:
        if client is not None:
            # QUIT failure cannot turn an already accepted message into a retry.
            with suppress(OSError, ValueError):
                client.quit()
            with suppress(OSError):
                client.close()


@contextmanager
def imap(account: _Account) -> Iterator[_IMAP]:
    if not account.imap_host:
        raise ProviderError("Connect an IMAP inbox to sync replies.")
    client = None
    try:
        client = _IMAP(account.imap_host, 993, timeout=_TIMEOUT, ssl_context=_net.tls())
        if account.oauth:
            if "AUTH=XOAUTH2" not in client.capabilities:
                raise ProviderError("Enable IMAP and OAuth for this mailbox.")
            replies = iter((account.auth_string.encode("ascii"), b""))
            client.authenticate("XOAUTH2", lambda _: next(replies, None))
        else:
            # IMAP4.login quotes the password but passes the username through verbatim.
            client.login(client._quote(account.username), account.password)
        yield client
    except ssl.SSLError:
        raise ProviderError("IMAP TLS failed. Check the server hostname and certificate.") from None
    except (imaplib.IMAP4.abort, OSError):
        raise ProviderError("IMAP connection interrupted.", retryable=True) from None
    except (imaplib.IMAP4.error, ValueError, TypeError, IndexError):
        raise ProviderError(
            "IMAP login or protocol error. Check mailbox permissions and settings."
        ) from None
    finally:
        if client is not None:
            with suppress(OSError, imaplib.IMAP4.error, ProviderError, ValueError):
                client.logout()
            with suppress(OSError, AttributeError):
                client.shutdown()


def test_account(config: Config, *, on_refresh: RefreshHandler = None) -> dict[str, bool]:
    """Authenticate and inspect INBOX access without transmitting a message."""
    account = _resolve(config, on_refresh)
    with _smtp(account):
        pass
    if account.imap_host:
        with imap(account) as client:
            if client.select("INBOX", readonly=True)[0] != "OK":
                raise ProviderError("Mailbox login succeeded but INBOX is unavailable.")
    return {"smtp": True, "imap": bool(account.imap_host)}


def _unsubscribe(url: str) -> str:
    try:
        if (
            not isinstance(url, str)
            or not re.fullmatch(r"[!-~]{1,900}", url)
            or re.search(r'[<>"\\#]', url)
        ):
            raise ValueError
        link = urlsplit(url)
        if link.scheme != "https" or not link.hostname or link.username is not None or link.port == 0:
            raise ValueError
        hostname(link.hostname)
    except (ValueError, ProviderError):
        raise ProviderError(
            "Use a public HTTPS unsubscribe URL without credentials or fragments."
        ) from None
    return url


def _message(
    config: Config,
    to: str,
    subject: str,
    body: str,
    message_id: str | None,
    in_reply_to: str | None,
    unsubscribe_url: str | None,
) -> EmailMessage:
    email = address(required(config, "email"))
    name = required(config, "name", maxlen=160) if config.get("name") else ""
    domain = email.rsplit("@", 1)[1]
    if message_id is None:
        message_id = make_msgid(domain=domain)
    for value in (message_id, in_reply_to):
        if value is not None and (not isinstance(value, str) or not _ID.fullmatch(value)):
            raise ProviderError("Use an RFC message ID enclosed in angle brackets.")
    if not isinstance(body, str) or not body.strip() or len(body) > 100_000 or "\x00" in body:
        raise ProviderError("Enter a plain-text message under 100,000 characters.")
    # Prevent an opaque unsubscribe URL from being split into encoded words.
    msg = EmailMessage(policy=policy.SMTP.clone(max_line_length=998))
    msg["From"] = Address(display_name=name, addr_spec=email)
    msg["To"] = Address(addr_spec=address(to))
    msg["Date"] = formatdate(localtime=False, usegmt=True)
    msg["Message-ID"] = message_id
    msg["Subject"] = required({"subject": subject}, "subject", maxlen=300)
    if in_reply_to:
        msg["In-Reply-To"] = in_reply_to
        msg["References"] = in_reply_to
    if unsubscribe_url is not None:
        msg["List-Unsubscribe"] = f"<{_unsubscribe(unsubscribe_url)}>"
        msg["List-Unsubscribe-Post"] = "List-Unsubscribe=One-Click"
    msg.set_content(body, subtype="plain", charset="utf-8", cte="quoted-printable")
    return msg


def send_email(
    config: Config,
    to: str,
    subject: str,
    body: str,
    *,
    message_id: str | None = None,
    in_reply_to: str | None = None,
    unsubscribe_url: str | None = None,
    on_refresh: RefreshHandler = None,
) -> Data:
    """Submit one already-approved, footer-complete email. Accepted does not mean delivered."""
    recipient = address(to)
    try:
        message = _message(config, recipient, subject, body, message_id, in_reply_to, unsubscribe_url)
    except (TypeError, ValueError, IndexError):
        raise ProviderError("Check message headers and plain-text content.") from None
    account = _resolve(config, on_refresh)
    with _smtp(account) as client:
        try:
            refused = client.send_message(message, from_addr=account.email, to_addrs=[recipient])
            if refused:
                raise _response_error(refused[recipient][0], "the recipient")
        except smtplib.SMTPRecipientsRefused as error:
            code = error.recipients.get(recipient, (0,))[0]
            raise _response_error(code, "the recipient") from None
        except smtplib.SMTPResponseException as error:
            raise _response_error(error.smtp_code, "the message") from None
        except (OSError, ValueError):
            # A disconnect after DATA can happen after the relay accepted the email.
            raise ProviderError(
                "SMTP handoff uncertain. Check the relay log by Message-ID before taking action.",
                uncertain=True,
            ) from None
    return {"message_id": str(message["Message-ID"]), "accepted": True}

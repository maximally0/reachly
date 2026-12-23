"""Read-only IMAP pages and conservative MIME classification.

The caller must match a previously sent Message-ID and recipient before acting on
a bounce, reply or opt-out. Incoming headers alone are not trustworthy identity.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from email import policy
from email.errors import MessageError
from email.message import EmailMessage
from email.parser import BytesParser, Parser
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser

from ._net import Config, Data, ProviderError
from .mail import _ID, _IMAP, IMAP_BYTES, _resolve, address, imap
from .oauth import RefreshHandler

_UID = re.compile(rb"\bUID +(\d{1,10})(?!\d)", re.I)
_CUT = re.compile(
    r"^(?:\s*>|On .{0,500}wrote:|From:\s+.+|[-_]{3,}|--\s*$|Sent from my\b|Begin forwarded message:)",
    re.I | re.M,
)
_AUTO = re.compile(r"^(?:automatic reply|out of (?:the )?office|auto[- ]?reply|vacation reply)\b", re.I)
_STOP = re.compile(
    r"(?:^|[.!?,\n]\s*)(?:(?:please|kindly|can you|could you|would you|i want to|i'd like to)\s+)*"
    r"(?:unsubscribe(?!:\s*https?://)|opt[ -]?out|stop(?=[.!?,\n]|$)|be removed|"
    r"remove (?:me|us|my (?:email|address))|take (?:me|us) off|no more (?:mails?|emails?|messages?)|"
    r"(?:do not|don't|stop|refrain from)\s+(?:send(?:ing)?|email(?:ing)?|contact(?:ing)?|messag(?:e|ing)|reach(?:ing)? out))"
    r"\b",
    re.I,
)
_DSN_SUBJECT = re.compile(
    r"^(?:undeliverable|delivery status notification \(failure\)|mail delivery failed|returned mail|"
    r"undelivered mail returned to sender)(?=[\s:.-]|$)",
    re.I,
)


class _Text(HTMLParser):
    """Reduce HTML-only emails to text. No rendering, fetches or linked content."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.hidden = 0
        self.out: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"head", "script", "style", "template", "blockquote", "svg"}:
            self.hidden += 1
        if tag in {"p", "div", "br", "li", "tr", "hr"} and not self.hidden:
            self.out.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"head", "script", "style", "template", "blockquote", "svg"}:
            self.hidden = max(0, self.hidden - 1)

    def handle_data(self, data: str) -> None:
        if not self.hidden:
            self.out.append(data)


def _plain(msg: EmailMessage) -> str:
    part = msg.get_body(preferencelist=("plain", "html"))
    if not part:
        return ""
    try:
        body = part.get_content(errors="replace")
    except (LookupError, UnicodeError):
        body = (part.get_payload(decode=True) or b"").decode("utf-8", errors="replace")
    if part.get_content_type() == "text/html":
        parser = _Text()
        parser.feed(body)
        parser.close()
        body = "".join(parser.out)
    body = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u202a-\u202e\u2066-\u2069]", "", body)
    return re.sub(r"\n{3,}", "\n\n", body.replace("\r\n", "\n").replace("\r", "\n")).strip()[:16000]


def _mailbox(raw: str) -> str:
    try:
        return address(raw.strip(" \t<>")).lower()
    except ProviderError:
        return ""


def _date(msg: EmailMessage) -> str:
    try:
        stamp = parsedate_to_datetime(str(msg.get("Date", "")))
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=UTC)
        if stamp.year < 1970 or stamp > datetime.now(UTC) + timedelta(days=1):
            return ""
        return stamp.astimezone(UTC).isoformat()
    except (OverflowError, ValueError, TypeError, IndexError):
        return ""


def _header_id(msg: EmailMessage, key: str) -> str:
    found = _ID.search(str(msg.get(key, ""))[:2048])
    return found[0] if found else ""


def _delivery(msg: EmailMessage, sender: str, subject: str) -> tuple[str, list[str], bool]:
    """Extract a single failed recipient and the original message ID from a DSN."""
    failed: set[str] = set()
    original: list[str] = []
    report = msg.get_content_type() == "multipart/report"
    status_seen = False
    for part in msg.iter_parts():
        if part.get_content_type() == "message/delivery-status" and part.is_multipart():
            status_seen = True
            for block in part.get_payload()[:64]:
                original.append(_header_id(block, "Original-Message-ID"))
                action = str(block.get("Action", "")).strip().lower()
                status = str(block.get("Status", "")).strip()
                if action == "failed" or (not action and status.startswith("5.")):
                    raw = str(block.get("Original-Recipient") or block.get("Final-Recipient", ""))
                    email = _mailbox(raw.partition(";")[2])
                    if email:
                        failed.add(email)
        elif report and part.get_content_type() == "message/rfc822" and part.is_multipart():
            for message in part.get_payload()[:1]:
                original.append(_header_id(message, "Message-ID"))
        elif report and part.get_content_type() == "text/rfc822-headers":
            headers = Parser(policy=policy.default).parsestr(
                str(part.get_payload())[:8192], headersonly=True
            )
            original.append(_header_id(headers, "Message-ID"))
    if (
        not status_seen
        and sender.split("@")[0] in ("mailer-daemon", "postmaster")
        and _DSN_SUBJECT.match(subject)
    ):
        report = True
        recipient = _mailbox(str(msg.get("X-Failed-Recipients", "")))
        if recipient:
            failed.add(recipient)
    # Reachly sends to one recipient. Ambiguous reports are left for human review.
    return (
        next(iter(failed)) if len(failed) == 1 else "",
        [item for item in original if item],
        report or status_seen,
    )


def latest_reply(body: str) -> str:
    """Best-effort removal of quoted messages and signatures for classification and AI."""
    return _CUT.split(body[:5000], maxsplit=1)[0].strip()


def _classification(msg: EmailMessage, subject: str, body: str, failed: str, report: bool) -> str:
    if failed:
        return "bounce"
    if (
        report
        or str(msg.get("Auto-Submitted", "no")).lower().split(";")[0].strip() != "no"
        or "X-Autoreply" in msg
        or "X-Autorespond" in msg
        or _AUTO.match(subject)
    ):
        return "automatic"
    newest = latest_reply(body)
    title = re.sub(r"^(?:re:\s*)+", "", subject, flags=re.I)
    for part in (title, newest):
        if _STOP.search(part.replace("’", "'").strip(" \t\"'“”‘")):
            return "opt-out"
    return "reply"


def parse_message(raw: bytes, uid: str) -> Data:
    """Decode a bounded MIME snippet as text without returning attachments or raw headers."""
    if len(raw) > IMAP_BYTES:
        raise ProviderError("The inbox message exceeded the size limit.")
    headers = re.split(rb"\r?\n\r?\n", raw, maxsplit=1)[0]
    if len(headers) > 64 * 1024 or len(headers.splitlines()) > 1024:
        raise MessageError("Oversized mail header.")
    msg = BytesParser(policy=policy.default).parsebytes(raw)
    senders = msg.get_all("From", [])
    addresses = senders[0].addresses if len(senders) == 1 else ()
    email = _mailbox(addresses[0].addr_spec) if len(addresses) == 1 else ""
    subject = " ".join(str(msg.get("Subject", "")).split())[:500]
    body = _plain(msg)
    failed, original, report = _delivery(msg, email, subject)
    refs = _ID.findall(str(msg.get("References", ""))[:8192])
    references = list(dict.fromkeys(refs + original))[-32:]
    return {
        "uid": uid,
        "message_id": _header_id(msg, "Message-ID"),
        "in_reply_to": _header_id(msg, "In-Reply-To"),
        "references": references,
        "email": email,
        "subject": subject,
        "body": body,
        "date": _date(msg),
        "classification": _classification(msg, subject, body, failed, report),
        "bounced_email": failed,
    }


def _ids(client: _IMAP, count: int, last: int | None, limit: int) -> list[int]:
    if count == 0:
        return []
    if last is None:
        # First sync reads the newest page only, without scanning historical mail.
        start = max(1, count - limit + 1)
        status, rows = client.fetch(f"{start}:{count}", "(UID)")
        if status != "OK":
            raise ProviderError("Could not read the inbox index.", retryable=True)
        found = [int(m[1]) for row in rows if isinstance(row, bytes) and (m := _UID.search(row))]
    else:
        status, rows = client.uid("SEARCH", None, f"UID {last + 1}:*")
        if status != "OK":
            raise ProviderError("Could not check for new mail.", retryable=True)
        # A reversed range from last+1 to * may return the previous highest UID.
        found = [
            int(uid)
            for row in rows
            if isinstance(row, bytes)
            for uid in row.split()
            if uid.isdigit() and len(uid) <= 10 and int(uid) > last
        ]
    return sorted({uid for uid in found if 0 < uid <= 4294967295})[:limit]


def _read(client: _IMAP, ids: list[int]) -> dict[int, bytes]:
    if not ids:
        return {}
    sequence = ",".join(str(uid) for uid in ids)
    status, parts = client.uid("FETCH", sequence, f"(UID BODY.PEEK[]<0.{IMAP_BYTES}>)")
    if status != "OK":
        raise ProviderError("Could not read this inbox page.", retryable=True)
    messages: dict[int, bytes] = {}
    for index, item in enumerate(parts):
        if not isinstance(item, tuple):
            continue
        header, literal = item
        # IMAP allows UID before or after the requested body literal.
        trailer = parts[index + 1] if index + 1 < len(parts) else None
        tag = _UID.search(header)
        if not tag and isinstance(trailer, bytes):
            tag = _UID.search(trailer)
        if not tag or int(tag[1]) not in ids or not isinstance(literal, bytes):
            raise ProviderError("The server returned an invalid IMAP page.")
        messages[int(tag[1])] = literal
    # Never commit a cursor past a missing message. A fresh SEARCH can reconcile expunges.
    if set(messages) != set(ids):
        raise ProviderError("The inbox changed during sync. Try again.", retryable=True)
    return messages


def fetch_inbox(
    config: Config, cursor: str = "", limit: int = 30, *, on_refresh: RefreshHandler = None
) -> Data:
    """Return one UID page. Commit cursor only in the transaction storing matched replies."""
    if type(limit) is not int or not 1 <= limit <= 30:
        raise ProviderError("Choose an inbox page size from 1 to 30.")
    if not isinstance(cursor, str) or (cursor and not re.fullmatch(r"\d{1,10}:\d{1,10}", cursor)):
        raise ProviderError("Invalid inbox cursor.")
    account = _resolve(config, on_refresh)
    with imap(account) as client:
        status, rows = client.select("INBOX", readonly=True)
        if status != "OK":
            raise ProviderError("The inbox could not be opened in read-only mode.")
        count = int(rows[0])
        validity = client.response("UIDVALIDITY")[1][0]
        if not isinstance(validity, bytes) or not re.fullmatch(rb"\d{1,10}", validity):
            raise ProviderError("The IMAP server did not provide a mailbox UIDVALIDITY.")
        epoch = validity.decode("ascii")
        scope, _, value = cursor.partition(":")
        last = int(value) if scope == epoch else None
        pending = _ids(client, count, last, limit + (last is not None))
        ids = pending[:limit]
        raw = _read(client, ids)
    messages = []
    skipped = 0
    for uid in ids:
        try:
            messages.append(parse_message(raw[uid], f"{epoch}:{uid}"))
        except (
            MessageError,
            LookupError,
            ValueError,
            TypeError,
            AttributeError,
            RecursionError,
            OverflowError,
            AssertionError,
        ):
            # A broken MIME item must not permanently block later replies.
            skipped += 1
    return {
        "cursor": f"{epoch}:{max(ids, default=last or 0)}",
        "messages": messages,
        "skipped": skipped,
        "has_more": len(pending) > limit,
    }

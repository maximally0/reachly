"""MIME behavior, reply classification, and bounded parsing of untrusted messages."""

from email import policy
from email.errors import MessageError
from email.message import EmailMessage

import pytest

from engine import providers
from engine.providers import incoming, mail, writing


def _parse(body, subject="Re: Your case review", extra=""):
    return incoming.parse_message(
        (
            "From: Counsel <Counsel@Firm.example>\r\n"
            f"Subject: {subject}\r\n"
            f"{extra}"
            "Content-Type: text/plain; charset=utf-8\r\n"
            "\r\n" + body
        ).encode(),
        "121:9",
    )


@pytest.mark.parametrize(
    "body",
    [
        "unsubscribe",
        "Please unsubscribe me immediately.",
        "Kindly remove me from the list.",
        "Thanks, can you please take us off your list?",
        "STOP",
        "Do not email me again.",
        "Please don't send more updates.",
        "I’d like to opt out of these newsletters.",
        "I want to be removed.",
        "Hello,\nPlease stop contacting me",
        "No more messages.",
        "Please remove my email.",
    ],
)
def test_explicit_opt_outs(body):
    data = _parse(body)
    assert data["classification"] == "opt-out"
    assert data["email"] == "counsel@firm.example"


@pytest.mark.parametrize(
    "body",
    [
        "How does it work?",
        "Do not unsubscribe me.",
        "Sounds good.\n\nOn Monday, Ari wrote:\nUnsubscribe",
        "Yes, please.\n\n> Unsubscribe",
        "We need an unsubscribe page.",
        "Stop by on Monday.",
        "I'd like more information.\n-----Original Message-----\nStop all emails",
        "Interested.\nUnsubscribe: https://workspace.example/unsubscribe/opaque",
    ],
)
def test_quoted_messages_and_ordinary_replies(body):
    assert _parse(body)["classification"] == "reply"


def test_automatic_and_subject_opt_outs():
    assert _parse("Hi", "Re: Unsubscribe")["classification"] == "opt-out"
    assert _parse("Unsubscribe", "Automatic reply: Your request")["classification"] == "automatic"
    assert _parse("Stop", extra="Auto-Submitted: auto-replied\r\n")["classification"] == "automatic"
    assert _parse("Hello", extra="From: second@example.org\r\n")["email"] == ""


def _dsn(action="failed", status="5.1.1", attached_type="message/rfc822", extra=""):
    content = (
        "From: Mailer-Daemon <mailer-daemon@firm.example>\r\n"
        "To: Ari <ari@workspace.example>\r\n"
        "Subject: Delivery Status Notification (Failure)\r\n"
        "Auto-Submitted: auto-generated\r\n"
        "MIME-Version: 1.0\r\n"
        "Content-Type: multipart/report; report-type=delivery-status; boundary=report\r\n\r\n"
        "--report\r\n"
        "Content-Type: text/plain; charset=UTF-8\r\n\r\n"
        "Delivery report for your message\r\n\r\n"
        "--report\r\n"
        "Content-Type: message/delivery-status\r\n\r\n"
        "Reporting-MTA: dns; mail.firm.example\r\n\r\n"
        "Final-Recipient: rfc822; Counsel@Firm.example\r\n"
        f"Action: {action}\r\n"
        f"Status: {status}\r\n"
        f"{extra}\r\n"
        "--report\r\n"
        f"Content-Type: {attached_type}\r\n\r\n"
        "Message-ID: <tracking@workspace.example>\r\n"
        "Subject: Original message\r\n\r\n"
        "Private original body\r\n"
        "--report--\r\n"
    ).encode()
    return incoming.parse_message(content, "5:4")


@pytest.mark.parametrize("kind", ["message/rfc822", "text/rfc822-headers"])
def test_hard_bounce_links_original_message_without_forwarding_content(kind):
    data = _dsn(attached_type=kind)
    assert data["classification"] == "bounce"
    assert data["bounced_email"] == "counsel@firm.example"
    assert data["references"] == ["<tracking@workspace.example>"]
    assert data["body"] == "Delivery report for your message"
    assert "Private original body" not in str(data)


def test_delayed_and_multi_recipient_dsn_require_review():
    for message in (
        _dsn(action="delayed", status="4.2.0"),
        _dsn(action="delivered", status="2.0.0"),
        _dsn(
            extra="\r\nFinal-Recipient: rfc822; someone@firm.example\r\nAction: failed\r\nStatus: 5.1.1\r\n"
        ),
    ):
        assert message["classification"] == "automatic" and not message["bounced_email"]


def test_fallback_bounce_needs_a_mailer_and_failure_subject():
    header = (
        "From: postmaster@workspace.example\r\n"
        "X-Failed-Recipients: Counsel@Firm.example\r\n"
        "Subject: Delivery Status Notification (Failure)\r\n\r\n"
        "A delivery attempt failed"
    )
    assert incoming.parse_message(header.encode(), "5:6")["classification"] == "bounce"
    ordinary = header.replace("postmaster", "contact").encode()
    assert incoming.parse_message(ordinary, "5:7")["classification"] == "reply"


def test_html_without_active_content_or_quoted_replies():
    msg = EmailMessage()
    msg["From"] = "counsel@firm.example"
    msg["Subject"] = "Résumé"
    msg.set_content(
        "<html><head><style>hidden</style></head><body><div>Yes, please.</div>"
        '<script>pay()</script><img src="https://tracking.example/">'
        "<blockquote>unsubscribe</blockquote></body></html>",
        subtype="html",
    )
    msg.add_attachment(b"ignored", maintype="application", subtype="octet-stream", filename="hidden.bin")
    result = incoming.parse_message(msg.as_bytes(policy=policy.SMTP), "7:3")
    assert result["classification"] == "reply"
    assert result["subject"] == "Résumé" and result["body"] == "Yes, please."
    assert "tracking.example" not in str(result) and "hidden.bin" not in str(result)


def test_model_context_strips_quoted_history_and_links():
    result = writing._context(
        {
            "name": "Firm Partners",
            "description": "Write to hidden@firm.example for more details.",
            "source": "https://internal@firm.example/private/path?id=secret",
        },
        "Happy to discuss https://workspace.example/unsubscribe/opaque\n\nOn Tue, Ari wrote:\nPrivate history",
    )
    assert result["incoming_reply"] == "Happy to discuss [link]"
    assert result["source"] == "firm.example"
    assert "hidden" not in str(result)
    with pytest.raises(providers.ProviderError):
        writing._context({"name": "Firm"}, "> only quoted data")


def test_inbox_bounds():
    with pytest.raises(providers.ProviderError):
        incoming.parse_message(b"A" * (mail.IMAP_BYTES + 1), "2:3")
    with pytest.raises(MessageError):
        incoming.parse_message(b"From: " + b"A" * (70 * 1024) + b"\n\ntext", "2:3")
    with pytest.raises(providers.ProviderError, match="cursor"):
        providers.fetch_inbox({}, "1:5\r\nLOGIN")
    with pytest.raises(providers.ProviderError, match="page"):
        providers.fetch_inbox({}, "", 999)

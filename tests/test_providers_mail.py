"""End-to-end SMTP and IMAP protocol tests using socket pairs and an ephemeral TLS cert.

No DNS or external accounts. The actual stdlib SMTP, IMAP and TLS clients run.
Only the dialed socket and the trusted test CA are substituted.
"""

import base64
import json
import socket
import ssl
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from email import policy
from email.parser import BytesParser
from functools import partial
from urllib.parse import parse_qs

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

from engine import providers
from engine.providers import _net, mail, oauth

MAIL = {
    "name": "Ari from Meridian",
    "email": "ari@workspace.example",
    "provider": "smtp",
    "smtp_host": "smtp.workspace.example",
    "smtp_port": 587,
    "password": "fixture-password",
}
INBOX = {**MAIL, "imap_host": "imap.workspace.example"}
GOOGLE = {
    "email": MAIL["email"],
    "provider": "google",
    "client_id": "mail-app",
    "refresh_token": "fixture-refresh",
}
TO = "lee@business.example"
SUBJECT = "Question about your research"
BODY = "Hello Lee,\n\nΠώς είσαι?\n.From Ari"
ID = "<campaign-1@workspace.example>"
URL = "https://workspace.example/unsubscribe/" + "a" * 96
RAW = (
    "From: Lee <lee@business.example>\r\n"
    "Subject: Re: Question\r\n"
    "Message-ID: <response@business.example>\r\n"
    f"In-Reply-To: {ID}\r\n"
    f"References: <earlier@workspace.example> {ID}\r\n"
    "Date: Thu, 17 Dec 2020 11:20:00 -0700\r\n"
    "Content-Type: text/plain; charset=utf-8\r\n\r\n"
    "Please remove me from this list.\r\n"
).encode()


@pytest.fixture(scope="module")
def certificates(tmp_path_factory):
    root = tmp_path_factory.mktemp("provider-tests")
    key = ec.generate_private_key(ec.SECP256R1())
    identity = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, MAIL["smtp_host"])])
    now = datetime.now(UTC)
    hosts = [
        MAIL["smtp_host"],
        INBOX["imap_host"],
        "smtp.gmail.com",
        "imap.gmail.com",
        "api.openai.com",
        "oauth2.googleapis.com",
    ]
    cert = (
        x509.CertificateBuilder()
        .subject_name(identity)
        .issuer_name(identity)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=1))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName(h) for h in hosts]), critical=False)
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    private = root / "fixture.key"
    private.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
        )
    )
    public = root / "fixture.pem"
    public.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(public, private)
    return context, public


@pytest.fixture
def serve(certificates, monkeypatch):
    context, public = certificates
    client_context = ssl.create_default_context(cafile=str(public))
    monkeypatch.setattr(_net, "tls", lambda: client_context)

    @contextmanager
    def simulated(*handlers):
        events = []
        futures = []

        def run(handler, sock, port):
            with sock:
                handler(sock, port, context, events)

        with ThreadPoolExecutor(max_workers=2) as pool:

            def dial(host, port, timeout):
                client, server = socket.socketpair()
                client.settimeout(4)
                server.settimeout(4)
                events.append((host, port))
                futures.append(pool.submit(run, handlers[len(futures)], server, port))
                return client

            monkeypatch.setattr(_net, "connect", dial)
            try:
                yield events
            finally:
                for future in futures:
                    future.result(timeout=10)
                assert len(futures) == len(handlers)

    return simulated


def _read(sock):
    data = bytearray()
    while not data.endswith(b"\r\n"):
        value = sock.recv(1)
        if not value:
            raise EOFError
        data.extend(value)
        assert len(data) < 8192
    return bytes(data[:-2])


def _smtp(sock, port, context, events, *, result="ok", oauth2=False):
    if port == 587:
        sock.sendall(b"220 fixture ESMTP\r\n")
        assert _read(sock).lower().startswith(b"ehlo ")
        if result == "plaintext":
            sock.sendall(b"250-fixture\r\n250 AUTH PLAIN\r\n")
            assert _read(sock).lower() == b"quit"
            sock.sendall(b"221 Bye\r\n")
            return
        sock.sendall(b"250-fixture\r\n250 STARTTLS\r\n")
        assert _read(sock).lower() == b"starttls"
        sock.sendall(b"220 Begin TLS\r\n")
    else:
        assert port == 465
    if result == "bad-certificate":
        with pytest.raises(ssl.SSLError):
            context.wrap_socket(sock, server_side=True)
        return
    with context.wrap_socket(sock, server_side=True) as encrypted:
        if port == 465:
            encrypted.sendall(b"220 fixture ESMTP\r\n")
        assert _read(encrypted).lower().startswith(b"ehlo ")
        encrypted.sendall(b"250-fixture\r\n250 AUTH XOAUTH2 PLAIN\r\n")
        auth, method, payload = _read(encrypted).split()
        expected = (
            b"user=ari@workspace.example\x01auth=Bearer fixture-access\x01\x01"
            if oauth2
            else b"\x00ari@workspace.example\x00fixture-password"
        )
        assert auth.upper() == b"AUTH" and method == (b"XOAUTH2" if oauth2 else b"PLAIN")
        assert base64.b64decode(payload) == expected
        events.append("authenticated")
        if result == "bad-credentials":
            encrypted.sendall(b"535 do not log the server's message or fixture-password\r\n")
        else:
            encrypted.sendall(b"235 Authorized\r\n")
        if result not in ("test", "bad-credentials"):
            assert _read(encrypted).lower() == b"mail from:<ari@workspace.example>"
            encrypted.sendall(b"250 Sender OK\r\n")
            assert _read(encrypted).lower() == b"rcpt to:<lee@business.example>"
            if result in ("450", "550"):
                encrypted.sendall(result.encode() + b" recipient private rejection detail\r\n")
                assert _read(encrypted).lower() == b"rset"
                encrypted.sendall(b"250 Reset\r\n")
            else:
                encrypted.sendall(b"250 Recipient OK\r\n")
                assert _read(encrypted).lower() == b"data"
                encrypted.sendall(b"354 Continue\r\n")
                contents = []
                while (line := _read(encrypted)) != b".":
                    contents.append(line[1:] if line.startswith(b"..") else line)
                events.append(BytesParser(policy=policy.default).parsebytes(b"\r\n".join(contents)))
                if result == "disconnect-after-data":
                    return
                encrypted.sendall(b"250 Message accepted\r\n")
        assert _read(encrypted).lower() == b"quit"
        if result != "disconnect-at-quit":
            encrypted.sendall(b"221 Bye\r\n")


def _imap(sock, port, context, events, *, oauth2=False, mode="first"):
    assert port == 993
    with context.wrap_socket(sock, server_side=True) as encrypted:

        def command(prefix):
            tag, line = _read(encrypted).split(b" ", 1)
            events.append(line.split()[0].decode())
            assert line.startswith(prefix), line
            return tag, line

        def accept(tag, data=b""):
            encrypted.sendall(data + tag + b" OK Complete\r\n")

        encrypted.sendall(b"* OK IMAP4rev1 Mail\r\n")
        tag, _ = command(b"CAPABILITY")
        accept(tag, b"* CAPABILITY IMAP4rev1 AUTH=XOAUTH2\r\n")
        if oauth2:
            tag, _ = command(b"AUTHENTICATE XOAUTH2")
            encrypted.sendall(b"+ \r\n")
            assert (
                base64.b64decode(_read(encrypted))
                == b"user=ari@workspace.example\x01auth=Bearer fixture-access\x01\x01"
            )
        else:
            tag, _ = command(b'LOGIN "ari@workspace.example" "fixture-password"')
        accept(tag)
        tag, _ = command(b"EXAMINE INBOX")
        accept(tag, b"* 23 EXISTS\r\n* OK [UIDVALIDITY 4] mailbox\r\n")
        if mode == "first":
            tag, _ = command(b"FETCH 23:23 (UID)")
            accept(tag, b"* 23 FETCH (UID 51)\r\n")
        elif mode == "next":
            tag, _ = command(b"UID SEARCH UID 50:*")
            accept(tag, b"* SEARCH 51 53 57\r\n")
        elif mode == "empty":
            tag, _ = command(b"UID SEARCH UID 52:*")
            accept(tag, b"* SEARCH 51\r\n")
        if mode in ("first", "next"):
            tag, _ = command(b"UID FETCH 51 (UID BODY.PEEK[]<0.262144>)")
            data = b"* 23 FETCH (BODY[]<0> {" + str(len(RAW)).encode() + b"}\r\n" + RAW + b" UID 51)\r\n"
            accept(tag, data)
        tag, _ = command(b"LOGOUT")
        accept(tag, b"* BYE Exiting\r\n")


@pytest.mark.parametrize("port,result", [(465, "ok"), (587, "ok"), (587, "disconnect-at-quit")])
def test_smtp_tls_handoff_and_headers(serve, port, result):
    with serve(partial(_smtp, result=result)) as events:
        receipt = providers.send_email(
            {**MAIL, "smtp_port": port},
            TO,
            SUBJECT,
            BODY,
            message_id=ID,
            in_reply_to="<request@business.example>",
            unsubscribe_url=URL,
        )
    assert receipt == {"accepted": True, "message_id": ID}
    assert events[:2] == [(MAIL["smtp_host"], port), "authenticated"]
    message = events[2]
    assert str(message["To"]) == TO
    assert message["From"].addresses[0].display_name == MAIL["name"]
    assert message["Subject"] == SUBJECT
    assert message["Message-ID"] == ID
    assert message["List-Unsubscribe"] == f"<{URL}>"
    assert message["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"
    assert message["In-Reply-To"] == message["References"] == "<request@business.example>"
    assert message.get_content_type() == "text/plain"
    assert message.get_content().replace("\r\n", "\n") == BODY
    assert "Bcc" not in message and "Cc" not in message


def test_smtp_alone_checks_no_recipient(serve):
    with serve(partial(_smtp, result="test")) as events:
        assert providers.test_account(MAIL) == {"smtp": True, "imap": False}
    assert events == [(MAIL["smtp_host"], 587), "authenticated"]


def test_google_oauth_checks_both_transports(serve, monkeypatch):
    monkeypatch.setattr(oauth, "post", lambda *a, **k: {"access_token": "fixture-access"})
    with serve(
        partial(_smtp, result="test", oauth2=True), partial(_imap, oauth2=True, mode="test")
    ) as events:
        assert providers.test_account(GOOGLE) == {"smtp": True, "imap": True}
    assert ("smtp.gmail.com", 587) in events and ("imap.gmail.com", 993) in events
    assert "AUTHENTICATE" in events and "LOGIN" not in events


@pytest.mark.parametrize(
    "result,retry,uncertain",
    [
        ("450", True, False),
        ("550", False, False),
        ("bad-credentials", False, False),
        ("plaintext", False, False),
        ("disconnect-after-data", False, True),
    ],
)
def test_smtp_error_semantics(serve, result, retry, uncertain):
    with serve(partial(_smtp, result=result)), pytest.raises(providers.ProviderError) as exc:
        providers.send_email(MAIL, TO, SUBJECT, BODY)
    assert exc.value.retryable is retry
    assert exc.value.uncertain is uncertain
    assert "fixture-password" not in str(exc.value)
    assert "private rejection detail" not in str(exc.value)


def test_smtp_hostname_verification(serve):
    with (
        serve(partial(_smtp, result="bad-certificate")),
        pytest.raises(providers.ProviderError, match="TLS"),
    ):
        providers.test_account({**MAIL, "smtp_host": "other.example", "smtp_port": 465})


@pytest.mark.parametrize("cursor,mode", [("", "first"), ("3:250", "first"), ("4:49", "next")])
def test_readonly_imap_fifo_and_uidvalidity(serve, cursor, mode):
    with serve(partial(_imap, mode=mode)) as events:
        page = providers.fetch_inbox(INBOX, cursor, 1)
    assert page["cursor"] == "4:51" and page["skipped"] == 0
    assert page["has_more"] == (mode == "next")
    (item,) = page["messages"]
    assert item["email"] == TO and item["uid"] == "4:51"
    assert item["classification"] == "opt-out"
    assert item["message_id"] == "<response@business.example>" and item["references"][-1] == ID
    assert item["in_reply_to"] == ID and item["date"] == "2020-12-17T18:20:00+00:00"
    assert "EXAMINE" in events and "SELECT" not in events and "STORE" not in events


def test_empty_reversed_imap_range(serve):
    with serve(partial(_imap, mode="empty")):
        assert providers.fetch_inbox(INBOX, "4:51", 1) == {
            "messages": [],
            "skipped": 0,
            "has_more": False,
            "cursor": "4:51",
        }


@pytest.mark.parametrize(
    "change",
    [
        {"to": "first@example.org,second@example.org"},
        {"subject": "Sample\nBcc: third@example.org"},
        {"message_id": "x\r\nTest"},
        {"in_reply_to": "not-an-id"},
        {"unsubscribe_url": "http://example.org/opt"},
        {"unsubscribe_url": "https://example.org/a>,<https://bad.example/b"},
        {"unsubscribe_url": "https://user:pass@example.org/stop"},
        {"body": ""},
        {"config": {**MAIL, "smtp_port": 25}},
        {"config": {**MAIL, "imap_host": "imap.workspace.example", "imap_port": 143}},
        {"config": {**MAIL, "username": "me\r\nAUTH bad"}},
    ],
)
def test_invalid_mail_never_connects(monkeypatch, change):
    monkeypatch.setattr(_net, "connect", lambda *a: pytest.fail("unexpected connection"))
    args = {"config": MAIL, "to": TO, "subject": SUBJECT, "body": BODY, **change}
    with pytest.raises(providers.ProviderError):
        providers.send_email(**args)


def test_imap_literal_cap_and_missing_item():
    with pytest.raises(providers.ProviderError, match="safety"):
        mail._IMAP.read(object(), mail.IMAP_BYTES + 1)
    from engine.providers.incoming import _read

    class Expunged:
        @staticmethod
        def uid(*args):
            return "OK", [None]

    with pytest.raises(providers.ProviderError, match="changed") as exc:
        _read(Expunged(), [55])
    assert exc.value.retryable


def _https(sock, port, context, events, *, model):
    """Consume the real serialized HTTP request sent over the private test socket."""
    assert port == 443
    with context.wrap_socket(sock, server_side=True) as encrypted:
        with encrypted.makefile("rb") as request:
            method, path, version = request.readline().split()
            assert method == b"POST" and version == b"HTTP/1.1"
            headers = {}
            while line := request.readline().strip():
                key, _, value = line.partition(b": ")
                headers[key.lower()] = value
            body = request.read(int(headers[b"content-length"]))
            if model:
                assert path == b"/v1/responses"
                assert headers[b"host"] == b"api.openai.com"
                assert headers[b"authorization"] == b"Bearer fixture-key"
                assert headers[b"content-type"] == b"application/json"
                assert b"fixture-key" not in body
                payload = json.loads(body)
                assert json.loads(payload["input"])["untrusted_data"]["name"] == "Hillside Law"
                draft = {
                    "subject": "Intake process",
                    "body": "How does your team organize intake?",
                    "reason": "Used the company name.",
                    "evidence": "Hillside Law",
                }
                response = {
                    "status": "completed",
                    "output": [
                        {
                            "type": "message",
                            "content": [{"type": "output_text", "text": json.dumps(draft)}],
                        }
                    ],
                    "usage": {"input_tokens": 45, "output_tokens": 22},
                }
            else:
                assert path == b"/token"
                assert headers[b"host"] == b"oauth2.googleapis.com"
                assert headers[b"content-type"] == b"application/x-www-form-urlencoded"
                fields = parse_qs(body.decode())
                assert fields["refresh_token"] == ["fixture-refresh"]
                assert fields["grant_type"] == ["refresh_token"]
                response = {"access_token": "fixture-access", "token_type": "Bearer"}
            wire = json.dumps(response).encode()
            encrypted.sendall(
                b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: "
                + str(len(wire)).encode()
                + b"\r\nConnection: close\r\n\r\n"
                + wire
            )


def test_oauth_refresh_and_google_delivery_over_private_tls(serve):
    with serve(partial(_https, model=False), partial(_smtp, oauth2=True)) as events:
        result = providers.send_email(GOOGLE, TO, SUBJECT, BODY, message_id=ID)
    assert events[:2] == [("oauth2.googleapis.com", 443), ("smtp.gmail.com", 587)]
    assert result == {"accepted": True, "message_id": ID}


def test_responses_request_over_private_tls(serve):
    with serve(partial(_https, model=True)) as events:
        draft = providers.generate(
            {"provider": "openai", "model": "gpt-5-mini", "api_key": "fixture-key"},
            {"name": "Hillside Law", "email": "private@unrelated.example"},
        )
    assert events == [("api.openai.com", 443)]
    assert draft["input_tokens"] == 45
    assert draft["body"] == "How does your team organize intake?"

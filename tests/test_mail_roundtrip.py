"""Exercise the owner, worker and actual TLS mail clients against a local scripted peer."""

import base64
import secrets
import socket
import ssl
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import dns.resolver
import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID
from fastapi.testclient import TestClient

from engine import store, worker
from engine.app import app
from engine.providers import _net

ORIGIN = "http://127.0.0.1:7788"
SMTP, IMAP = "smtp.workspace.example", "imap.workspace.example"
OWNER, RECIPIENT = "ari@workspace.example", "lee@business.example.org"
# A synthetic answer for the provider's public-address policy. It never reaches the OS.
DNS_ANSWER = "93.184.216.34"


def _certificates(path: Path):
    authority = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "ca.workspace.example")])
    ca_key = ec.generate_private_key(ec.SECP256R1())
    now = datetime.now(UTC)

    def issue(key, subject, root):
        builder = (
            x509.CertificateBuilder()
            .subject_name(subject)
            .issuer_name(authority)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=1))
            .not_valid_after(now + timedelta(minutes=10))
            .add_extension(
                x509.BasicConstraints(ca=root, path_length=0 if root else None), critical=True
            )
            .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
            .add_extension(
                x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()), critical=False
            )
            .add_extension(
                x509.KeyUsage(
                    digital_signature=not root,
                    content_commitment=False,
                    key_encipherment=False,
                    data_encipherment=False,
                    key_agreement=False,
                    key_cert_sign=root,
                    crl_sign=root,
                    encipher_only=False,
                    decipher_only=False,
                ),
                critical=True,
            )
        )
        if not root:
            names = x509.SubjectAlternativeName([x509.DNSName(SMTP), x509.DNSName(IMAP)])
            builder = builder.add_extension(names, critical=False)
        return builder.sign(ca_key, hashes.SHA256()).public_bytes(serialization.Encoding.PEM)

    key = ec.generate_private_key(ec.SECP256R1())
    cert = issue(key, x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, SMTP)]), False)
    bundle = path / "mail.pem"
    bundle.write_bytes(
        cert
        + key.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
        )
    )
    server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server.load_cert_chain(bundle)
    bundle.unlink()
    client = _net.tls()
    assert client.check_hostname and client.verify_mode == ssl.CERT_REQUIRED
    return server, client, issue(ca_key, authority, True).decode("ascii")


def _smtp(read, send, box):
    send(b"220 fixture ESMTP")
    assert read().lower() == b"ehlo workspace.example"
    send(b"250-fixture\r\n250 AUTH PLAIN")
    credential = base64.b64encode(f"\0{OWNER}\0{box.password}".encode())
    assert read() == b"AUTH PLAIN " + credential
    send(b"235 OK")
    command = read().lower()
    if command != b"quit":
        assert command == f"mail from:<{OWNER}>".encode()
        send(b"250 OK")
        recipient = OWNER if not box.messages else RECIPIENT
        assert read().lower() == f"rcpt to:<{recipient}>".encode()
        send(b"250 OK")
        assert read().lower() == b"data"
        send(b"354 Begin")
        body = []
        while (line := read()) != b".":
            body.append(line[1:] if line.startswith(b"..") else line)
        message = BytesParser(policy=policy.default).parsebytes(b"\r\n".join(body))
        assert message["To"] == recipient and message["From"].addresses[0].addr_spec == OWNER
        box.messages.append(message)
        send(b"250 Accepted")
        assert read().lower() == b"quit"
    send(b"221 Bye")


def _imap(read, send, box):
    def expect(command, data=b""):
        tag, line = read().split(b" ", 1)
        assert line == command
        send(data + tag + b" OK Complete")

    send(b"* OK IMAP4rev1")
    expect(b"CAPABILITY", b"* CAPABILITY IMAP4rev1\r\n")
    expect(f'LOGIN "{OWNER}" "{box.password}"'.encode())
    count = int(bool(box.reply))
    expect(b"EXAMINE INBOX", f"* {count} EXISTS\r\n* OK [UIDVALIDITY 7] Inbox\r\n".encode())
    if box.fetched:
        # A reversed UID range can yield the previous high-water mark.
        expect(b"UID SEARCH UID 42:*", b"* SEARCH 41\r\n")
    elif box.reply:
        expect(b"FETCH 1:1 (UID)", b"* 1 FETCH (UID 41)\r\n")
        literal = b"* 1 FETCH (UID 41 BODY[]<0> {" + str(len(box.reply)).encode() + b"}\r\n"
        expect(b"UID FETCH 41 (UID BODY.PEEK[]<0.262144>)", literal + box.reply + b")\r\n")
        box.fetched = True
    expect(b"LOGOUT", b"* BYE Closing\r\n")


@pytest.fixture
def local_mail(tmp_path, monkeypatch):
    box = SimpleNamespace(
        password=secrets.token_urlsafe(20),
        now=store.now(),
        messages=[],
        reply=b"",
        fetched=False,
        sni=[],
    )
    for name in ("REACHLY_KEY", "REACHLY_SETUP_CODE", "REACHLY_POSTGRES"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("REACHLY_ORIGIN", ORIGIN)
    monkeypatch.setenv("REACHLY_WORKER", "separate")
    monkeypatch.setattr(store, "time", SimpleNamespace(time=lambda: box.now))

    def mx(name, kind, **kwargs):
        assert (name, kind) == ("business.example.org", "MX")
        return [SimpleNamespace(exchange="mx.business.example.org.")]

    def resolve(host, port, **kwargs):
        assert (host, port) in {(SMTP, 465), (IMAP, 993)}
        return [(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", (DNS_ANSWER, port))]

    with (
        TemporaryDirectory(dir=tmp_path) as root,
        socket.socket() as listener,
        ThreadPoolExecutor(1) as pool,
    ):
        monkeypatch.setenv("REACHLY_DATA", root)
        server, client, issuer = _certificates(Path(root))
        box.trust_ca = lambda: client.load_verify_locations(cadata=issuer)
        server.set_servername_callback(lambda sock, name, ctx: box.sni.append(name))
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(4)
        connect = socket.socket.connect
        sessions = []

        def session(peer, protocol, first):
            peer.settimeout(4)
            if first:
                # The worker must reject this chain until the test CA is trusted.
                with peer, pytest.raises(ssl.SSLError):
                    server.wrap_socket(peer, server_side=True)
                return
            with (
                peer,
                server.wrap_socket(peer, server_side=True) as stream,
                stream.makefile("rb") as reader,
            ):
                assert stream.version() in {"TLSv1.2", "TLSv1.3"}

                def read():
                    line = reader.readline(16384)
                    assert line.endswith(b"\r\n")
                    return line[:-2]

                protocol(read, lambda data: stream.sendall(data + b"\r\n"), box)

        def route(sock, target):
            # Reachly has already checked the host and every DNS answer. Only this
            # exact pair of addresses can reach the fixture's ephemeral loopback port.
            assert target in {(DNS_ANSWER, 465), (DNS_ANSWER, 993)}
            connect(sock, listener.getsockname())
            peer, address = listener.accept()
            assert address == sock.getsockname()
            protocol = _smtp if target[1] == 465 else _imap
            sessions.append(pool.submit(session, peer, protocol, not sessions))

        with (
            TestClient(app, base_url=ORIGIN, headers={"X-Reachly": "1"}) as api,
            monkeypatch.context() as patch,
        ):
            patch.setattr(socket, "getaddrinfo", resolve)
            patch.setattr(socket.socket, "connect", route)
            patch.setattr(dns.resolver, "resolve", mx)
            patch.setattr(_net, "tls", lambda: client)
            try:
                yield api, box
            finally:
                for future in sessions:
                    future.result(timeout=6)


def _run(api, action, expected="done"):
    job = worker.claim()
    assert job and job["action"] == action
    worker.run_job(job)
    result = api.get("/api/jobs/" + job["id"]).json()
    assert result["status"] == expected, result["error"]
    return result


def _reply(outbound, timestamp):
    reply = EmailMessage(policy=policy.SMTP)
    reply["From"], reply["To"] = RECIPIENT, OWNER
    # A changed subject means the saved Message-ID must be used for threading.
    reply["Subject"] = "A question about timing"
    reply["Date"] = datetime.fromtimestamp(timestamp, UTC)
    reply["Message-ID"] = "<answer@business.example.org>"
    reply["In-Reply-To"] = reply["References"] = outbound["Message-ID"]
    reply.set_content("Can you share an example?\n\n> To opt out, reply with unsubscribe.")
    reply.add_alternative("<p>Can you share an example?</p>", subtype="html")
    return reply.as_bytes()


def test_owner_mail_roundtrip(local_mail):
    api, box = local_mail

    def call(path, method="post", **payload):
        response = api.request(method, "/api/" + path, json=payload)
        assert response.status_code == 200, response.text
        return response.json()

    call("register", name="Fixture Studio", slug="mail-check", password=secrets.token_urlsafe(24))
    call("settings", "put", name="Fixture Studio", sender="Ari", address="1 Example Lane")
    account = call(
        "accounts",
        provider="smtp",
        name="Ari",
        email=OWNER,
        smtp_host=SMTP,
        smtp_port=465,
        imap_host=IMAP,
        password=box.password,
    )["id"]
    assert "TLS" in _run(api, "test_account", "failed")["error"]
    assert not call("state", "get")["account"][0]["tested"] and not box.messages
    box.trust_ca()
    call("accounts/" + account + "/test")
    _run(api, "test_account")
    state = call("state", "get")
    assert (
        not state["workspace"]["demo"] and state["account"][0]["tested"] and state["account"][0]["imap"]
    )
    assert not box.messages and box.password not in api.get("/api/export").text

    lead = call(
        "leads",
        name="Example Studio",
        domain="business.example.org",
        email=RECIPIENT,
        basis="Fictional test record",
    )["lead"]
    for operation in ("verify", "draft"):
        call("run/" + operation, ids=[lead["id"]])
        _run(api, operation)
    state = call("state", "get")
    assert state["lead"][0]["verification"] == "unknown"
    assert state["verification"][0]["checks"]["MX"] == "1 record"
    draft = state["draft"][0]
    assert not draft["approved"]
    call(
        "drafts/" + draft["id"],
        "put",
        approve=True,
        revision=draft["revision"],
        subject="A local example",
        body="Can I share an example?",
    )
    row = call(
        "campaigns",
        name="Local check",
        account_id=account,
        draft_ids=[draft["id"]],
        timezone="UTC",
        allow_unknown=True,
        steps=[{"delay_days": 1, "body": "A follow-up"}],
    )
    path = "campaigns/" + row["campaign"]["id"]
    call(path + "/test", confirm="TEST")
    _run(api, "test_send")
    assert len(box.messages) == 1 and box.messages[0]["Subject"] == "[Reachly test] A local example"

    review = call(path + "/review", "get")
    assert review["ready"] and review["items"][0]["email"] == RECIPIENT
    call(path + "/launch", signature=review["signature"], confirm="SEND 1")
    deferred = _run(api, "send", "queued")
    assert deferred["error"] == "Spacing mailbox deliveries" and len(box.messages) == 1
    box.now = deferred["due"]
    _run(api, "send")
    state = call("state", "get")
    sent = next(m for m in state["message"] if m["classification"] == "campaign")
    assert sent["status"] == "sent" and sent["message_id"] == box.messages[1]["Message-ID"]
    assert sent["message_id"] != box.messages[0]["Message-ID"]
    assert box.messages[1]["Subject"] == "A local example"
    content = box.messages[1].get_content()
    assert (
        content.startswith("Can I share an example?")
        and "1 Example Lane" in content
        and "unsubscribe" in content
    )
    follow = next(j for j in state["jobs"] if j["action"] == "send" and j["status"] == "queued")
    assert follow["due"] == box.now + 86400

    box.reply = _reply(box.messages[1], box.now)
    call("accounts/" + account + "/sync")
    assert _run(api, "sync")["result"]["imported"] == 1
    # Advance past the normal polling interval before asking the scheduler for another sync.
    box.now += 181
    worker.maintain()
    assert _run(api, "sync")["result"]["imported"] == 0
    state = call("state", "get")
    (incoming,) = [m for m in state["message"] if m["direction"] == "in"]
    assert incoming["classification"] == "reply" and "Can you share" in incoming["body"]
    assert incoming["thread_id"] == sent["thread_id"] == state["thread"][0]["id"]
    assert state["lead"][0]["stage"] == "Replied" and not state["suppression"]
    assert state["campaign"][0]["status"] == "completed"
    stopped = call("jobs/" + follow["id"], "get")
    assert stopped["status"] == "skipped" and stopped["error"] == "Stopped after incoming mail"
    box.now = follow["due"]
    assert worker.claim() is None and len(box.messages) == 2
    assert box.sni == [SMTP, SMTP, IMAP, SMTP, SMTP, IMAP, IMAP]

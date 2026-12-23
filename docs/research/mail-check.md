# Check the mail workflow locally

The [mail roundtrip test](../../tests/test_mail_roundtrip.py) connects Reachly's owner API, SQLite queue and mail clients to a scripted SMTP and IMAP server on the same computer. It needs no mailbox account, API token or external network. With development dependencies installed, run this from the repository root.

```sh
python -m pytest -q tests/test_mail_roundtrip.py
```

## What a pass demonstrates

1. **Connection checks enforce TLS.** The owner registers a temporary private workspace and adds a generic mailbox. The initial test fails because the certificate issuer is unknown. After the test client trusts its temporary issuer, SMTP authentication succeeds and IMAP opens the inbox read-only. Neither account check transmits a message.
2. **The owner controls the recipient.** The owner records a contact basis. A fictional MX record leaves verification unknown. The owner edits a local template, approves the revision and permits unknown verification for this campaign. The first envelope goes to the configured sender after a `TEST` confirmation.
3. **The worker enforces the reviewed launch.** The owner submits the current preflight signature and `SEND 1`. The worker defers delivery for the mailbox spacing interval. The test advances the workspace clock to the due time and checks that the second envelope contains the approved text, postal address and opt-out instructions. Its Message-ID matches the saved outbox record.
4. **A reply stops the sequence.** The IMAP peer returns a multipart message referencing the captured Message-ID under a different subject. The worker reads it with `BODY.PEEK`, attaches it to the existing thread and moves the lead to Replied. A quoted unsubscribe instruction does not suppress the recipient. A second sync imports zero messages. The next-day follow-up is skipped and the campaign completes. Advancing the clock to its original due time yields no send job.

## Isolation and limits

The API runs through FastAPI's in-process test client. The test invokes the [worker](../../engine/worker.py) directly. Its workspace, database, login secrets and short-lived certificate authority are disposable. Trust is confined to the test's TLS client. The system trust store stays unchanged.

The SMTP and IMAP clients use their ordinary implicit TLS paths for ports 465 and 993. DNS answers are fixtures for `smtp.workspace.example`, `imap.workspace.example` and a fictional recipient at `business.example.org`. After the [provider's hostname and address checks](../../engine/providers/_net.py), the test routes the two permitted destinations to a single ephemeral TCP port on `127.0.0.1`. The server checks the TLS version, requested hostnames, authentication exchanges, SMTP envelopes and IMAP commands. Both messages remain in test memory.

This check covers local relay acceptance and reply processing. Real-provider credentials, public DNS, external delivery, inbox placement, OAuth approval, sender reputation and domain authentication require separate validation. See the [mail adapter guide](provider-adapters.md) for configuration and the [protocol tests](../../tests/test_providers_mail.py) for STARTTLS, OAuth and error cases.

# Model and mail adapters

A workspace can write from local templates with no credentials. Generating a model suggestion is a separate, explicit operation. Only the worker can move an approved message from the durable outbox to a relay. Never call the low-level mail functions directly from an agent, workflow import, browser handler or user-authored script.

The [provider boundary](../../engine/providers/__init__.py) uses Python’s standard library for HTTP, TLS, SMTP, IMAP, MIME and OAuth form encoding. The server owns credential encryption, consent checks, suppression, limits, approval and audit history. See [workspace settings](../../engine/settings.py), [delivery](../../engine/delivery.py) and [campaign checks](../../engine/campaigns.py).

## Choose a model

Enter your own model identifier in workspace settings. These are examples for accounts that support the selected model. Pricing and model access vary by account.

| Provider | Example identifier | Request format |
| --- | --- | --- |
| OpenAI | `gpt-5-mini` | [Responses with strict JSON schema](https://developers.openai.com/api/docs/guides/structured-outputs). Requests specify `store: false`. [Provider retention rules](https://developers.openai.com/api/docs/guides/your-data) still apply. |
| Anthropic | `claude-sonnet-4-6` | [Messages with structured output](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) and [API version 2026-10-21](https://platform.claude.com/docs/en/api/versioning). |
| Google Gemini | `gemini-3.5-flash-lite` | [generateContent](https://aistudio.google.com/api-reference/generate-content/generate-content) with `responseJsonSchema` and a key in the header. |
| Groq | `openai/gpt-oss-20b` | [Chat Completions](https://console.groq.com/docs/structured-outputs). Strict schema on listed compatible models. Other models must support JSON object mode. |
| Ollama | `llama3.2` | [Local chat with a JSON schema](https://docs.ollama.com/capabilities/structured-outputs). Only `127.0.0.1:11434` on the worker host. |

The local Ollama instance must have the selected model installed. Set [`OLLAMA_NO_CLOUD=1`](https://docs.ollama.com/faq) on that service for local-only use. Reachly checks the model’s [remote metadata](https://github.com/ollama/ollama/blob/main/api/types.go) before sharing the brief. A worker container’s loopback is inside that container. A model daemon on the host needs a deliberately shared network namespace or a worker running directly on that host. Never expose Ollama publicly to make this work.

### What the model receives

[Writing adapters](../../engine/providers/writing.py) select the company name, domain, contact name, role, description, industry, services, positioning, signals, location and source hostname. For replies they also include up to 5,000 characters of the latest reply, removing common quoted-history markers. They omit the prospect’s email field, credentials, private notes, attachments and the rest of the conversation. The operator’s brief and offer are included. Free text can still contain sensitive facts. Review the provider’s terms and the text you share before enabling a hosted model.

The model receives untrusted source material in a separate JSON field and has no tools. Each response needs a subject, body, reason and an exact excerpt from one of the fields provided. Malformed output, an unmatched excerpt, control characters or detected link markup fail validation. The excerpt helps a reviewer inspect the result. It cannot establish the truth of every statement, and human review remains necessary. See [OWASP’s guidance on prompt injection](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html).

### Usage and price estimates

Enter input and output prices in USD per million tokens. The estimate is `(input_tokens × input_price + output_tokens × output_price) / 1,000,000`. Missing rates leave the cost unknown. A local Ollama request defaults to zero provider fees and excludes electricity and hardware. If token counters are missing the adapter estimates one token per four characters and marks the record as estimated. Cache discounts, tiered pricing, failed calls and retries may differ from the provider invoice.

## Connect an inbox

1. Use a mailbox you control and have permission to use for outbound mail. Check account policy, expected daily volume and opt-out handling.
2. Choose a provider. Google Workspace and Microsoft 365 use delegated OAuth. A generic SMTP account uses a username and password supplied by your provider. Prefer a dedicated app password where supported.
3. Run the connection check. It authenticates SMTP and, when configured, opens INBOX in read-only mode. It sends no message. An accepted SMTP login does not verify send-as permissions.
4. Review a draft and explicitly confirm a test send to the connected sender address. Inspect the delivered headers, sender, reply path, postal information and text. A separate campaign confirmation is required for live recipients.

| Service | SMTP | IMAP |
| --- | --- | --- |
| [Google Workspace](https://developers.google.com/workspace/gmail/imap/imap-smtp) | `smtp.gmail.com:587` with STARTTLS | `imap.gmail.com:993` |
| [Microsoft 365](https://learn.microsoft.com/en-us/exchange/clients-and-mobile-in-exchange-online/pop3-and-imap4/pop3-and-imap4) | `smtp.office365.com:587` with STARTTLS | `outlook.office365.com:993` |
| Generic | Public DNS hostname, implicit TLS on 465 or mandatory STARTTLS on 587 | Optional public hostname with TLS on 993, same credentials |

Google and Microsoft use fixed hosts. Generic SMTP and IMAP reject private, link-local, multicast and mixed public/private DNS answers. Each connection uses the validated socket address and checks the certificate against the original hostname. HTTP providers use a fixed host list and reject redirects. See [network code](../../engine/providers/_net.py) and the [OWASP SSRF cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html). Deploy with egress controls as an additional layer.

### OAuth application setup

Register a web application in your own provider console. Register the exact callback formed by appending `/api/oauth/callback` to `REACHLY_ORIGIN`. For example, a server at `https://outbound.example.org` uses `https://outbound.example.org/api/oauth/callback`. Only loopback permits plain HTTP. A stable redirect URL and a normal browser session are recommended. Embedded desktop browsers can be rejected by the identity provider.

- **Google Workspace** requires [mail access](https://developers.google.com/workspace/gmail/imap/xoauth2-protocol) using `https://mail.google.com/`. This is a broad permission. Check the provider’s verification and review requirements before distributing an application. The [web authorization flow](https://developers.google.com/identity/protocols/oauth2/web-server) requests offline access and consent.
- **Microsoft 365** requires [delegated IMAP and SMTP permissions](https://learn.microsoft.com/en-us/exchange/client-developer/legacy-protocols/how-to-authenticate-an-imap-pop-smtp-application-by-using-oauth) with `offline_access`, `https://outlook.office.com/IMAP.AccessAsUser.All` and `https://outlook.office.com/SMTP.Send`. Use a tenant ID or domain for a single-tenant app. Check that IMAP and authenticated SMTP are permitted for this mailbox. The adapter uses the [authorization code flow with PKCE](https://learn.microsoft.com/en-us/entra/identity-platform/v2-oauth2-auth-code-flow).

Supply the client ID and the client secret for confidential clients. Open the returned authorization URL in the same signed-in browser. The server keeps the PKCE verifier and consumes the state exactly once for the matching workspace and session. A refresh token, if rotated, is passed to encrypted storage before any mailbox operation. Keep access logs from recording query strings on OAuth callbacks. Revoke delegated access in the provider console when retiring the application.

## Delivery and replies

[SMTP](../../engine/providers/mail.py) accepts one recipient and a plain-text body. The worker must reserve the Message-ID before sending. A successful receipt means the relay accepted the handoff. Confirm delivery separately. If a disconnect creates an ambiguous outcome, inspect the relay log using the reserved Message-ID. Never retry an uncertain handoff automatically.

The public HTTPS deployment can include one-click unsubscribe headers. The relay must sign both list headers with DKIM for [RFC 8058](https://www.rfc-editor.org/rfc/rfc8058.html) support. Verify this on a controlled mailbox. Loopback deployments rely on reply-based opt-out processing. Monitor the mailbox independently if automated sync is unavailable.

[IMAP import](../../engine/providers/incoming.py) uses read-only INBOX access and `BODY.PEEK`. First sync and mailbox epoch changes start with the newest page. Later syncs walk new UIDs in order, up to 30 messages and 256 KiB per message. A changed mailbox can invalidate existing UIDs, as described in [RFC 9051](https://www.rfc-editor.org/rfc/rfc9051.html). The worker stores the cursor only when it has processed the page. Review skipped messages in the original mailbox.

The parser prefers plain text, reduces HTML to text, and discards attachments. It recognizes common English opt-out requests and automatic replies. It reads failed recipients and original Message-IDs from [delivery status notifications](https://www.rfc-editor.org/rfc/rfc3464.html). Delayed and ambiguous multi-recipient reports need human review. Headers can be spoofed, signatures vary and other languages can be missed. Review actual replies, provider bounce notices and suppression records regularly.

## Extend the adapters

A new writer implements `_Request → _Completion` in [writing.py](../../engine/providers/writing.py). Register the callable under a dedicated provider ID, allow only the required API hostname, and add the provider to settings and UI choices. Reuse the shared schema, redaction, usage calculation and validation. Keep raw messages and tokens out of diagnostics. The Groq adapter demonstrates how to normalize an OpenAI-compatible chat response.

The design was informed by source review of [Nodemailer’s SMTP transport](https://github.com/nodemailer/nodemailer/blob/e3d5bc3cb569d282f94fb726d456866928c5515e/src/smtp-transport/index.ts), [ImapFlow’s fetch logic](https://github.com/postalsys/imapflow/blob/91af1de2cdebfe816a4c4f0d45f26949d75febac/src/commands/fetch.ts) and [LiteLLM’s router](https://github.com/BerriAI/litellm/blob/b79ab8167cc2a4558b077ce3bca4b4c1e88ee4ba/litellm/router.py). These packages are neither bundled nor required by this adapter. Reachly implements the wire contracts independently.

### Verification

```bash
python -m pytest -q tests/test_providers_ai.py tests/test_providers_transport.py tests/test_providers_mail.py tests/test_providers_inbox.py
```

The tests use fixture payloads and private socket pairs with a temporary TLS certificate. They exercise the HTTP encoding, SMTP STARTTLS, SMTP implicit TLS, OAuth refresh, IMAP authentication and cursor behavior, classification, receipt uncertainty and validation. They never contact a provider account. Live OAuth consent, provider billing, real-world deliverability and DKIM coverage remain deployment-specific checks.

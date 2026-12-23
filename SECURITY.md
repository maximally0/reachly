# Security policy

The current 0.2.0 public source preview is under active verification. There is no supported production release or guaranteed response window yet.

## Report privately

Use **Security → Report a vulnerability** on the repository hosting the affected build if private vulnerability reporting is enabled. If it is unavailable, contact the maintainer who provided your copy through an established private channel. For a local handoff, use that same private conversation. A dedicated public intake address has not been established. Never post a live exploit, private database or credential in a public issue.

Include the affected build or commit, operating system, deployment mode, expected behavior, minimal reproduction using fictional data, impact and a proposed mitigation if available. Remove recipients, provider IDs, tokens, raw headers, cookies, keys and database paths. Do not inspect another workspace or contact a prospect to demonstrate a problem.

## If you suspect exposure

1. Stop sending and disconnect affected providers. If active operations cannot be controlled, isolate the installation and stop the worker.
2. Revoke affected tokens at their issuing services. Rotate compromised passphrases and revoke API keys. Review the workspace activity log and the authorized account's send history for unexpected actions.
3. Treat a database and vault key obtained together as a credential compromise. Keep a restricted incident copy. Protect any exports and involve the responsible operator before restoring or destroying evidence.
4. Reconcile uncertain sends with the provider before resuming. Review suppressions and recent inbound messages. Avoid restoring old jobs over a live database.

A server operator can read business records and access the secrets used by the worker. Protect the entire host. Use a dedicated HTTPS origin, private storage, current OS packages and an off-host encrypted backup. See [deployment and recovery](docs/architecture/deploy.md) and [security review](docs/security-accessibility.md).

Before public distribution, maintainers must confirm that their private reporting route works and publish the contact method they will actually monitor.

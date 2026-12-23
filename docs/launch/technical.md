# How Reachly handles the minute before a send

A message can be ready at noon and wrong by 12:01. Someone might change the draft, correct the email address, pause a campaign or reply from a different time zone.

Reachly checks a proposal twice. At review, it records the chosen account version, approved message content, recipient list, sequence, schedule and footer. At dispatch, the worker reads the current records again. A changed address or suppression can stop delivery even though the campaign was previously confirmed.

The worker reserves each outbound job in storage before handing it to a mail transport. An unambiguous error is visible in Activity. If a relay might have accepted the message and the result is lost, a second attempt could duplicate it. The operator sees an uncertain result and can reconcile it with sent mail. This system cannot guarantee exactly-once delivery across SMTP.

The same engine powers a desktop webview, a local browser installation and a server with a separate worker. The lightest setup uses SQLite. PostgreSQL lets the processes live on separate hosts, with serialized writes as an explicit throughput tradeoff. The CLI and MCP server use the HTTP API. They can read or prepare records within a chosen scope. The owner reviews and launches in Reachly.

The repository includes fixtures for mailbox behavior, a local TLS round trip, a real local inference check, a sample discovery provider, repeatable browser tests and eight editable workflow definitions. A useful first contribution is a test for a real edge case with all personal information removed.

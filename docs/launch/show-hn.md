# Show HN draft

**Show HN: Reachly – self-hosted prospect research with a human review step**

I built Reachly to keep the source of a company claim visible from the first search through to a draft. A search result includes what matched and what we couldn't establish. If a company lists no headcount, that remains unknown. A mail server accepting messages for a domain does not establish that an individual mailbox exists.

The desktop build runs a static Next.js export with a FastAPI process, SQLite and an embedded worker. Docker separates the worker, and an optional PostgreSQL deployment shares the same transaction model. I used a small forward-only graph for workflows. A send node waits for a separately reviewed campaign. It has no authority to invoke SMTP.

The interesting failure case is a worker dying after a relay might have accepted a message. Reachly records that handoff as uncertain and leaves reconciliation to the operator. I would particularly appreciate feedback on recovery behavior, what evidence you would retain in an audit log and the tradeoffs of serialized writes.

The first version has a single owner per workspace. You can try all the core actions in a fictional demo before adding any provider. Real directory and site coverage varies. The test record separates controlled mail transport and local inference from external provider acceptance.

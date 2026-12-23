# Reachly 0.2.0 release checklist

**Local evaluation** · The packaged preview is designed for one owner per workspace. Start in the fictional demo. [Build, run and verify](docs/architecture/release.md) · [Test record](TEST_REPORT.md) · [Current limitations](BLOCKERS.md)

## Local candidate

- [x] Preserve the original website at `823ac77` and both paintings. Merge the platform into `main` and publish the source at [maximally0/reachly](https://github.com/maximally0/reachly).
- [x] Review source and licensing, record reuse decisions and verify the third-party notice inventory for the build environment.
- [x] Build the static site, app, guides and gallery. Check TypeScript, lint, formatting, source references and version agreement.
- [x] Exercise private registration, session isolation, imports, migration failures, backups, scopes, reviews, scheduled jobs, suppression and uncertainty after a mail interruption.
- [x] Verify actual local CPU inference and public directory research separately. Keep all test deliveries in the fictional demo or the controlled SMTP and IMAP lab.
- [x] Test manual prospect entry, campaign review, workflow branches and template import. Inspect the inbox reply under clock drift. Verify a queued follow-up is stopped.
- [x] Inspect wide and narrow views, forced colors, touch, keyboard, reduced motion and text spacing. Check export previews and offline files.
- [x] Run SQLite and PostgreSQL, a separate worker, a private HTTPS test, container replacement and restore. Start a local-only Docker preview with automatic restart disabled.
- [x] Build Windows x64 folder and single-file previews and Debian 13 x86-64 installer and archive. Verify store exclusivity, native startup, sample discovery, saving and research.
- [x] Review the captioned walkthrough, social graphics, screenshots, template gallery, guides, issue forms and launch drafts.

## Verify each assembled copy

A contributor can rebuild a different commit using the same scripts. Repeat these steps for each candidate. The manifest in the local release directory identifies the exact source revision.

1. Build from a clean checkout with `python scripts/distribution.py` and verify all ten checksum entries with `python scripts/distribution.py --verify`.
2. Open `release/START-HERE.html` without the network. Check its local targets and video. Run `node scripts/check_start_page.mjs`.
3. Extract the source ZIP to an empty folder. Start it with `uv run --locked python scripts/start.py --port 7795` using a clean data folder. Check the app, guides, gallery, health, sample records and logout. Stop the temporary server.
4. Keep the binary and source checksums with the archive. Verify independently after transfer. An unsigned local checksum does not authenticate a publisher.

## Before a public release

- [ ] Confirm the inherited landing code, trademarks, paintings, derived graphics and public distribution terms. Review [provenance](docs/research/license-provenance.md), bundled libraries, OS notices and source obligations for each artifact.
- [ ] Replace the local Debian maintainer address with an approved public contact. Establish a monitored private security channel and moderation owner.
- [ ] Complete controlled acceptance on owned mailboxes and approved provider accounts. Verify OAuth consent and renewal, contact permissions, bounce and reply processing, quotas, suppression and recipient-facing opt-outs in the intended environment. Document the sender's obligations with an appropriate reviewer.
- [ ] Carry out a human accessibility review with assistive technology and physical devices. Commission independent security review and load, incident-response and recovery tests on the intended host.
- [ ] Sign Windows binaries, test on clean hardware, qualify Linux desktop environments and build and notarize macOS on an authorized Mac before listing it as supported.
- [x] Update the public repository description, topics, labels and contributor links.
- [ ] Approve the signed packages, release notes and external launch announcements before distribution.

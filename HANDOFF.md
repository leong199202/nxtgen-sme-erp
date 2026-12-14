# Handoff

Last updated: 14 Dec 2026, end of the Phase 1 build session.

## Goal

An easy-to-use, open-source ERP for Malaysian manufacturing SMEs on ERPNext v16:
one-time purchase, runs on an office PC, owners are hands-on doers and not tech
savvy, floor workers may read little (six languages, picture first, phone first),
AI optional. Jin BBQ Meat / Jin Woh Sausage is the first business on it.

Plan: "SME ERP plan: ERPNext core and your existing tools" (Claude Doc,
https://claude.ai/artifact/JfZspgbbSeJEF7brnYFnqM). Security framework:
https://claude.ai/artifact/PNk7SLm7ev14aBF45M8eZy. Planning handoff:
`/mnt/project-files/erp-plan/HANDOFF.md` (project files).

## Done in Phase 1 (this PR)

- `apps/sme_core`: SME Settings (with Racks and AutoCount buttons), Integration
  Inbox + `/api/v1` (idempotent, savepoint, retries, per-tool roles, keys private
  to their tool), custom fields, PKT/CTN, six languages, roles, rack tree,
  AutoCount debtor/item import (dry run first), API user command, demo data.
- Floor app at `/floor`: language picker, photo + PIN sign-in (lockout, rate
  limit, no PINs for managers), home, find stock by rack (QR via BarcodeDetector
  or jsQR, or tap a rack plate), rack contents in cartons + packets.
- `deploy/office-pc`: guided `install.sh`, `backup.sh` (nightly cron), `update.sh`
  (backs up, rolls back on failure), `restore.sh`, API gateway that only passes
  `/api/v1` with a token, optional Cloudflare Tunnel.
- `dev/sandbox.sh`, `module-template/`, `AGENTS.md`, `CLAUDE.md`, `DESIGN.md`,
  `docs/security.md`, screenshots in `docs/screenshots/`.

Verified in the cloud build container: the sandbox installs on ERPNext
v16.63.0; 15 tests pass (`./dev/sandbox.sh test`); `install.sh` ran end to end;
the gateway returned 200 for `ping` with a key, 401 without, 404 for desk,
login, `/api/resource` and `/floor`; `backup.sh` and `restore.sh` worked.
Not tested: real phones, a real Ubuntu mini PC, Cloudflare Tunnel, AutoCount
files from Jin BBQ (none yet).

## Decisions made in this session

- Floor app is plain HTML/CSS/JS with no build step (easier for owners' AI
  agents to change), served by a page renderer at `/floor`.
- Floor workers sign in with photo + 4-digit PIN as their own Website User;
  manager roles can never use a PIN.
- Translations for Burmese, Nepali and Bengali (also Malay and Chinese) are
  drafts and marked `_status: draft` until native speakers check them.
- Installer targets Ubuntu 24.04 on a mini PC (not Windows/WSL2).

## Next

1. Lee reviews the PR and the screenshots.
2. Native speakers check `public/floor/i18n/{my,ne,bn,ms,zh}.json`; record voice lines.
3. When Lee sends `autocount-info.zip` and the listings: run "Check files" on the
   real Debtor and Stock Item exports; adjust column aliases if needed.
4. Phase 2: member app handlers (`member_app.order_submit` etc.) and the
   AutoCount invoice bridge CLI (`acbridge`).
5. Floor app next screens: receive goods (green), move stock (blue), count.
6. Owner-friendly setup still to build: a guided first-run page instead of the
   ERPNext setup wizard; backup status on the owner dashboard.

## Suggested skills

- Impeccable (github.com/pbakaus/impeccable) + `design-taste-frontend` for any screen work.
- `handoff` after each chunk of work (update this file and the project-files copy).
- `code-review` / `security-review` before merging; Lee's "basic security audit" only with his go-ahead.

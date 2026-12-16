# Rules for AI agents working on NxtGen SME ERP

This file is the single source of rules for every AI agent (Claude Code, Codex,
Cursor, Copilot, Gemini, Cline, Windsurf and others). The tool-specific files
(`CLAUDE.md`, `GEMINI.md`, `.cursor/rules/`, `.github/copilot-instructions.md`,
`.clinerules`, `.windsurfrules`) only point here. Change rules here, not there.

Read next: `docs/ARCHITECTURE.md` (where things live), `docs/FIXING.md`
(how to diagnose and fix problems), `docs/EXTENDING.md` (settings, modules), `DESIGN.md` (before touching a screen).

You are changing a business system that a small Malaysian factory runs every day.
The owner is a hands-on business person, not a programmer. Keep every change
small, tested, explained in plain words, and easy to undo.

## What this repository is

- `apps/sme_core/` is a Frappe app that installs on top of ERPNext v16.
  It holds the settings page, the integration inbox and `/api/v1`, custom
  fields, the AutoCount import, the rack tree and the floor app (`/floor`).
- `deploy/office-pc/` installs and runs everything on one office PC with Docker.
- `dev/` starts a throwaway sandbox site for building and testing.
- `module-template/` is the starting point for every new module.

## You may

- Add a new module: copy `module-template/` into `apps/<your_module>/`, follow
  its README, and add the app to `deploy/office-pc/Containerfile`.
- Change files inside `apps/sme_core/` or your own module.
- Add custom fields, roles and workflows **as code** (see `apps/sme_core/sme_core/setup/install.py`),
  never by clicking in the live system.
- Add handlers for outside tools with the `sme_inbox_handlers` hook.

## You must not

- Edit anything inside `frappe/` or `erpnext/` (ERPNext's own code). Use hooks,
  custom fields and your own app instead.
- Write to the database with SQL (`frappe.db.sql` INSERT/UPDATE/DELETE,
  `frappe.db.set_value` on ERPNext documents). Use documents: `frappe.get_doc(...).insert()/save()/submit()`,
  so stock, prices and tax rules always run.
- Delete or cancel submitted documents, or change stock or accounts, without a
  person pressing a button that says so.
- Put passwords, API keys or customer data in the repository.
- Run anything against the live office PC. Work in the sandbox (`./dev/sandbox.sh`).
- Hard-code a business choice (working days, rates, names, wording, warehouses).
  Make it a setting with a default; see `docs/EXTENDING.md`.
- Make AI a requirement. Every daily job must work with no AI connected.

## How to work

1. Start the sandbox: `./dev/sandbox.sh up` (first run takes a few minutes),
   then `bench --site sandbox.localhost execute sme_core.demo.load` inside
   `./dev/sandbox.sh shell` for made-up demo data.
2. Make the change.
3. Run every check: `./dev/check.sh` (lint, syntax, translations, tests; all
   must pass). Add tests for what you changed in `apps/<app>/<app>/tests/`.
4. Write what you did in plain words in `CHANGES.md` of the app you changed:
   what the owner will see, and how to undo it.
5. Update `HANDOFF.md` at the repo root so the next person or agent can carry on.

## Helping an owner fix a problem

The owner may paste a "Problem report" (from SME Settings > Help, or
`deploy/office-pc/problem-report.sh`). Then:

1. Read the health checks and errors in the report; match them against
   `docs/FIXING.md` first.
2. Explain the cause and the fix in plain words. The owner is not a programmer.
3. If the fix needs code: reproduce it in the sandbox, fix it, add a test, run
   `./dev/check.sh`, and deliver it as a pull request. The owner installs it
   with `deploy/office-pc/update.sh`, which backs up first.
4. Never ask the owner to run SQL, edit files on the office PC, or paste
   passwords. Ask before any step that changes their data.
5. When you find a new kind of problem, add a row to `docs/FIXING.md` and,
   if it can be detected, a check in `sme_core/support.py`.

## Screens

- Floor and staff screens are phone first, picture first, and work in six
  languages (Burmese, Nepali, Bengali, Malay, English, Chinese). Read
  `DESIGN.md` before changing any screen.
- Every visible word goes through `public/floor/i18n/<lang>.json`. New words
  need all six languages; mark machine drafts in `_status` until a native
  speaker has checked them.
- Front-end design work uses the Impeccable skill (github.com/pbakaus/impeccable)
  together with the taste skill (design-taste-frontend).

## Security

Read `docs/security.md`. Only `/api/method/sme_core.api.v1.*` may ever be
reachable from the internet. New outside tools get their own API user and role
(`bench --site <site> sme-create-api-user <tool>`), never an admin key.

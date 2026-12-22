# Handoff

## Done: Windows trial launcher and first trial run (22 Dec 2026)

- `deploy/trial-windows/`: `Start-ERP-Trial.bat` (build image from `deploy/office-pc/Containerfile`, start the office compose under project `nxtgen-trial` on port 8080, make site, load demo data, open browser), `Stop-ERP-Trial.bat`, `Delete-Trial-And-Start-Clean.bat`, `READ-ME-FIRST.txt`. Logic is in `trial.ps1` and `trial-setup.sh`. Random admin password in `deploy/trial-windows/.env` (git-ignored).
- TRIED: `trial.ps1 start` run with PowerShell 7 on Ubuntu with real Docker: full build, site, demo data, ping, `/start`, `/plan`, `/floor` PIN sign-in all worked. NOT TRIED: real Windows, Docker Desktop, the `.bat` wrappers, Windows paths, the "Docker not installed / not running" branches, phones on Wi-Fi, real handwriting.
- Found and fixed: "Read a paper" home tile had no colour (white on pale); test `test_floor_tiles.py` added. Desk showed a socket.io "Invalid origin" console error under `localhost:8080`; trial setup now sets `host_name`.
- Seen, not fixed: `/plan` is empty on demo data (no recipes in demo, so "Nothing to order"); the floor home says "Our factory" until /start is finished; first-trial Tamil model download is skipped if the build has no internet.
- Next: Lee tries it on his PC and reports; consider adding a demo recipe so `/plan` shows something.

## Done: read a paper from a photo, no AI needed (PR 8, 22 Dec 2026)

- Built-in reader `ocr_builtin.py` (RapidOCR + ONNX, Apache-2.0) is the default; AI helper is optional
  (`SME AI Settings > Who reads photos`). `ocr.py` joins them; `paper.py` makes a DRAFT Purchase Receipt.
- Floor screens: `public/floor/paper.js` + `paper.css`, words in `public/floor/paper/i18n` (non-English
  are machine drafts: need native-speaker check). Tile hidden if no reader works.
- Teaching: `ocr.teach/forget`, doctype SME Handwriting Sample; lessons fix the reading afterwards (both readers).
- GitHub Actions (.github/workflows/checks.yml) runs 3 jobs on every PR: quick checks, the full Frappe test
  suite in the sandbox, and a reader trial on a made-up printed page (EN/MS/ZH/TA all read correctly).
  NOT tried: any real handwriting.
- Input: camera, phone gallery, retake; the photo stays above the lines while checking.
- Next: real Tamil and messy-handwriting samples (keep out of this public repo); decide the first paper
  (suggested: supplier delivery order, built); other papers via `paper.py`; store cropped images with lessons
  for future fine-tuning; `writer` per worker for per-person lessons (needs worker id in `me()`).
- See `docs/photo-reader.md`.

## TO TEST after merge (Lee: "merge first and test later", 22 Dec 2026)

Photo reader (PR 8) was merged before these were checked. Do them before relying on it or selling it:

1. Real handwriting in English, Chinese, Malay and Tamil: take about 10 real papers (keep the photos OUT of this public repo).
2. Messy numbers (1/7, 0/6, 4/9, 5/S): are doubtful ones marked red, and are wrong ones caught?
3. Compare "Built-in reader" with "Built-in reader, then AI when unsure" on the same papers.
4. Native speakers check the machine-drafted words in `public/floor/paper/i18n` (ms, zh, my, ne, bn).
5. Licence look at the RapidOCR model files (and its model licence page) before selling the product.
6. Decide if per-person handwriting training is needed (not built; see `docs/photo-reader.md`).
7. On the office PC: run `update.sh` with internet so the Tamil model is fetched, then try a Tamil paper end to end.

## Done: equipment, planner and industry templates merged, all switchable (16 Dec 2026)

Branch claude/project-thread-500w5h = main + PR #3 (industry templates) + PR #4 (equipment) + PR #5 (planner), conflicts resolved, one PR. Merge this one and close #3, #4, #5.
- `sme_modules` hook added to `sme_equipment` (key `equipment`) and `sme_planning` (key `planning`). Switched off = daily care job, nightly planner job, `/plan` page and the Machines floor tile stop; data stays. Floor hook entries may carry `"module": "<key>"` to name their switch.
- `/start` now has 5 steps: name, colour, language, **industry**, modules. Industry cards come from `sme_core.setup.industry.list_templates()`. On Finish the picked template is applied only if a Company exists and none is applied yet (result in `save()["industry"]`: applied / already / no_company / skipped). Undo: SME Settings > Industry > Remove template.
- Tests: `./dev/sandbox.sh test` passes for sme_core (24), sme_equipment (26), sme_planning (15). The industry test now makes the records a fresh sandbox lacks (Transit warehouse type, root Item Group, stock UOMs).
- Heads up: `dockerd` must be running for the sandbox; in a cloud session start it with `dockerd &`.
- Not done: Burmese/Nepali/Bengali words for `/start` (en/ms/zh only, ms/zh industry words are machine drafts); applying a template after the wizard when no Company exists yet is a manual step in SME Settings. Any 3D on the frontend must use three.js (Lee, 16 Dec); none added here.

## Production planner (sme_planning), 14 Dec 2026

New app `apps/sme_planning` (PR from branch claude/project-thread-j5ixhm). Owner screen `/plan`, nightly learning, draft purchase lists. See `apps/sme_planning/README.md` and `CHANGES.md`.

- Built on ERPNext BOM (exploded items), Bin, Item.lead_time_days / min_order_qty, Manufacture Stock Entries and Work Orders. Own doctypes: SME Planned Product (+ child SME Planned Material), SME Planning Settings. Runs with no AI.
- Learning: factor = (n x observed + 3 x 1.0) / (n + 3), limited; owner can override.
- Order-by day = (stock + already ordered) runs out, minus supplier days, minus safety days (working days stretched to calendar days by working_days_per_week).
- Shared plumbing came from the equipment thread (sandbox and Containerfile load every app in `apps/`). I fixed `sme_core/demo.py` (a second demo load crashed on duplicate floor workers).
- Not done: Burmese/Nepali/Bengali words (show English), voice lines, real phone test, a Work Order/Production Plan button (the screen only plans; owners still create Work Orders in ERPNext), machine downtime from the equipment module (`sme_equipment.planning.machines_down`) to lower daily output, multi-level "make the sub-recipe first" planning, per-supplier lead times (only the Item field is used).
- Ask Lee: which working days per week and safety days suit Jin BBQ; whether purchase lists should go to a supplier by email later.

Last updated: 14 Dec 2026, end of the Phase 1 build session.

Last updated: 14 Dec 2026. Phase 1 merged (PR #1); "easy for any AI to fix" in PR #2.

## Done: fits any business (branch claude/project-thread-zdf0pv, 15 Dec 2026)

Lee: "build this with the ability to customize as I want this to be widely used."
Read as: nothing business-specific in code; everything is a setting or a module.
- `sme_core/config.py`: `brand()`, `modules()`, `is_enabled(key)`, `sync_modules()`.
  Modules announce themselves with the `sme_modules` hook; the owner's On/Off is
  the child table `SME Module Switch` on SME Settings. Core is always on.
- SME Settings: Your business (name, logo, colour), What is switched on, `setup_done`.
- `/start` setup guide (`sme_core/start/`, `public/start/`, en/ms/zh words).
- Floor app: `floor.api.app_config` (public), brand bar/name/logo, manifest and
  page title from settings, `moduleOn(key)` exported from `app.js`.
- `docs/EXTENDING.md`, AGENTS.md rule "never hard-code a business choice".
- 9 new tests in `tests/test_config.py`; sandbox: all sme_core tests pass; screens
  checked at phone size (`docs/screenshots/setup-guide-*.png`).
- Not done / next: add an `sme_modules` entry to `sme_planning` (PR #5) and
  `sme_equipment` (PR #4) and call `is_enabled` in their nightly jobs and floor
  tiles; the industry template picker (PR #3) should be a step in `/start`;
  Burmese/Nepali/Bengali words for `/start`; logo upload only tested by code
  review, not a real file. The planner already keeps working days and safety days
  in SME Planning Settings (not hard-coded), so nothing to unhook there.
- Heads up: `dev/sandbox.sh up` on this branch fails with `erpnextnsme_coren`
  (printf bug); PR #4 and #5 contain the fix, so merge one of them first.

## Goal

An easy-to-use, open-source ERP for Malaysian manufacturing SMEs on ERPNext v16:
one-time purchase, runs on an office PC, owners are hands-on doers and not tech
savvy, floor workers may read little (six languages, picture first, phone first),
AI optional. Jin BBQ Meat / Jin Woh Sausage is the first business on it.

Plan: "SME ERP plan: ERPNext core and your existing tools" (Claude Doc,
https://claude.ai/artifact/JfZspgbbSeJEF7brnYFnqM). Security framework:
https://claude.ai/artifact/PNk7SLm7ev14aBF45M8eZy. Planning handoff:
`/mnt/project-files/erp-plan/HANDOFF.md` (project files).

## Done in Phase 1 (PR #1, merged)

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
v16.63.0; tests pass (`./dev/sandbox.sh test`); `install.sh` ran end to end;
the gateway returned 200 for `ping` with a key, 401 without, 404 for desk,
login, `/api/resource` and `/floor`; `backup.sh` and `restore.sh` worked.
Not tested: real phones, a real Ubuntu mini PC, Cloudflare Tunnel, AutoCount
files from Jin BBQ (none yet).

## Done: easy for any AI to fix (PR #2)

- One rules file `AGENTS.md`; pointer files for Claude, Gemini, Cursor, Copilot,
  Cline, Windsurf (Codex reads AGENTS.md natively).
- `docs/ARCHITECTURE.md` (map), `docs/FIXING.md` (symptom, cause, fix).
- SME Settings > Help: **Check system health**, **Copy problem report for AI**
  (`sme_core/support.py`, redacts keys, passwords, emails, phones);
  `bench sme-problem-report`; `deploy/office-pc/problem-report.sh` for when the site is down.
- Integration Inbox **Try again now** button.
- `./dev/check.sh`: compile, ruff, JS syntax, JSON, shell syntax, sandbox tests (24 pass).
- Translation completeness is a test now (`tests/test_floor_i18n.py`).

## Industry templates (thread "Create industry templates")

- `apps/sme_core/sme_core/industry_templates/*.json` (food_meat, furniture,
  chemical) + `setup/industry.py` + buttons on SME Settings (Industry menu).
  Format and how to add an industry: `industry_templates/README.md`.
- Tests: `tests/test_industry.py` (all files valid, apply twice, remove). All
  13 sme_core tests pass in the sandbox.
- `typical_equipment` in each template feeds the equipment/maintenance
  thread; chosen key is stored in SME Settings `industry_template`.
- Compliance text was written from public sources (DOSH CLASS/USECHH, DOE
  scheduled waste, MTIB/MTCC, Food Hygiene Regs 2009): have a Malaysian
  compliance person check it before selling. Translations are drafts.
- Not tested: the SME Settings dialogs in a browser (only the Python path).
- Next: plastics and metal templates, a first-run page that offers the
  picker, pictures on the quality-check screens in the floor app.

## Decisions made in this session

- Floor app is plain HTML/CSS/JS with no build step (easier for owners' AI
  agents to change), served by a page renderer at `/floor`.
- Floor workers sign in with photo + 4-digit PIN as their own Website User;
  manager roles can never use a PIN.
- Translations for Burmese, Nepali and Bengali (also Malay and Chinese) are
  drafts and marked `_status: draft` until native speakers check them.
- Installer targets Ubuntu 24.04 on a mini PC (not Windows/WSL2).

## Done: equipment and maintenance module (branch claude/project-thread-0sfglb)

- New app `apps/sme_equipment`: SME Equipment, SME Equipment Task, SME Maintenance
  Log; office buttons (label, manual, supplier email draft, care jobs); Machines
  screens in the floor app (grid, detail with Done buttons, report problem, add by
  two photos); nightly care status and to-dos; `planning.machines_down()` for the
  production planner.
- New in sme_core: `ai.py` + `SME AI Settings` (Off / Local model / Claude API),
  `sme_floor_modules` hook so any app can add floor screens (`floor.route`, `floor.tile`).
- Decision: own light doctypes, not ERPNext Asset Maintenance (needs fixed-asset
  accounting; accounts stay in AutoCount). Optional `asset` link.
- Sandbox and office PC install every app in `apps/`; `./dev/sandbox.sh test` runs all apps.
- Verified: 26 new tests and the sme_core tests pass in the sandbox; screens checked
  in a phone-size browser. NOT tested: real phone camera, a real local vision model
  (Qwen3-VL via Ollama), the Claude API (no key here; calls are mocked in tests),
  sending the email from a configured email account.
- Open: native speakers must check the six-language words (`_status: draft`);
  decide a real default address for the local model; consider a QR sticker per machine.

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

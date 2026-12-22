# Changes

## Unreleased

- **Fix: the "Read a paper" tile was nearly invisible** (white text on a pale card). It is now green like other stock-in buttons. A test now checks every home tile colour has a style. To undo: revert `floor.css`.
- **Windows trial.** `deploy/trial-windows/`: double-click `Start-ERP-Trial.bat` to run the whole system with made-up data on a Windows PC (needs Docker Desktop). `Stop-ERP-Trial.bat` stops it, `Delete-Trial-And-Start-Clean.bat` removes it. Nothing else on the PC changes. See its `READ-ME-FIRST.txt`.
- **Read a paper from a photo, with no AI needed.** A new floor tile "Read a paper": take a
  photo of a supplier delivery order, check what was read (doubtful writing is red), fix it
  with big plus and minus buttons or by tapping the right item's picture, then press
  "Make stock-in draft". It makes a DRAFT Purchase Receipt only; the office checks the price and
  submits. The reader is built in (RapidOCR with the PP-OCR models, Apache-2.0) and runs on the
  office PC: no AI, no account, no internet. It reads English, Chinese and Malay; Tamil
  needs a model fetched when the office PC is updated. Handwriting is the weak spot, so
  everything is a draft and doubtful numbers are marked. The AI helper is an optional extra
  (SME AI Settings > Who reads photos). Details and honest limits: `docs/photo-reader.md`.
  To undo: delete the draft stock-ins it made in the desk; nothing else changes.
- **Teach the reader at any time** ("Teach the reader" on the Read a paper screen, and
  automatically when you fix an item or number). Saved as an *SME Handwriting Sample* and
  used to fix every later reading, with either reader. No retraining and no waiting. A supervisor can
  remove a wrong lesson (SME Handwriting Sample list, or `forget`). Last 40 lessons
  are used per writer. To undo: delete the samples.
- GitHub now runs the quick checks (lint, syntax, JSON, shell) on every pull request.

- The setup guide at /start has a new step, "What kind of business is it?", that
  sets up an industry template (food, furniture, chemical) when you press Finish.
  Skip it if unsure. To undo: SME Settings > Industry > Remove template.
- Machines and maintenance and the Production planner now show in the setup
  guide's On/Off list. Off stops their screens and night jobs; data stays.
- New **SME AI Settings** page: choose Off, a Local model (Ollama on a PC in the
  office) or the Claude API. Off by default. Every module must still work with
  it off. Used by modules through `sme_core.ai`.
- The floor app can load screens from other apps (`sme_floor_modules` hook).
- Sandbox and the office PC image now include every app in `apps/`.
  Also fixes a sandbox start-up bug on a fresh database.
To undo: set AI helper to Off; nothing else changes for existing screens.

## 0.3.0 (December 2026): fits any business, not only the first one

- New **setup guide** at `/start` (also **SME Settings > Setup guide**): four
  questions, one per screen. Business name and logo, main colour, starting
  language, and which modules are on. Words in English, Malay and Chinese
  (Malay and Chinese are drafts; Burmese, Nepali and Bengali show English).
- The staff screens now show your business: name and logo on the home screen,
  your colour as the top bar, your name under the phone's app icon. Green,
  blue, orange and red keep their meaning.
- SME Settings has a new **Your business** section and a **What is switched on**
  list. Switching a module off hides its screens and stops its nightly jobs.
  Nothing is deleted.
- Any module made from `module-template/` appears in that list by itself (the
  `sme_modules` hook). New guide `docs/EXTENDING.md` for owners and AI helpers.
- **Check system health** now also reports whether the setup guide was finished.

To undo: install the previous version with `update.sh`. The three new fields
and the module list stay in the database and do no harm.

## 0.2.0 (December 2026): easier to fix, by any AI

- SME Settings has a new **Help** menu: **Check system health** shows what is
  fine and what needs attention, with what to do in plain words.
  **Copy problem report for AI** gives one block of text (versions, checks,
  failed requests, recent errors; passwords, keys, emails and phone numbers
  removed) to paste into any AI assistant.
- A failed request from an outside tool has a **Try again now** button.
- When the system will not open: `deploy/office-pc/problem-report.sh`.
- Rules for every AI tool point to one file (`AGENTS.md`); new guides
  `docs/ARCHITECTURE.md` and `docs/FIXING.md`; `./dev/check.sh` runs every check.

To undo: install the previous version with `update.sh`. No data changes.

## 0.2.0 (Industry templates, December 2026)

- **SME Settings > Industry > Pick a template**: choose Food and meat,
  Furniture making or Chemical processing. You first see everything it will
  add; nothing is saved until you press **Set it up**.
- A template adds units, item groups, machines (workstations), work steps,
  quality checks, sample materials with a **draft** recipe (BOM) and steps
  (routing), a starting rack layout (only if you have no racks yet), and a
  public Note listing the Malaysian rules that usually apply (Food Act, MTIB,
  CLASS/USECHH, scheduled waste and so on) with the agency to ask.
- Machine and step names come with Malay, Chinese, Burmese, Nepali and Bengali
  drafts, to be checked by a native speaker.
- It turns on batch numbers and work steps in ERPNext only if the template
  needs them. Nothing is submitted and no stock or money changes. Running it
  again adds only what is missing.
- New item fields **Chemical hazard**, **Safety Data Sheet** and its date, for
  chemicals, paints and solvents.
- Each template also lists typical machines with recommended check intervals
  (`typical_equipment`), for the equipment and maintenance module.
- Fixed `dev/sandbox.sh` writing a broken `apps.txt` line on first run.

To undo: **Industry > Remove template** deletes what the template made,
except anything you have used (submitted recipes, stock, orders), which stays.
The compliance notes are a checklist, not legal advice.

## 0.1.0 (Phase 1, December 2026)

- New **SME Settings** page: company, warehouses, carton size, order rules,
  plus buttons to create racks from a short list and to bring in customers
  and items from AutoCount Excel listings (check first, then import).
- Racks become warehouses (site / room / rack / level), each level with a
  code like A-1 for its QR label.
- Units PKT and CTN; six staff languages; roles for each outside tool and
  for floor workers and supervisors.
- Extra fields on customers, items, addresses, sales orders and delivery
  notes for the member app, Delivery Planner and AutoCount codes.
- **Integration inbox** and `/api/v1`: every request from an outside tool is
  saved first, never handled twice, and retried if it fails.
- **Floor app** at `/floor`: workers pick their language, tap their photo,
  enter a PIN, and look up what sits on any rack by scanning its label.

To undo: uninstall the app (`bench --site <site> uninstall-app sme_core`)
after a backup. ERPNext's own data is untouched.

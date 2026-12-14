# Changes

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

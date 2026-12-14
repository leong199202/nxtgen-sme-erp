# Changes

## Unreleased

- New **SME AI Settings** page: choose Off, a Local model (Ollama on a PC in the
  office) or the Claude API. Off by default. Every module must still work with
  it off. Used by modules through `sme_core.ai`.
- The floor app can load screens from other apps (`sme_floor_modules` hook).
- Sandbox and the office PC image now include every app in `apps/`.
  Also fixes a sandbox start-up bug on a fresh database.
To undo: set AI helper to Off; nothing else changes for existing screens.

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

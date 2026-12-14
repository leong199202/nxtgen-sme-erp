# Changes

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

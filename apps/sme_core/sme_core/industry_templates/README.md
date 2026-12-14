# Industry templates

One JSON file per kind of factory. The owner picks one on **SME Settings >
Industry > Pick a template**, sees what it will add, then presses **Set it up**.
The code that reads these files is `sme_core/setup/industry.py`.

| File | For |
| --- | --- |
| `food_meat.json` | Sausage, BBQ meat, cold cuts, other chilled or frozen food |
| `furniture.json` | Wooden furniture: rubberwood, panels, MDF |
| `chemical.json` | Blending and filling detergents, cleaners, coatings, adhesives |

## What a template sets up

Nothing in a template is submitted, and no stock or money changes. It only adds
records that are missing, so running it twice is safe.

- `uoms`: extra units (`whole: 1` means no fractions, like Drum).
- `item_groups`: the item tree. `parent` must be another group in the file.
- `workstations`: machines or work areas, `hour_rate` in RM per hour.
- `operations`: work steps, each done at one workstation.
- `quality_checks`: Quality Inspection Templates. Each reading has either
  `min`/`max` (a number to measure) or `value` (a yes/no style answer).
- `items`: sample materials and one finished product. Optional keys: `storage`
  (Dry, Chilled, Frozen), `hazard` (Flammable, Corrosive, Toxic, Oxidiser,
  Irritant, Compressed gas, Environmental hazard), `rate`, `lead_time_days`,
  `shelf_life_days`, `batches`, `per_carton`, `bought`, `sold`,
  `qc_on_receive`, `qc_on_delivery`.
- `boms`: a draft BOM and a Routing for the finished product. `items` are
  `[code, qty]`, `operations` are `[operation, minutes]` for the BOM quantity.
- `racks`: the starting rack layout, same text as the Rack list on SME
  Settings. Only used when the company has no racks yet.
- `compliance`: Malaysian rules, saved as a public Note. Each has `title`,
  `what`, and optionally `who` (which agency to ask) and `link`.
- `typical_equipment`: machines that usually need regular checks, read by the
  equipment and maintenance module: `name`, `kind`, `tasks` of
  `{task, every_days, legal}`. `legal: true` marks checks the law requires.
- `translations`: workstation and operation names in `ms`, `zh`, `my`, `ne`,
  `bn`, saved as Translations with context Workstation or Operation. Keep
  `_status` as a draft until a native speaker has checked them.

## Adding an industry

1. Copy the closest file to `<new_key>.json` and set `key` to the same name.
2. Change the content. Keep names short and in plain words.
3. Run `./dev/sandbox.sh test --module sme_core.tests.test_industry`. The test
   checks every file in this folder and sets each one up on a test company.
4. Add a line to the table above and to `CHANGES.md`.

The compliance lines are a starting checklist, not legal advice. Each one names
the agency to confirm with.

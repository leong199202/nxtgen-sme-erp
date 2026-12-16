# SME Planning (production planner)

A Frappe app on top of ERPNext v16 and `sme_core`. It answers four owner questions on a phone screen at `/plan`, with no AI:

1. **How many can I make** from the stock I have now, per product, and which material runs out first.
2. **What must I order**, and how much (rounded up to the supplier's box size).
3. **By which day** I must order, using each supplier's lead time and a few safety days.
4. **Planned against really made**, and the losses learned from that history, which then correct the next estimates.

| Part | Where |
| --- | --- |
| Arithmetic (no database) | `sme_planning/calc.py` |
| Reading ERPNext, learning from history | `sme_planning/learn.py`, `sme_planning/outlook.py` |
| Screen API | `sme_planning/api.py` |
| Nightly job and morning note | `sme_planning/jobs.py` |
| Owner screen | `sme_planning/public/plan/` served at `/plan` by `sme_planning/page.py` |
| Settings and records | doctypes SME Planning Settings, SME Planned Product |

## How it reads ERPNext

- Recipes come from each product's **default active BOM** (all sub-recipes opened up).
- Stock comes from **Bin** (every warehouse of the company, or one group such as the whole factory).
- Goods already ordered (ordered or requested quantity on Bin) count as arriving.
- Supplier days come from the Item field **Lead Time in Days**; the box size from **Minimum Order Qty**.
- History comes from submitted **Manufacture** stock entries and finished **Work Orders**.

## How it learns

For each material it compares what the factory really took out per good unit with the recipe (usage factor), and for each product what a normal day really gave against the plan (output factor). Few runs move the factor only a little (the plan counts as 3 runs); a typo cannot move it outside 0.5 to 2.0 (usage) or 0.2 to 1.5 (output). The owner can type their own number instead (the "Use this instead" fields).

## Try it

```
./dev/sandbox.sh up
./dev/sandbox.sh shell
bench --site sandbox.localhost execute sme_planning.demo.load
```
then `./dev/sandbox.sh serve`, sign in as Administrator / admin and open `http://127.0.0.1:8000/plan`.

Tests: `./dev/sandbox.sh test --app sme_planning`.

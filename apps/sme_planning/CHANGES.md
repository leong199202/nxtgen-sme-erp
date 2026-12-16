# Changes

## 0.1.0 (December 2026)

What the owner will see:

- A new phone page at **/plan** with three tabs.
  - **To order**: each material that must be bought now or soon, how much to order, the last day to order, how many working days it lasts and how many days the supplier needs. A big button makes a **draft purchase list** in ERPNext (nothing is bought or sent until a person checks it and presses Submit).
  - **Can make**: for each product, how many units the stock allows, about how many days of work that is, and which material runs out first. Tap a product to set the plan for a normal day (plus and minus), see the last 14 days planned against made, and read what the planner learned ("you really make 92% of plan", "chicken 6% more than the recipe").
  - **Materials**: every material with stock, days left and the order-by day. Tap one to set how many days the supplier needs.
- Every night the planner adds new products that have a BOM, learns from real production, and sends the owner a bell note if something must be ordered today or is late.
- New role **SME Planner** and new settings page **SME Planning Settings** (working days a week, plan-ahead days, safety days, where materials are kept, where purchases are delivered).
- Words are in English, Malay and Chinese (machine drafts, marked `draft`). Burmese, Nepali and Bengali show English until a native speaker translates them.

Nothing changes stock, prices or accounts by itself. The only things it writes are its own records, an ERPNext **draft** Material Request when a person presses the button, and an Item's "Lead Time in Days" when a person changes it on the screen.

To undo: `bench --site <site> uninstall-app sme_planning` after a backup. ERPNext's own data is untouched, except any draft purchase lists you made (delete them in ERPNext) and lead times you typed in.

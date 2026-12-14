# SME Equipment (machines and maintenance)

A list of every machine in the factory, with its instruction manual and a care plan.

- **Floor app (phones):** Machines tile on the home screen. A worker sees machine
  photos, taps big **Done** buttons on care jobs, reports "something is wrong",
  and adds a machine by taking two photos (the machine and its label).
- **Office (desk):** `SME Equipment` has buttons for the label, the manual, the
  supplier email and the care plan. `SME Maintenance Log` is the history.
- **AI is optional** (see `SME AI Settings` in sme_core). With AI off:
  type or pick the details, use the search links to find the manual, press
  *Ask the supplier for the manual* to get an email draft, and use
  *Suggest care jobs* for the built-in starter list (`starters.py`).
  With AI on it can read the label photo, search the web for the manual
  (Claude API only) and read care jobs out of the manual PDF.

## Why not ERPNext's Asset Maintenance?

It needs an Asset, and an Asset needs fixed-asset accounts and depreciation.
Many owners keep their accounts in AutoCount, so we keep our own light records.
`SME Equipment.asset` links to an Asset for owners who do use them.

## For other modules

`sme_equipment.planning.machines_down(on_date=None)` returns the machines that
cannot run: `[{equipment, name, status, location, workstation, since}]`.
`SME Equipment.workstation` links to an ERPNext Workstation.
Industry templates: care jobs come from `typical_equipment` in the owner's
industry template when `sme_core.setup.industry` exists, else from `starters.py`.

## Safety rules built in

- Emails are only drafted. The person reads and presses Send (or sends from
  their own email app). Nothing is sent by the system on its own.
- AI never saves a manual link, a care job or a label field by itself without a
  person seeing it: label fields only fill empty boxes and the machine stays
  marked "not checked by the office"; manual links and care jobs are chosen by
  the person.
- Downloading a manual only follows public web addresses (no office network),
  only accepts a real PDF, max 50 MB, and keeps the copy private.
- Photos from phones are checked to be real photos and stored privately.

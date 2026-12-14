# Changes

## 0.1.0 (December 2026)

What the owner will see:

- A new **Machines** tile (orange) on the phone app. Workers see all machines as
  photos, with a red or orange mark when a machine is stopped or a care job is
  late. The tile shows how many need someone.
- Workers can **add a machine** by taking a photo of it and a photo of its label.
  The office then checks the details. New machines are marked "not checked".
- Each machine has a **care plan**: jobs such as "drain the air tank, every day"
  or "yearly inspection (law)". Workers tap **Done**; the next due date moves on
  by itself. **Something is wrong** tells whoever looks after the machine, and a
  stopped machine is marked "Not working" until a repair is recorded.
- In the office (`SME Equipment` page): buttons to read the label photo with AI,
  find the instruction manual (web links always; AI search if the Claude API is
  on), keep a private copy of the manual, **write an email to the supplier** asking
  for the manual (English, Malay or Chinese) that you read and send yourself, and
  **Suggest care jobs** from a built-in list, from your industry template, or
  from the manual.
- `SME Maintenance Log` keeps every job, repair and breakdown, with cost and
  hours stopped.
- Every night: care status is refreshed and the person looking after a machine
  gets a to-do for jobs that are overdue.
- New **SME AI Settings** page (in SME Core): off by default; choose a local
  model in the office or the Claude API. Has a "Test the AI" button.
- The floor app can now load screens from other modules.
- Sandbox and office PC install every app in `apps/` automatically.

Words in Burmese, Nepali, Bengali, Malay and Chinese are drafts until a native
speaker checks them (`_status` in each i18n file).

To undo: `bench --site <site> uninstall-app sme_equipment` after a backup.
Machines and logs are removed; ERPNext's own data is untouched.

# Making the system fit your business

You do not need to copy the code or change it for your own business. There are
three levels, from easiest to most work.

## 1. Settings (no code, anyone)

Open `/start` (or **SME Settings > Setup guide**). It asks four things, one per screen:

1. Business name and logo: shown at the top of the staff screens and under the phone's app icon.
2. Main colour: the bar at the top of every staff screen. Green, blue, orange and
   red keep their meaning (see `DESIGN.md`).
3. Language the staff screens start in.
4. Which modules are on. A module that is off shows no tile and runs no nightly job. Nothing is deleted.

Everything else that depends on your business is a setting too: working days and
safety days (SME Planning Settings), carton size and warehouses (SME Settings),
the industry template (SME Settings > Industry, when installed), racks, units.
If you find a number written in the code that is really your business's choice,
that is a bug: move it to a setting (see "Rules for modules" below).

## 2. Add a module (a helper or an AI agent writes it)

1. Copy `module-template/my_module` to `apps/<your_module>/` and follow its README.
2. In its `hooks.py`, keep the `sme_modules` entry. That is what makes the module
   appear in the setup guide and in SME Settings, with an On/Off switch.
3. In your own code, ask before doing module work:

   ```python
   from sme_core.config import is_enabled
   if not is_enabled("your_module"):
       return
   ```

   Floor screens do the same with `moduleOn("your_module")` exported from `app.js`.
4. Add the app to `deploy/office-pc/Containerfile`, add tests, write `CHANGES.md`.

Ask your AI agent: "Read AGENTS.md and docs/EXTENDING.md, then add a module for
<what I need>." The rules in `AGENTS.md` keep it safe: documents instead of SQL,
settings instead of hard-coded numbers, six languages, no AI required.

## 3. Add a new kind of business

Industry templates (food, furniture, chemical) live in
`apps/sme_core/sme_core/industry_templates/` once that change is merged. Copy the closest one.

## Rules for modules

- A business choice (days, rates, names, warehouses, wording) is a field on a
  settings page with a sensible default. Never a constant in the code.
- Reading settings: `frappe.get_cached_doc("SME Settings")`, or `sme_core.config.brand()`
  for name, colour, logo and language.
- Words on screens go through `i18n/<lang>.json`, all six languages.
- Every nightly job must work with no AI connected.

## How it works (for the agent)

`sme_core/config.py` reads the `sme_modules` hook of every installed app and the
owner's choices in SME Settings (child table `SME Module Switch`).
`after_migrate` adds a row for each new module and never changes an existing
choice. `/start` is served by `sme_core/start/`. `floor.api.app_config` gives the
floor app the name, colour, logo and the list of modules that are on.

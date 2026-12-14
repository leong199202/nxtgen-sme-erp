# Module template

Every new module (dashboard, screen set, connector) is its own small Frappe app
made from this folder. That keeps ERPNext and `sme_core` untouched and makes a
module easy to add or remove.

1. Copy `module-template/my_module` to `apps/<new_name>` and rename every
   `my_module` / `My Module` inside (folder names, `hooks.py`, `pyproject.toml`,
   `modules.txt`, `module.json`).
2. Fill in `module.json`: what the module does, its screens, and which shared
   records it reads or writes.
3. Build it in the sandbox (`./dev/sandbox.sh shell`, then
   `bench --site sandbox.localhost install-app <new_name>` after adding the app
   the same way `dev/sandbox.sh` adds `sme_core`).
4. Add tests in `<new_name>/tests/` and run `./dev/sandbox.sh test`.
5. Write `CHANGES.md` in plain words.
6. Add the app to `deploy/office-pc/Containerfile` (copy the three `sme_core` lines).

Rules: see `AGENTS.md` at the repo root.

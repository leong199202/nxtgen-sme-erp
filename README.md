# NxtGen SME ERP

An easy-to-use, open-source ERP for Malaysian manufacturing SMEs, built on
ERPNext v16. Bought once, run on a PC in the office, looked after by the owner,
and extendable with the owner's own AI agent.

- **Runs on its own.** Daily work uses ERPNext's own rules and scheduler. AI is
  an optional add-on, never required.
- **Made for the people on the floor.** Phone screens with photos, big buttons,
  QR scanning and six languages (Burmese, Nepali, Bengali, Malay, English,
  Chinese) for workers who read little.
- **Owner friendly.** One installer, nightly backups, one-command updates with
  automatic roll-back, and settings pages instead of command lines.
- **Keeps AutoCount.** Customers and items come in from AutoCount listings;
  the AutoCount bridge for invoices comes in the next phase.

![Floor app screens](docs/screenshots/overview.png)

## What is here

| Folder | What |
| --- | --- |
| `apps/sme_core/` | Core app: settings, integration inbox + `/api/v1`, custom fields, AutoCount import, rack tree, floor app |
| `deploy/office-pc/` | Installer, backup, update and restore for the office PC ([guide](deploy/office-pc/README.md)) |
| `dev/` | Throwaway sandbox for development and tests |
| `module-template/` | Starting point for new modules |
| `AGENTS.md` | Rules for AI agents (Claude Code reads it through `CLAUDE.md`) |
| `DESIGN.md` | Design rules for the screens |
| `docs/security.md` | What is exposed where, and how it is protected |
| `HANDOFF.md` | Where the work stands and what comes next |

## Try it on your computer (developers)

Needs Docker.

```
./dev/sandbox.sh up                       # first run takes a few minutes
./dev/sandbox.sh shell                    # then, inside:
bench --site sandbox.localhost execute sme_core.demo.load
exit
./dev/sandbox.sh serve                    # open http://127.0.0.1:8000/floor
./dev/sandbox.sh test                     # run the tests
```

Demo workers (made up): Aung 4826, Sita 5937, Rahim 6048, Siti 7159.
Desk login: Administrator / admin (sandbox only).

## Licence

GPLv3, the same as ERPNext. Fonts: Noto Sans (SIL OFL). Icons: Tabler Icons (MIT).
QR reader: jsQR (Apache 2.0).

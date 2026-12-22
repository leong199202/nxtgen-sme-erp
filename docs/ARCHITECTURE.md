# How NxtGen SME ERP fits together

Read this to find where something lives before you change it.

## The layers

```mermaid
flowchart TB
  subgraph Internet
    MA[Member app] & DP[Delivery Planner]
  end
  subgraph OfficePC["Office PC (Docker, deploy/office-pc)"]
    T[tunnel: Cloudflare] --> GW[api-gateway: nginx<br/>only /api/v1 with a token]
    GW --> FE[frontend: nginx :80]
    FE --> BE[backend: Frappe + ERPNext + sme_core]
    BE --> DB[(MariaDB)] & RC[(redis-cache)] & RQ[(redis-queue)]
    Q[queue-short / queue-long] --> RQ
    S[scheduler] --> RQ
  end
  subgraph Office["Office network"]
    Desk[Office PCs: ERPNext desk] --> FE
    Phones[Floor phones: /floor] --> FE
  end
  MA & DP --> T
  AC[AutoCount PC] -. Phase 2: acbridge CLI .-> GW
```

| Layer | What it is | Who owns the code |
| --- | --- | --- |
| Frappe | Web framework, users, permissions, database layer, scheduler | frappe/frappe (MIT). Never edit. |
| ERPNext | Items, stock, sales, purchases, production, accounts | frappe/erpnext (GPLv3). Never edit. |
| `sme_core` | Our app: everything specific to this product | This repo, `apps/sme_core/` |
| Modules | Future apps made from `module-template/` | This repo, `apps/<name>/` |

## Inside `apps/sme_core/sme_core/`

| Path | What it does | Read first when... |
| --- | --- | --- |
| `hooks.py` | Wires the app into Frappe: install steps, scheduler jobs, `/floor` page, inbox handlers | something "never runs" |
| `setup/install.py` | Custom fields, roles, PKT/CTN units, languages. Runs on install and every `migrate` | a field or role is missing |
| `setup/warehouses.py` | Rack list text to warehouse tree with QR codes | racks look wrong |
| `autocount/importer.py` | AutoCount Debtor / Stock Item listings to Customers / Items | an import skips or misreads rows |
| `sme_core/doctype/sme_settings/` | The settings page and its buttons (`.json` fields, `.py` server, `.js` buttons) | a button misbehaves |
| `sme_core/doctype/integration_inbox/` | Saves, runs once, retries outside-tool requests | an outside tool's request failed |
| `api/v1.py` | `ping`, `submit`, `status`: the only internet-facing API; per-tool role checks | a tool gets "may not call that endpoint" |
| `api/handlers.py` | Built-in inbox handlers | adding a new endpoint |
| `api/users.py` | One API user per tool | rotating a tool's key |
| `sme_core/doctype/sme_floor_worker/` | Floor worker: photo, language, PIN, lockout | a worker cannot sign in |
| `floor/api.py` | Server side of the floor app (sign in, racks, rack stock) | the floor app shows wrong data |
| `floor/renderer.py`, `floor/shell.html` | Serves `/floor` with strict security headers | `/floor` does not load |
| `public/floor/` | The floor app itself: `app.js`, `floor.css`, `i18n/`, `voice/`, `icons.svg`, `sw.js` | changing a screen (read `DESIGN.md`) |
| `config.py` | Business name, colour, logo, language and which modules are on (`sme_modules` hook) | something should differ per business |
| `start/` | The owner's setup guide at `/start` (`api.py`, `renderer.py`); screen in `public/start/` | the first-run guide misbehaves |
| `ocr.py`, `ocr_builtin.py`, `paper.py` | Photo of a paper to a checked draft: built-in reader (RapidOCR, no AI) or the AI helper, lessons people taught, then a DRAFT Purchase Receipt. See `docs/photo-reader.md` | a photo reads wrong or the reader is unavailable |
| `support.py` | Health checks and the problem report | adding a health check |
| `commands.py` | `bench sme-*` commands | scripting a task |
| `demo.py` | Made-up demo data for the sandbox | trying screens |
| `tests/` | All tests | always |

## How a request from an outside tool flows

1. Tool sends `POST /api/method/sme_core.api.v1.submit` with
   `Authorization: token key:secret`, an `endpoint`, a request `key` and a `payload`.
2. `api-gateway` lets only that path through; Frappe checks the key.
3. `v1._check_allowed` checks the tool's role may call that endpoint prefix.
4. `integration_inbox.receive` saves the request (or returns the earlier result
   for the same key), then `process` runs the handler from the
   `sme_inbox_handlers` hook inside a savepoint.
5. Success: status Done with the created document. Failure: changes rolled back,
   status Failed with the error; the scheduler retries every 5 minutes, then Gave up.

## How the floor app works

`/floor` is one page (`floor/shell.html`) that loads `public/floor/app.js`. The
app draws screens from the URL hash (`#/lang`, `#/who`, `#/pin/<id>`, `#/home`,
`#/find`, `#/rack/<code>`) and calls `sme_core.floor.api.*`. Words come from
`i18n/<lang>.json`; sounds from `voice/<lang>/<key>.mp3`. No build step: edit and reload.

## Data the product adds to ERPNext

Custom fields all start with `sme_` (list in `setup/install.py`). New doctypes:
SME Settings, Integration Inbox, SME Floor Worker. Nothing else in ERPNext is changed.

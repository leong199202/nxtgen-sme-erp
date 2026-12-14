# sme_core

The core app of NxtGen SME ERP. Installs on top of ERPNext v16.

| Part | Where | What it does |
| --- | --- | --- |
| SME Settings | `sme_core/doctype/sme_settings` | One plain settings page, with buttons for racks and AutoCount import |
| Integration Inbox + API v1 | `sme_core/doctype/integration_inbox`, `api/v1.py` | Outside tools call `/api/method/sme_core.api.v1.submit`; every call is saved, run once, retried on failure |
| Custom fields, roles, units, languages | `setup/install.py` | Added on install and on every migrate |
| Rack tree | `setup/warehouses.py` | `site / room / rack / levels` text to warehouses with QR codes |
| AutoCount import | `autocount/importer.py` | Debtor and Stock Item listings (Excel/CSV) to Customers and Items |
| Floor app | `floor/`, `public/floor/` | `/floor`: phone screens for workers (language, photo + PIN, find stock by rack) |
| Demo data | `demo.py` | Made-up company, racks, items, stock and workers for the sandbox |

Bench commands: `sme-import-autocount`, `sme-create-racks`, `sme-create-api-user`
(see `commands.py`).

## Calling the API from an outside tool

```
POST /api/method/sme_core.api.v1.submit
Authorization: token <api_key>:<api_secret>
Content-Type: application/json

{"endpoint": "member_app.order_submit", "key": "order-123-v4", "payload": {...}}
```

The reply has `status` (Done, Failed, Gave up), the created document, and the
handler's response. Send the same `key` again to get the same answer without
doing the work twice. `GET .../sme_core.api.v1.status?key=order-123-v4` looks it up.

License: GPLv3 (same as ERPNext).

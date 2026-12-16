"""Industry templates: a one-click starting setup for a kind of factory.

A template is one JSON file in ``sme_core/industry_templates/``. Owners pick it
on SME Settings (Industry template > Check template, then Set it up). It adds:

- units, item groups, workstations, operations and quality checks,
- sample raw materials and a finished product with a draft BOM and routing
  (drafts only: nothing is submitted, no stock or accounts change),
- a starting rack layout, only if the company has no racks yet,
- a "rules to follow in Malaysia" note, visible to everyone in the desk,
- draft translations of workstation and operation names for the floor app.

Running it again only adds what is missing. Every record it creates is listed
in SME Settings, so "Remove template" can take back the parts nobody has used.

To add an industry, copy one JSON file, change it, and run the tests: see
``industry_templates/README.md``.
"""

from __future__ import annotations

import json
from pathlib import Path

TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "industry_templates"
LANGS = ("ms", "zh", "my", "ne", "bn")
HAZARDS = (
	"Flammable",
	"Corrosive",
	"Toxic",
	"Oxidiser",
	"Irritant",
	"Compressed gas",
	"Environmental hazard",
)
STORAGE = ("Dry", "Chilled", "Frozen")
ERPNEXT_WAREHOUSES = {"stores", "work in progress", "finished goods", "goods in transit"}
REQUIRED = ("key", "title", "summary", "item_groups", "workstations", "operations", "items", "compliance")


class TemplateError(ValueError):
	pass


# ---------------------------------------------------------------- reading


def list_templates() -> list[dict]:
	"""Key, title and summary of every template, for the picker."""
	out = []
	for path in sorted(TEMPLATE_DIR.glob("*.json")):
		data = json.loads(path.read_text(encoding="utf-8"))
		out.append({"key": data["key"], "title": data["title"], "summary": data["summary"]})
	return out


def load_template(key: str) -> dict:
	if not key or not key.replace("_", "").isalnum():
		raise TemplateError(f"Unknown industry template: {key!r}")
	path = TEMPLATE_DIR / f"{key}.json"
	if not path.exists():
		raise TemplateError(f"Unknown industry template: {key!r}")
	data = json.loads(path.read_text(encoding="utf-8"))
	validate_template(data)
	return data


def validate_template(t: dict) -> None:
	"""Check a template before anything is written. Raises TemplateError in plain words."""
	missing = [k for k in REQUIRED if not t.get(k)]
	if missing:
		raise TemplateError(f"Template is missing: {', '.join(missing)}")

	groups = {g["name"] for g in t["item_groups"]}
	for g in t["item_groups"]:
		if g.get("parent") and g["parent"] not in groups:
			raise TemplateError(f"Item group {g['name']}: parent {g['parent']} is not in the template")

	stations = {w["name"] for w in t["workstations"]}
	ops = {o["name"] for o in t["operations"]}
	for o in t["operations"]:
		if o["workstation"] not in stations:
			raise TemplateError(
				f"Operation {o['name']}: workstation {o['workstation']} is not in the template"
			)

	checks = {q["name"] for q in t.get("quality_checks", [])}
	for q in t.get("quality_checks", []):
		if not q.get("readings"):
			raise TemplateError(f"Quality check {q['name']} has no readings")
		for r in q["readings"]:
			numeric = "min" in r or "max" in r
			if numeric == ("value" in r):
				raise TemplateError(
					f"Quality check {q['name']}, {r['parameter']}: give min/max or value, not both"
				)

	codes = set()
	clash = groups & {i["name"] for i in t["items"]}
	if clash:
		raise TemplateError(f"An item and an item group share a name: {', '.join(sorted(clash))}")
	for i in t["items"]:
		if i["code"] in codes:
			raise TemplateError(f"Item code {i['code']} is used twice")
		codes.add(i["code"])
		if i["group"] not in groups:
			raise TemplateError(f"Item {i['code']}: group {i['group']} is not in the template")
		if i.get("storage", "Dry") not in STORAGE:
			raise TemplateError(f"Item {i['code']}: storage must be one of {', '.join(STORAGE)}")
		if i.get("hazard") and i["hazard"] not in HAZARDS:
			raise TemplateError(f"Item {i['code']}: hazard must be one of {', '.join(HAZARDS)}")
		for field in ("qc_on_receive", "qc_on_delivery"):
			if i.get(field) and i[field] not in checks:
				raise TemplateError(f"Item {i['code']}: quality check {i[field]} is not in the template")

	for b in t.get("boms", []):
		if b["item"] not in codes:
			raise TemplateError(f"BOM for {b['item']}: that item is not in the template")
		for code, qty in b["items"]:
			if code not in codes:
				raise TemplateError(f"BOM for {b['item']}: material {code} is not in the template")
			if qty <= 0:
				raise TemplateError(f"BOM for {b['item']}: quantity of {code} must be above 0")
		for op, mins in b.get("operations", []):
			if op not in ops:
				raise TemplateError(f"BOM for {b['item']}: operation {op} is not in the template")
			if mins <= 0:
				raise TemplateError(f"BOM for {b['item']}: time for {op} must be above 0")

	if t.get("racks"):
		from sme_core.setup.warehouses import RackSpecError, parse_rack_spec

		try:
			plan = parse_rack_spec(t["racks"])
		except RackSpecError as e:
			raise TemplateError(f"Racks: {e}") from None
		# ERPNext makes these warehouses for every company; a room with the same name clashes.
		for line in plan.lines:
			for label in (line.site, line.room):
				if label.lower() in ERPNEXT_WAREHOUSES:
					raise TemplateError(
						f"Racks line {line.line_no}: '{label}' is taken by ERPNext, use another name"
					)

	for e in t.get("typical_equipment", []):
		if not e.get("name") or not e.get("tasks"):
			raise TemplateError("Each typical_equipment entry needs a name and tasks")
		for c in e["tasks"]:
			if not c.get("task") or int(c.get("every_days", 0)) <= 0:
				raise TemplateError(f"Equipment {e['name']}: each task needs words and every_days above 0")

	words = {w["name"] for w in t["workstations"]} | ops
	for lang, table in (t.get("translations") or {}).items():
		if lang.startswith("_"):
			continue
		if lang not in LANGS:
			raise TemplateError(f"Translations: unknown language {lang}")
		unknown = set(table) - words
		if unknown:
			raise TemplateError(
				f"Translations ({lang}) for words not in the template: {', '.join(sorted(unknown))}"
			)


# ---------------------------------------------------------------- writing


class _Run:
	"""Collects what was (or would be) created, and skips what is already there."""

	def __init__(self, dry_run: bool):
		self.dry_run = dry_run
		self.created: list[str] = []
		self.existing: list[str] = []
		self.skipped: list[str] = []
		self.log: list[list[str]] = []  # [doctype, name] of real records, for undo

	def make(self, doctype: str, name: str, doc: dict, exists_filters=None, label: str | None = None) -> str:
		import frappe

		label = label or f"{doctype}: {name}"
		found = frappe.db.exists(doctype, exists_filters or name)
		if found:
			self.existing.append(label)
			return found if isinstance(found, str) else name
		if self.dry_run:
			self.created.append(label)
			return name
		new = frappe.get_doc({"doctype": doctype, **doc}).insert()
		self.created.append(label)
		self.log.append([doctype, new.name])
		return new.name


def apply_template(key: str, company: str, dry_run: bool = True) -> dict:
	"""Set up ``key`` for ``company``. With dry_run, only report what would happen."""
	import frappe

	t = load_template(key)
	if not company:
		frappe.throw("Pick the Company first, then save.")
	if not frappe.db.exists("Company", company):
		frappe.throw(f"Company {company} does not exist yet. Finish the ERPNext setup first.")
	run = _Run(dry_run)

	for u in t.get("uoms", []):
		run.make(
			"UOM",
			u["name"],
			{"uom_name": u["name"], "must_be_whole_number": int(u.get("whole", 0)), "enabled": 1},
		)

	# Parents first: the template lists them in order, but be safe.
	pending = list(t["item_groups"])
	while pending:
		progressed = False
		for g in list(pending):
			parent = g.get("parent") or "All Item Groups"
			if parent != "All Item Groups" and not (frappe.db.exists("Item Group", parent) or dry_run):
				continue
			is_group = any(x.get("parent") == g["name"] for x in t["item_groups"])
			run.make(
				"Item Group",
				g["name"],
				{"item_group_name": g["name"], "parent_item_group": parent, "is_group": int(is_group)},
			)
			pending.remove(g)
			progressed = True
		if not progressed:
			frappe.throw(f"Could not place item groups: {', '.join(g['name'] for g in pending)}")

	for w in t["workstations"]:
		run.make(
			"Workstation",
			w["name"],
			{
				"workstation_name": w["name"],
				"production_capacity": int(w.get("capacity", 1)),
				"hour_rate": float(w.get("hour_rate", 0)),
				"description": w.get("description", ""),
			},
		)

	for o in t["operations"]:
		run.make(
			"Operation",
			o["name"],
			{"name": o["name"], "workstation": o["workstation"], "description": o.get("description", "")},
		)

	for q in t.get("quality_checks", []):
		for r in q["readings"]:
			run.make(
				"Quality Inspection Parameter",
				r["parameter"],
				{"parameter": r["parameter"], "description": r.get("help", "")},
			)
		rows = []
		for r in q["readings"]:
			row = {"specification": r["parameter"]}
			if "value" in r:
				row["value"] = r["value"]
			else:
				row.update({"numeric": 1, "min_value": r.get("min", 0), "max_value": r.get("max", 0)})
			rows.append(row)
		run.make(
			"Quality Inspection Template",
			q["name"],
			{"quality_inspection_template_name": q["name"], "item_quality_inspection_parameter": rows},
		)

	# ERPNext keeps these switches off until asked. Batch numbers let you trace and
	# recall a lot; operations let a BOM list its work steps and make job cards.
	switches = []
	if any(i.get("batches") for i in t["items"]):
		switches.append(("Stock Settings", "enable_serial_and_batch_no_for_item", "turn on batch numbers"))
	if any(b.get("operations") for b in t.get("boms", [])):
		switches.append(
			("Manufacturing Settings", "enable_operations_and_job_cards", "turn on work steps and job cards")
		)
	for doctype, field, words in switches:
		if frappe.get_meta(doctype).has_field(field) and not frappe.db.get_single_value(doctype, field):
			run.created.append(f"{doctype}: {words}")
			if not dry_run:
				settings = frappe.get_single(doctype)
				settings.set(field, 1)
				settings.save()

	for i in t["items"]:
		doc = {
			"item_code": i["code"],
			"item_name": i["name"],
			"item_group": i["group"],
			"stock_uom": i["uom"],
			"is_stock_item": 1,
			"include_item_in_manufacturing": 1,
			"is_purchase_item": int(i.get("bought", 1)),
			"is_sales_item": int(i.get("sold", 0)),
			"valuation_rate": float(i.get("rate", 0)),
			"lead_time_days": int(i.get("lead_time_days", 0)),
			"shelf_life_in_days": int(i.get("shelf_life_days", 0)),
			"has_batch_no": int(i.get("batches", 0)),
			"sme_storage": i.get("storage", "Dry"),
			"sme_hazard": i.get("hazard") or None,
			"description": i.get("description") or i["name"],
		}
		if i.get("batches"):
			doc["create_new_batch"] = 1
		if i.get("per_carton"):
			doc["sme_packets_per_carton"] = int(i["per_carton"])
			doc["uoms"] = [{"uom": "CTN", "conversion_factor": int(i["per_carton"])}]
		if i.get("qc_on_receive"):
			doc.update(
				{"inspection_required_before_purchase": 1, "quality_inspection_template": i["qc_on_receive"]}
			)
		if i.get("qc_on_delivery"):
			doc.update(
				{"inspection_required_before_delivery": 1, "quality_inspection_template": i["qc_on_delivery"]}
			)
		run.make("Item", i["code"], doc, label=f"Item: {i['code']} {i['name']}")

	rates = {i["code"]: float(i.get("rate", 0)) for i in t["items"]}
	uoms = {i["code"]: i["uom"] for i in t["items"]}
	stations = {o["name"]: o["workstation"] for o in t["operations"]}
	for b in t.get("boms", []):
		ops = [
			{"operation": op, "workstation": stations[op], "time_in_mins": mins}
			for op, mins in b.get("operations", [])
		]
		routing = None
		if ops:
			routing = run.make(
				"Routing", f"{b['item']} steps", {"routing_name": f"{b['item']} steps", "operations": ops}
			)
		# One template BOM per item and company; an owner's own BOMs are left alone.
		run.make(
			"BOM",
			f"draft BOM for {b['item']}",
			{
				"item": b["item"],
				"company": company,
				"quantity": b["quantity"],
				"rm_cost_as_per": "Valuation Rate",
				"with_operations": int(bool(ops)),
				"routing": routing if not dry_run else None,
				"operations": ops,
				"items": [
					{"item_code": c, "qty": q, "uom": uoms[c], "rate": rates[c]} for c, q in b["items"]
				],
				"description": b.get("note", ""),
			},
			exists_filters={"item": b["item"], "company": company, "docstatus": ("<", 2)},
			label=f"BOM (draft): {b['item']} x {b['quantity']}",
		)

	if t.get("racks"):
		if frappe.db.exists("Warehouse", {"company": company, "sme_rack_code": ("is", "set")}):
			run.skipped.append("Racks: this company already has racks, so the template layout was not added.")
		else:
			from sme_core.setup.warehouses import create_rack_tree

			report = create_rack_tree(t["racks"], company, dry_run=dry_run)
			run.created += [f"Warehouse: {n}" for n in report["created"]]
			run.existing += [f"Warehouse: {n}" for n in report["existing"]]
			if not dry_run:
				run.log += [["Warehouse", n] for n in report["created"]]

	note_title = f"{t['title']}: rules to follow in Malaysia"
	run.make(
		"Note",
		note_title,
		{"title": note_title, "public": 1, "content": compliance_html(t)},
		exists_filters={"title": note_title},
		label=f"Note: {note_title}",
	)

	# A context keeps these from changing the same word elsewhere in ERPNext
	# ("Filter" the operation is not the "Filter" button). Screens ask for them
	# with frappe._(name, context="Workstation") or context="Operation".
	contexts = {w["name"]: "Workstation" for w in t["workstations"]}
	contexts.update({o["name"]: "Operation" for o in t["operations"]})
	for lang, table in (t.get("translations") or {}).items():
		if lang.startswith("_") or not frappe.db.exists("Language", lang):
			continue
		for source, text in table.items():
			ctx = contexts[source]
			run.make(
				"Translation",
				f"{lang}: {source}",
				{
					"language": lang,
					"source_text": source,
					"context": ctx,
					"translated_text": text,
					"contribution_status": "Pending",
				},
				exists_filters={"language": lang, "source_text": source, "context": ctx},
				label=f"Translation ({lang}): {source}",
			)

	return {
		"template": t["title"],
		"dry_run": dry_run,
		"created": run.created,
		"existing": run.existing,
		"skipped": run.skipped,
		"log": run.log,
	}


def compliance_html(t: dict) -> str:
	from html import escape

	parts = [
		f"<p><b>{escape(t['title'])}</b>: a checklist of Malaysian rules that usually apply. "
		"It is a starting point, not legal advice. Laws change: check with the agency named on each line.</p><ol>"
	]
	for c in t["compliance"]:
		line = f"<li><b>{escape(c['title'])}</b>. {escape(c['what'])}"
		if c.get("who"):
			line += f" <i>Ask: {escape(c['who'])}.</i>"
		if c.get("link"):
			line += f' <a href="{escape(c["link"])}">More</a>'
		parts.append(line + "</li>")
	parts.append("</ol>")
	if t.get("typical_equipment"):
		parts.append("<p><b>Machines that usually need regular checks</b></p><ul>")
		for e in t["typical_equipment"]:
			checks = "; ".join(
				f"{c['task']} (every {c['every_days']} days{', required by law' if c.get('legal') else ''})"
				for c in e["tasks"]
			)
			parts.append(f"<li><b>{escape(e['name'])}</b>: {escape(checks)}</li>")
		parts.append("</ul>")
	return "".join(parts)


# Delete newest first, so a BOM goes before its items and an item before its group.
UNDO_ORDER = [
	"Translation",
	"Note",
	"BOM",
	"Routing",
	"Item",
	"Quality Inspection Template",
	"Quality Inspection Parameter",
	"Operation",
	"Workstation",
	"Warehouse",
	"Item Group",
	"UOM",
]


def remove_template(log: list[list[str]]) -> dict:
	"""Take back what a template created, except anything already in use."""
	import frappe

	removed, kept = [], []
	ordered = sorted(reversed(log), key=lambda r: UNDO_ORDER.index(r[0]) if r[0] in UNDO_ORDER else 99)
	for doctype, name in ordered:
		if not frappe.db.exists(doctype, name):
			continue
		if doctype == "BOM" and frappe.db.get_value("BOM", name, "docstatus") != 0:
			kept.append(f"{doctype}: {name} (submitted, so it stays)")
			continue
		try:
			frappe.delete_doc(doctype, name)
			removed.append(f"{doctype}: {name}")
		except (frappe.LinkExistsError, frappe.ValidationError) as e:
			frappe.clear_messages()
			kept.append(f"{doctype}: {name} (in use: {frappe.utils.strip_html(str(e))[:120]})")
	return {"removed": removed, "kept": kept}

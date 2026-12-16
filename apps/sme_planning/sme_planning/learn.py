"""Keeps the planned products in step with ERPNext and learns real losses.

Nothing here changes stock, prices or accounts. It only reads BOMs, Work Orders
and Manufacture stock entries, and saves our own SME Planned Product records.
"""

from __future__ import annotations

import frappe
from frappe.utils import add_days, flt, getdate, now_datetime, today

from sme_planning.calc import OUTPUT_LIMITS, USAGE_LIMITS, learned_factor


def settings():
	return frappe.get_cached_doc("SME Planning Settings")


def default_bom(item_code: str) -> str | None:
	bom = frappe.db.get_value("Item", item_code, "default_bom")
	if bom and frappe.db.get_value("BOM", bom, "is_active") and frappe.db.get_value("BOM", bom, "docstatus") == 1:
		return bom
	return frappe.db.get_value(
		"BOM", {"item": item_code, "is_active": 1, "is_default": 1, "docstatus": 1}, "name"
	)


def recipe(bom: str | None) -> list[dict]:
	"""Raw materials for ONE finished unit, all levels of sub-recipes opened up."""
	if not bom:
		return []
	quantity = flt(frappe.db.get_value("BOM", bom, "quantity")) or 1.0
	rows = frappe.get_all(
		"BOM Explosion Item",
		filters={"parent": bom, "parenttype": "BOM"},
		fields=["item_code", "stock_qty", "stock_uom"],
		order_by="idx asc",
	)
	merged: dict[str, dict] = {}
	for r in rows:
		m = merged.setdefault(r.item_code, {"material": r.item_code, "per_unit": 0.0, "uom": r.stock_uom})
		m["per_unit"] += flt(r.stock_qty) / quantity
	return list(merged.values())


def refresh_materials(doc) -> bool:
	"""Rebuild the materials table from the recipe, keeping learned numbers and overrides."""
	bom = doc.bom or default_bom(doc.item_code)
	lines = recipe(bom)
	old = {row.material: row for row in doc.materials}
	new = [(line["material"], line) for line in lines]
	if [m for m, _ in new] == list(old) and all(
		abs(flt(old[m].per_unit) - line["per_unit"]) < 1e-9 for m, line in new
	):
		return False
	doc.set("materials", [])
	for material, line in new:
		prev = old.get(material)
		doc.append(
			"materials",
			{
				"material": material,
				"per_unit": line["per_unit"],
				"uom": line["uom"],
				"usage_factor": prev.usage_factor if prev else 1.0,
				"samples": prev.samples if prev else 0,
				"usage_override": prev.usage_override if prev else 0,
			},
		)
	return True


def sync_products() -> list[str]:
	"""Every stock item with an active default BOM becomes a planned product (once)."""
	added = []
	boms = frappe.get_all(
		"BOM", filters={"is_active": 1, "is_default": 1, "docstatus": 1}, fields=["item"], distinct=True
	)
	for b in boms:
		if frappe.db.exists("SME Planned Product", b.item):
			continue
		if frappe.db.get_value("Item", b.item, "disabled"):
			continue
		doc = frappe.new_doc("SME Planned Product")
		doc.item_code = b.item
		doc.enabled = 1
		refresh_materials(doc)
		doc.insert(ignore_permissions=True)
		added.append(doc.name)
	return added


def production_history(item_code: str, since) -> list[dict]:
	"""Submitted Manufacture entries for this product: good units made and material really used."""
	entries = frappe.get_all(
		"Stock Entry",
		filters={"purpose": "Manufacture", "docstatus": 1, "posting_date": (">=", since)},
		fields=["name", "posting_date", "work_order"],
		order_by="posting_date asc",
	)
	if not entries:
		return []
	names = [e.name for e in entries]
	rows = frappe.get_all(
		"Stock Entry Detail",
		filters={"parent": ("in", names)},
		fields=["parent", "item_code", "transfer_qty", "s_warehouse", "t_warehouse", "is_finished_item"],
	)
	by_entry: dict[str, dict] = {e.name: {"date": getdate(e.posting_date), "made": 0.0, "used": {}} for e in entries}
	for r in rows:
		e = by_entry[r.parent]
		if r.is_finished_item and r.item_code == item_code:
			e["made"] += flt(r.transfer_qty)
		elif r.s_warehouse and not r.t_warehouse:
			e["used"][r.item_code] = e["used"].get(r.item_code, 0.0) + flt(r.transfer_qty)
	return [dict(entry=k, **v) for k, v in by_entry.items() if v["made"] > 0]


def planned_runs(item_code: str, since) -> list[dict]:
	"""Finished Work Orders: what was planned and what was really made."""
	return frappe.get_all(
		"Work Order",
		filters={
			"production_item": item_code,
			"docstatus": 1,
			"status": ("in", ["Completed", "Stopped", "Closed"]),
			"planned_start_date": (">=", since),
		},
		fields=["name", "qty", "produced_qty"],
	)


def learn_product(doc, since) -> None:
	history = production_history(doc.item_code, since)

	# Material: really used per good unit, against the recipe.
	notes = []
	for row in doc.materials:
		made = sum(h["made"] for h in history if row.material in h["used"])
		used = sum(h["used"].get(row.material, 0.0) for h in history)
		samples = sum(1 for h in history if row.material in h["used"])
		observed = used / (made * flt(row.per_unit)) if made and flt(row.per_unit) else None
		row.usage_factor = learned_factor(observed, samples, USAGE_LIMITS)
		row.samples = samples
		real = flt(row.usage_override) or row.usage_factor
		if samples and abs(real - 1) >= 0.02:
			name = row.material_name or row.material
			pct = round(abs(real - 1) * 100)
			notes.append(f"{name}: {pct}% {'more' if real > 1 else 'less'} than the recipe.")

	# Output: from finished Work Orders if there are any, else from daily output.
	runs = planned_runs(doc.item_code, since)
	planned = sum(flt(r.qty) for r in runs)
	if runs and planned:
		observed = sum(flt(r.produced_qty) for r in runs) / planned
		samples = len(runs)
	else:
		days: dict = {}
		for h in history:
			days[h["date"]] = days.get(h["date"], 0.0) + h["made"]
		samples = len(days)
		observed = (sum(days.values()) / samples / flt(doc.units_per_day)) if samples and flt(doc.units_per_day) else None
	doc.output_factor = learned_factor(observed, samples, OUTPUT_LIMITS)
	doc.output_samples = samples
	real_out = flt(doc.output_override) or doc.output_factor
	head = []
	if samples and abs(real_out - 1) >= 0.02:
		head.append(f"You really make {round(real_out * 100)}% of the plan on a normal day.")
	if not history and not runs:
		head.append("No production recorded yet, so the plan is used as it is.")
	doc.learn_note = " ".join(head + notes) or "What you really make matches the plan."
	doc.last_learned = now_datetime()


def learn_all() -> int:
	since = add_days(today(), -int(settings().learn_days or 60))
	count = 0
	for name in frappe.get_all("SME Planned Product", filters={"enabled": 1}, pluck="name"):
		doc = frappe.get_doc("SME Planned Product", name)
		refresh_materials(doc)
		learn_product(doc, since)
		doc.flags.ignore_permissions = True
		doc.save()
		count += 1
	return count

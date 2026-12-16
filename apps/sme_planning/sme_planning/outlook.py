"""Builds everything the /plan screen and the morning note show, from live ERPNext data."""

from __future__ import annotations

from datetime import date

import frappe
from frappe.utils import add_days, flt, getdate, today

from sme_planning import calc
from sme_planning.learn import production_history, settings

STATUS_ORDER = {"late": 0, "today": 1, "soon": 2, "ok": 3, "unused": 4}


def _company() -> str | None:
	s = settings()
	return (
		s.company
		or frappe.db.get_single_value("SME Settings", "company")
		or frappe.defaults.get_user_default("Company")
		or frappe.db.get_single_value("Global Defaults", "default_company")
	)


def material_warehouses() -> list[str] | None:
	"""The warehouses whose stock counts. None means every warehouse of the company."""
	s = settings()
	root = s.material_warehouse
	company = _company()
	if not root:
		if not company:
			return None
		return frappe.get_all("Warehouse", filters={"company": company, "is_group": 0}, pluck="name")
	lft, rgt = frappe.db.get_value("Warehouse", root, ["lft", "rgt"])
	return frappe.get_all(
		"Warehouse", filters={"lft": (">=", lft), "rgt": ("<=", rgt), "is_group": 0}, pluck="name"
	)


def stock_levels(items: list[str]) -> dict[str, dict]:
	if not items:
		return {}
	filters = {"item_code": ("in", items)}
	warehouses = material_warehouses()
	if warehouses is not None:
		filters["warehouse"] = ("in", warehouses or [""])
	out: dict[str, dict] = {i: {"stock": 0.0, "incoming": 0.0} for i in items}
	for b in frappe.get_all(
		"Bin", filters=filters, fields=["item_code", "actual_qty", "ordered_qty", "indented_qty"]
	):
		out[b.item_code]["stock"] += flt(b.actual_qty)
		out[b.item_code]["incoming"] += flt(b.ordered_qty) + flt(b.indented_qty)
	return out


def _products(only: list[str] | None = None) -> list:
	filters = {"enabled": 1}
	if only:
		filters["name"] = ("in", only)
	return [frappe.get_doc("SME Planned Product", n) for n in frappe.get_all("SME Planned Product", filters=filters, pluck="name", order_by="item_name asc")]


def _to_calc(doc) -> calc.Product:
	return calc.Product(
		item_code=doc.item_code,
		units_per_day=flt(doc.units_per_day),
		output_factor=flt(doc.output_override) or flt(doc.output_factor) or 1.0,
		lines=[
			calc.Line(row.material, flt(row.per_unit), flt(row.usage_override) or flt(row.usage_factor) or 1.0)
			for row in doc.materials
		],
	)


def _iso(d) -> str | None:
	return d.isoformat() if isinstance(d, date) else None


def history_days(item_code: str, days: int = 14) -> list[dict]:
	since = add_days(today(), -(days - 1))
	made: dict = {}
	for h in production_history(item_code, since):
		made[h["date"]] = made.get(h["date"], 0.0) + h["made"]
	out = []
	for i in range(days):
		d = getdate(add_days(since, i))
		out.append({"date": d.isoformat(), "made": made.get(d, 0.0)})
	return out


def build(on: date | None = None) -> dict:
	on = getdate(on or today())
	s = settings()
	wdpw = int(s.working_days_per_week or 6)
	horizon = int(s.horizon_days or 10)
	safety = int(s.safety_days if s.safety_days is not None else 2)
	default_lead = flt(s.default_lead_time_days or 7)

	docs = _products()
	products = [_to_calc(d) for d in docs]
	material_codes = sorted({line.material for p in products for line in p.lines})
	levels = stock_levels(material_codes)
	info = {
		i.name: i
		for i in frappe.get_all(
			"Item",
			filters={"name": ("in", material_codes or [""])},
			fields=["name", "item_name", "image", "stock_uom", "lead_time_days", "min_order_qty"],
		)
	}
	materials = {
		code: calc.Material(
			item_code=code,
			stock=levels.get(code, {}).get("stock", 0.0),
			incoming=levels.get(code, {}).get("incoming", 0.0),
			lead_time_days=flt(info[code].lead_time_days) if code in info and info[code].lead_time_days else default_lead,
			min_order_qty=flt(info[code].min_order_qty) if code in info else 0.0,
		)
		for code in material_codes
	}
	use = calc.daily_use(products)

	material_rows = []
	for code in material_codes:
		m = materials[code]
		o = calc.material_outlook(m, use.get(code, 0.0), on, horizon, safety, wdpw)
		i = info.get(code) or frappe._dict()
		material_rows.append(
			{
				"item_code": code,
				"name": i.item_name or code,
				"image": i.image,
				"uom": i.stock_uom,
				"stock": m.stock,
				"incoming": m.incoming,
				"lead_time_days": m.lead_time_days,
				"lead_time_set": bool(i.lead_time_days),
				"use_per_day": o["use_per_day"],
				"days_left": o["days_left"],
				"runs_out_on": _iso(o["runs_out_on"]),
				"order_by": _iso(o["order_by"]),
				"days_to_order": (o["order_by"] - on).days if o["order_by"] else None,
				"status": o["status"],
				"order_qty": o["order_qty"],
				"used_by": [d.item_name or d.item_code for d in docs if any(r.material == code for r in d.materials)],
			}
		)
	material_rows.sort(key=lambda r: (STATUS_ORDER[r["status"]], r["days_to_order"] if r["days_to_order"] is not None else 10**6, r["name"]))

	product_rows = []
	names = {r["item_code"]: r["name"] for r in material_rows}
	for doc, p in zip(docs, products):
		units, limit = calc.can_make(p, materials)
		per_day = p.expected_per_day
		hist = history_days(doc.item_code)
		made_14 = sum(h["made"] for h in hist)
		production_days = sum(1 for h in hist if h["made"] > 0)
		product_rows.append(
			{
				"item_code": doc.item_code,
				"name": doc.item_name or doc.item_code,
				"image": doc.image,
				"uom": frappe.db.get_value("Item", doc.item_code, "stock_uom"),
				"units_per_day": flt(doc.units_per_day),
				"expected_per_day": round(per_day, 2),
				"output_factor": p.output_factor,
				"output_learned": not flt(doc.output_override),
				"output_samples": doc.output_samples or 0,
				"can_make": units,
				"days_of_work": round(units / per_day, 1) if per_day else None,
				"limit": limit,
				"limit_name": names.get(limit, limit),
				"has_recipe": bool(p.lines),
				"learn_note": doc.learn_note,
				"history": hist,
				"made_14": made_14,
				"planned_14": flt(doc.units_per_day) * production_days,
				"production_days_14": production_days,
				"materials": [
					{
						"item_code": line.material,
						"name": names.get(line.material, line.material),
						"per_unit": line.per_unit,
						"usage_factor": line.usage_factor,
					}
					for line in p.lines
				],
			}
		)

	return {
		"date": on.isoformat(),
		"working_days_per_week": wdpw,
		"horizon_days": horizon,
		"safety_days": safety,
		"last_run": str(s.last_run) if s.last_run else None,
		"products": product_rows,
		"materials": material_rows,
		"to_order": [r for r in material_rows if r["status"] in ("late", "today", "soon")],
	}

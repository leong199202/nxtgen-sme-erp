"""Made-up planning data for the sandbox: materials, recipes, stock and 14 days of production.

    bench --site sandbox.localhost execute sme_planning.demo.load

Loads sme_core's demo first. Never run this on a real company's site.
"""

import frappe
from frappe.utils import add_days, today

from sme_core import demo as core_demo

COMPANY = core_demo.COMPANY

MATERIALS = [
	# code, name, uom, lead time days, min order qty, rate, stock left today
	("DEMO-RM-CHK", "Chicken thigh meat", "Kg", 3, 0, 9.5, 900),
	("DEMO-RM-PORK", "Pork shoulder", "Kg", 4, 0, 14.0, 260),
	("DEMO-RM-SPICE", "Sausage spice mix", "Kg", 10, 5, 22.0, 31),
	("DEMO-RM-CASING", "Collagen casing", "Meter", 14, 500, 0.6, 9000),
	("DEMO-RM-BAG", "Vacuum bag 500 g", "Nos", 7, 1000, 0.12, 6500),
	("DEMO-RM-CAN", "Can 340 g", "Nos", 21, 2000, 0.35, 5200),
]

RECIPES = {
	# product: (units per day planned, [(material, qty per unit)], real usage loss, real output share)
	"DEMO-CS500": (400, [("DEMO-RM-CHK", 0.46), ("DEMO-RM-SPICE", 0.02), ("DEMO-RM-CASING", 1.2), ("DEMO-RM-BAG", 1)],
		{"DEMO-RM-CHK": 1.07, "DEMO-RM-CASING": 1.04}, 0.9),
	"DEMO-LM340": (300, [("DEMO-RM-PORK", 0.33), ("DEMO-RM-SPICE", 0.01), ("DEMO-RM-CAN", 1)],
		{"DEMO-RM-PORK": 1.03, "DEMO-RM-CAN": 1.01}, 0.96),
}

DAYS = 14


def _wh(code):
	return frappe.db.get_value("Warehouse", {"sme_rack_code": code, "company": COMPANY}, "name")


def _qty(qty, uom):
	"""Counted things (bags, cans) come in whole numbers."""
	return round(qty) if uom == "Nos" else round(qty, 3)


def _working_days():
	"""The last DAYS days that are not Sundays, oldest first."""
	days, back = [], 1
	while len(days) < DAYS:
		d = add_days(today(), -back)
		if frappe.utils.getdate(d).weekday() != 6:
			days.append(d)
		back += 1
	return list(reversed(days))


def _planning_settings():
	planning = frappe.get_doc("SME Planning Settings")
	planning.company = COMPANY
	planning.purchase_warehouse = _wh("D-1")
	planning.save()


def load():
	core_demo.load()
	frappe.set_user("Administrator")
	if frappe.db.exists("Stock Entry", {"remarks": "sme planning demo"}):
		_planning_settings()
		frappe.db.commit()
		print("Planning demo already loaded.")
		return

	for code, name, uom, lead, moq, _rate, _left in MATERIALS:
		if not frappe.db.exists("UOM", uom):
			frappe.get_doc({"doctype": "UOM", "uom_name": uom}).insert()
		if not frappe.db.exists("Item", code):
			frappe.get_doc(
				{
					"doctype": "Item",
					"item_code": code,
					"item_name": name,
					"item_group": "All Item Groups",
					"stock_uom": uom,
					"is_stock_item": 1,
					"is_purchase_item": 1,
					"lead_time_days": lead,
					"min_order_qty": moq,
					"sme_storage": "Dry" if uom != "Kg" else "Chilled",
				}
			).insert()

	for product, (_per_day, lines, _loss, _share) in RECIPES.items():
		if frappe.db.get_value("BOM", {"item": product, "is_default": 1, "docstatus": 1}):
			continue
		bom = frappe.get_doc(
			{
				"doctype": "BOM",
				"item": product,
				"company": COMPANY,
				"quantity": 1,
				"is_active": 1,
				"is_default": 1,
				"rm_cost_as_per": "Valuation Rate",
				"items": [{"item_code": m, "qty": q} for m, q in lines],
			}
		)
		bom.insert()
		bom.submit()

	# What the history will use up, so today's stock ends at the "stock left" column.
	days = _working_days()
	plan = []
	consumed = {m[0]: 0.0 for m in MATERIALS}
	for i, d in enumerate(days):
		for product, (per_day, lines, loss, share) in RECIPES.items():
			# Real days wobble a little around the usual share of the plan.
			made = round(per_day * share * (1 + ((i * 7 + len(product)) % 5 - 2) / 100))
			plan.append((d, product, made))
			for m, q in lines:
				consumed[m] += made * q * loss.get(m, 1.0)

	store = _wh("D-1")
	receipt = frappe.get_doc(
		{
			"doctype": "Stock Entry",
			"stock_entry_type": "Material Receipt",
			"company": COMPANY,
			"remarks": "sme planning demo",
			"set_posting_time": 1,
			"posting_date": add_days(days[0], -1),
			"posting_time": "07:00:00",
			"items": [
				{"item_code": code, "qty": _qty(left + consumed[code], uom), "t_warehouse": store, "basic_rate": rate}
				for code, _n, uom, _l, _m, rate, left in MATERIALS
			],
		}
	)
	receipt.insert()
	receipt.submit()

	fg = _wh("A-1")
	for d, product, made in plan:
		bom = frappe.db.get_value("BOM", {"item": product, "is_default": 1, "docstatus": 1})
		se = frappe.new_doc("Stock Entry")
		se.update(
			{
				"stock_entry_type": "Manufacture",
				"purpose": "Manufacture",
				"company": COMPANY,
				"from_bom": 1,
				"bom_no": bom,
				"use_multi_level_bom": 1,
				"fg_completed_qty": made,
				"from_warehouse": store,
				"to_warehouse": fg,
				"set_posting_time": 1,
				"posting_date": d,
				"posting_time": "17:00:00",
				"remarks": "sme planning demo",
			}
		)
		se.get_items()
		loss = RECIPES[product][2]
		for row in se.items:
			if row.s_warehouse and row.item_code in loss:
				row.qty = _qty(row.qty * loss[row.item_code], row.stock_uom)
		se.insert()
		se.submit()

	_planning_settings()
	from sme_planning.jobs import nightly

	nightly()
	for product, (per_day, *_rest) in RECIPES.items():
		doc = frappe.get_doc("SME Planned Product", product)
		doc.units_per_day = per_day
		doc.save()
	nightly()
	frappe.db.commit()
	print(f"Planning demo loaded: {len(MATERIALS)} materials, {len(RECIPES)} recipes, {len(plan)} production runs.")

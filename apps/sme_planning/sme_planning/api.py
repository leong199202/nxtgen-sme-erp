"""Server side of the owner's planning screen (/plan). Office network only."""

from __future__ import annotations

import frappe
from frappe.utils import add_days, flt, getdate, today

from sme_planning.outlook import build

PLANNER_ROLES = {"SME Planner", "Manufacturing Manager", "System Manager"}


def _require_planner() -> None:
	if frappe.session.user == "Guest":
		raise frappe.AuthenticationError
	if not set(frappe.get_roles()) & PLANNER_ROLES:
		frappe.throw("Only the owner or a planner can use the planning screen.", frappe.PermissionError)


@frappe.whitelist(methods=["GET"])
def plan() -> dict:
	_require_planner()
	data = build()
	data["user"] = frappe.utils.get_fullname(frappe.session.user)
	data["language"] = frappe.db.get_value("User", frappe.session.user, "language")
	data["csrf_token"] = frappe.sessions.get_csrf_token()
	return data


@frappe.whitelist(methods=["POST"])
def set_units_per_day(item_code: str, units: float) -> dict:
	"""The owner's plan for a normal day. Saved through the document, so its checks run."""
	_require_planner()
	units = flt(units)
	if units < 0 or units > 10_000_000:
		frappe.throw("Please give a number of units from 0 upwards.")
	doc = frappe.get_doc("SME Planned Product", item_code)
	doc.check_permission("write")
	doc.units_per_day = units
	doc.save()
	return {"ok": True}


@frappe.whitelist(methods=["POST"])
def set_lead_time(item_code: str, days: int) -> dict:
	"""How many days the supplier needs. This is ERPNext's own Item field."""
	_require_planner()
	days = int(flt(days))
	if days < 0 or days > 365:
		frappe.throw("Please give a number of days from 0 to 365.")
	if not frappe.db.exists("SME Planned Material", {"material": item_code}):
		frappe.throw("This is not a material of any planned product.")
	item = frappe.get_doc("Item", item_code)
	item.lead_time_days = days
	item.flags.ignore_permissions = True  # a planner may set this one field only
	item.save()
	return {"ok": True}


@frappe.whitelist(methods=["POST"])
def make_purchase_list(items: str | list | None = None) -> dict:
	"""Make a DRAFT Material Request (purchase) for what the planner says to order.

	Nothing is bought or sent: a person checks the draft, then submits it in ERPNext.
	"""
	_require_planner()
	if isinstance(items, str):
		items = frappe.parse_json(items)
	data = build()
	wanted = {r["item_code"]: r for r in data["to_order"] if r["order_qty"] > 0}
	if items:
		wanted = {k: v for k, v in wanted.items() if k in set(items)}
	if not wanted:
		return {"ok": False, "reason": "nothing_to_order"}

	from sme_planning.learn import settings
	from sme_planning.outlook import _company

	s = settings()
	warehouse = s.purchase_warehouse or frappe.db.get_single_value("SME Settings", "receiving_warehouse")
	company = _company()
	if not warehouse or frappe.db.get_value("Warehouse", warehouse, "is_group"):
		frappe.throw("Please choose where purchases are delivered in SME Planning Settings.")

	mr = frappe.new_doc("Material Request")
	mr.material_request_type = "Purchase"
	mr.company = company
	mr.transaction_date = today()
	mr.set_warehouse = warehouse
	earliest = today()
	for code, row in wanted.items():
		# Ask for it to arrive before the safety days run out, never in the past.
		arrive = add_days(today(), int(row["lead_time_days"] or 0))
		mr.append(
			"items",
			{
				"item_code": code,
				"qty": row["order_qty"],
				"uom": row["uom"],
				"warehouse": warehouse,
				"schedule_date": max(getdate(arrive), getdate(earliest)),
			},
		)
	mr.schedule_date = min(getdate(i.schedule_date) for i in mr.items)
	mr.insert()
	return {"ok": True, "name": mr.name, "url": f"/app/material-request/{mr.name}", "count": len(mr.items)}

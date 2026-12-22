"""Supplier delivery order, read from a photo, becomes a DRAFT stock-in (Purchase Receipt).

The photo is read by `ocr.py`. Here a person has already checked the reading on
the floor screen; this file only finds the matching supplier and items and saves
a draft. It never submits: the office checks the price and submits, so stock and
money change only when a person presses that button.
"""

from __future__ import annotations

import re

import frappe
from frappe.utils import flt, getdate, nowdate

from sme_core.ocr import _require_user

MAX_CHOICES = 6
MAX_LINES = 60


def _like(text: str) -> str:
	return "%" + (text or "").strip().replace("%", "").replace("_", "")[:60] + "%"


def _guess_text(text: str) -> str:
	return " ".join((text or "").split())[:80]


@frappe.whitelist(methods=["GET"])
def find_items(text: str) -> list[dict]:
	"""Items that look like the written name, best first, each with a photo to tap."""
	_require_user()
	text = _guess_text(text)
	if not text:
		return []
	rows = frappe.get_all(
		"Item",
		filters={"disabled": 0, "is_stock_item": 1},
		or_filters=[["item_name", "like", _like(text)], ["name", "like", _like(text)]],
		fields=["name", "item_name", "image", "stock_uom"],
		limit=MAX_CHOICES,
	)
	rows.sort(key=lambda r: (r.item_name or "").lower() != text.lower())
	return rows


@frappe.whitelist(methods=["GET"])
def find_suppliers(text: str) -> list[dict]:
	_require_user()
	text = _guess_text(text)
	filters = {"disabled": 0}
	if text:
		filters["supplier_name"] = ["like", _like(text)]
	# No text: the first suppliers by name, so a person can still tap the right one.
	return frappe.get_all(
		"Supplier",
		filters=filters,
		fields=["name", "supplier_name"],
		order_by="supplier_name asc",
		limit=MAX_CHOICES if text else 12,
	)


def exact_item(text: str) -> str | None:
	"""The one item whose code or name equals the text (ignoring case), else None."""
	text = _guess_text(text)
	if not text:
		return None
	for field in ("name", "item_name"):
		found = frappe.get_all("Item", filters={field: text, "disabled": 0}, pluck="name", limit=2)
		if len(found) == 1:
			return found[0]
	return None


def clean_lines(lines) -> list[dict]:
	"""Checked rows from the screen: [{item, qty}] with a real item code and a positive number."""
	out = []
	for row in (lines or [])[:MAX_LINES]:
		item = (row or {}).get("item")
		qty = flt((row or {}).get("qty"))
		if not item or not frappe.db.exists("Item", item):
			frappe.throw(f"Pick the item for: {_guess_text((row or {}).get('written') or '')}")
		if qty <= 0:
			frappe.throw(f"Check the number for {item}: it must be more than zero.")
		out.append({"item": item, "qty": qty})
	if not out:
		frappe.throw("There is nothing to put in.")
	return out


@frappe.whitelist(methods=["POST"])
def make_receipt_draft(
	supplier: str, lines: str, bill_no: str | None = None, date: str | None = None
) -> dict:
	"""Save the checked delivery order as a DRAFT Purchase Receipt. Never submits."""
	_require_user()
	if not supplier or not frappe.db.exists("Supplier", supplier):
		frappe.throw("Pick the supplier first.")
	rows = clean_lines(frappe.parse_json(lines))
	settings = frappe.get_cached_doc("SME Settings")
	try:
		posting = getdate(date) if date else getdate(nowdate())
	except Exception:
		posting = getdate(nowdate())
	doc = frappe.get_doc(
		{
			"doctype": "Purchase Receipt",
			"supplier": supplier,
			"company": settings.company or frappe.defaults.get_user_default("Company"),
			"posting_date": posting,
			"set_warehouse": settings.receiving_warehouse or None,
			"supplier_delivery_note": (bill_no or "")[:140],
			"remarks": "Read from a photo and checked by "
			+ frappe.utils.get_fullname(frappe.session.user)
			+ ". Check the prices before submitting.",
			"items": [{"item_code": r["item"], "qty": r["qty"]} for r in rows],
		}
	)
	# A draft only, and floor workers may not have desk rights: the role check above is the gate.
	doc.insert(ignore_permissions=True)
	return {"ok": True, "name": doc.name, "lines": len(rows)}


DO_NUMBER = re.compile(
	r"(?:\bD\.?/?O\.?|\bDELIVERY\s+(?:ORDER|NOTE)|\bINV(?:OICE)?|\bNO\.?)\s*[:#.\-]?\s*([A-Z0-9][A-Z0-9\-/]{2,19})",
	re.I,
)


def guess_header(text: str) -> dict:
	"""From the written text: the paper's number and the supplier (only an exact name found in the text)."""
	out = {}
	m = DO_NUMBER.search(text or "")
	if m and any(c.isdigit() for c in m.group(1)):
		out["Document number"] = m.group(1)
	lowered = (text or "").lower()
	names = frappe.get_all("Supplier", filters={"disabled": 0}, pluck="supplier_name", limit=500)
	hits = [n for n in names if len(n) >= 4 and n.lower() in lowered]
	if hits:
		out["Supplier"] = max(hits, key=len)
	return out

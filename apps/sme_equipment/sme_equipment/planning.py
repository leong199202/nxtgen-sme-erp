"""Read-only helpers for other modules (for example production planning)."""

from __future__ import annotations

import frappe


def machines_down(on_date=None) -> list[dict]:
	"""Machines that cannot run: status "Not working". ``since`` is the date of the latest
	"Machine stopped" log. Each row: equipment, name, status, location, workstation, since.

	Only today's status is known for now; ``on_date`` keeps the signature stable for when
	planned downtime is added.
	"""
	rows = frappe.get_all(
		"SME Equipment",
		filters={"status": "Not working"},
		fields=["name", "equipment_name", "status", "location", "workstation"],
	)
	for r in rows:
		r["since"] = frappe.db.get_value(
			"SME Maintenance Log",
			{"equipment": r.name, "outcome": "Machine stopped"},
			"date",
			order_by="date desc",
		)
		r["equipment"] = r.pop("name")
		r["name"] = r.pop("equipment_name")
	return rows

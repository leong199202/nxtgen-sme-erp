"""Install steps, as code (never clicked in the live system)."""

import frappe

ROLE = "SME Planner"


def after_install():
	if not frappe.db.exists("Role", ROLE):
		frappe.get_doc({"doctype": "Role", "role_name": ROLE, "desk_access": 1}).insert(ignore_permissions=True)

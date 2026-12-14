"""One API user per outside tool, each with exactly one integration role."""

import frappe

TOOL_ROLES = {
	"member_app": "SME Member App Integration",
	"delivery_planner": "SME Delivery Planner Integration",
	"floorstock": "SME Floorstock Integration",
	"autocount": "SME AutoCount Bridge Integration",
}


def api_user_email(tool: str) -> str:
	return f"{tool.replace('_', '-')}@integration.local"


def create_or_reset_api_user(tool: str) -> dict:
	"""Create the tool's user if needed and issue a fresh key and secret.

	The old secret stops working at once, so this doubles as "rotate key".
	"""
	role = TOOL_ROLES[tool]
	email = api_user_email(tool)
	if frappe.db.exists("User", email):
		user = frappe.get_doc("User", email)
	else:
		user = frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": tool.replace("_", " ").title(),
				"last_name": "Integration",
				"user_type": "Website User",
				"send_welcome_email": 0,
				"enabled": 1,
			}
		)
		user.insert(ignore_permissions=True)
	# Exactly one role: the tool's own.
	user.set("roles", [{"role": role}])
	user.api_key = user.api_key or frappe.generate_hash(length=15)
	secret = frappe.generate_hash(length=32)
	user.api_secret = secret
	user.save(ignore_permissions=True)
	return {"user": email, "role": role, "api_key": user.api_key, "api_secret": secret}

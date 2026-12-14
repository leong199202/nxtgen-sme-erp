"""Version 1 of the API that outside tools call.

Each tool signs in with its own API key (a Frappe user with one integration role).
Every call goes through the Integration Inbox, so it is saved before it is processed.

    POST /api/method/sme_core.api.v1.submit
         {"endpoint": "member_app.order_submit", "payload": {...}, "key": "order-123-v4"}
    GET  /api/method/sme_core.api.v1.status?key=order-123-v4
    GET  /api/method/sme_core.api.v1.ping
"""

import frappe

from sme_core.sme_core.doctype.integration_inbox.integration_inbox import receive

# Which role may call which endpoint prefix. Roles are created on install.
ENDPOINT_ROLES = {
	"core.": None,  # any signed-in integration user
	"member_app.": "SME Member App Integration",
	"delivery_planner.": "SME Delivery Planner Integration",
	"floorstock.": "SME Floorstock Integration",
	"autocount.": "SME AutoCount Bridge Integration",
}
INTEGRATION_ROLES = [r for r in ENDPOINT_ROLES.values() if r]


def _check_allowed(endpoint: str) -> str:
	roles = set(frappe.get_roles())
	if "System Manager" in roles:
		return "System Manager"
	for prefix, role in ENDPOINT_ROLES.items():
		if endpoint.startswith(prefix):
			if role is None and roles.intersection(INTEGRATION_ROLES):
				return next(iter(roles.intersection(INTEGRATION_ROLES)))
			if role and role in roles:
				return role
			break
	frappe.throw("This API key may not call that endpoint.", frappe.PermissionError)


def _reply(doc) -> dict:
	return {
		"request": doc.name,
		"key": doc.idempotency_key,
		"status": doc.status,
		"document": {"doctype": doc.result_doctype, "name": doc.result_name} if doc.result_name else None,
		"response": frappe.parse_json(doc.response) if doc.response else None,
		"error": "Saved; will retry automatically." if doc.status == "Failed" else None,
	}


@frappe.whitelist(methods=["GET"])
def ping() -> dict:
	"""Check the connection and the API key."""
	return {"ok": True, "user": frappe.session.user, "site": frappe.local.site}


@frappe.whitelist(methods=["POST"])
def submit(endpoint: str, payload: dict | str | None = None, key: str | None = None) -> dict:
	"""Save a request in the inbox and process it."""
	source = _check_allowed(endpoint)
	if isinstance(payload, str):
		payload = frappe.parse_json(payload)
	doc = receive(endpoint, payload or {}, key=key, source=source)
	doc.reload()
	return _reply(doc)


@frappe.whitelist(methods=["GET"])
def status(key: str) -> dict:
	"""Look up a request by the key the tool sent with it."""
	name = frappe.db.get_value(
		"Integration Inbox", {"idempotency_key": key, "received_by": frappe.session.user}, "name"
	)
	if not name and "System Manager" in frappe.get_roles():
		name = frappe.db.get_value("Integration Inbox", {"idempotency_key": key}, "name")
	if not name:
		frappe.throw("No request with that key.", frappe.DoesNotExistError)
	return _reply(frappe.get_doc("Integration Inbox", name))

"""Integration Inbox: every request from an outside tool is stored here first.

A request is saved, then handed to the handler registered for its endpoint
(hook ``sme_inbox_handlers``). If the handler fails, its database changes are
rolled back, the error is kept on the inbox entry, and the scheduler retries it.
The same request key is never processed twice.
"""

import frappe
from frappe.model.document import Document
from frappe.utils import add_days, now_datetime

SAVEPOINT = "sme_inbox_handler"


class IntegrationInbox(Document):
	pass


def get_handler(endpoint: str):
	"""Find the handler for an endpoint. Apps add handlers with the ``sme_inbox_handlers`` hook."""
	hook = frappe.get_hooks("sme_inbox_handlers") or {}
	paths = hook.get(endpoint)
	if not paths:
		frappe.throw(f"Unknown endpoint: {endpoint}", frappe.DoesNotExistError)
	# Dict hooks are merged into lists; the app installed last wins.
	return frappe.get_attr(paths[-1] if isinstance(paths, list) else paths)


def receive(
	endpoint: str, payload: dict, key: str | None = None, source: str | None = None
) -> "IntegrationInbox":
	"""Save a request and process it once. Returns the inbox entry."""
	get_handler(endpoint)  # refuse unknown endpoints before saving anything

	if key:
		existing = _find_by_key(key)
		if existing:
			return existing

	doc = frappe.get_doc(
		{
			"doctype": "Integration Inbox",
			"source": source or frappe.session.user,
			"endpoint": endpoint,
			"idempotency_key": key or None,
			"payload": frappe.as_json(payload or {}),
			"status": "Pending",
			"received_by": frappe.session.user,
		}
	)
	try:
		doc.insert(ignore_permissions=True)
	except frappe.DuplicateEntryError:
		# Two copies of the same request arrived at once; the other one won.
		frappe.db.rollback()
		return _find_by_key(key)
	process(doc)
	return doc


def _find_by_key(key: str):
	"""The earlier request with this key, if any. Keys are private to the tool that sent them."""
	row = frappe.db.get_value(
		"Integration Inbox", {"idempotency_key": key}, ["name", "received_by"], as_dict=True
	)
	if not row:
		return None
	if row.received_by != frappe.session.user and frappe.session.user != "Administrator":
		frappe.throw("That request key belongs to another tool.", frappe.PermissionError)
	doc = frappe.get_doc("Integration Inbox", row.name)
	if doc.status in ("Failed", "Pending"):
		process(doc)
	return doc


def process(doc: "IntegrationInbox") -> None:
	settings = frappe.get_cached_doc("SME Settings")
	max_attempts = settings.inbox_max_attempts or 5
	handler = get_handler(doc.endpoint)
	payload = frappe.parse_json(doc.payload) if doc.payload else {}

	doc.db_set({"status": "Processing", "attempts": (doc.attempts or 0) + 1}, update_modified=False)
	frappe.db.savepoint(SAVEPOINT)
	try:
		result = handler(payload, inbox=doc) or {}
	except Exception:
		frappe.db.rollback(save_point=SAVEPOINT)
		# Keep the handler's error out of the reply's popup messages; it is stored below.
		frappe.local.message_log = []
		status = "Gave up" if doc.attempts >= max_attempts else "Failed"
		doc.db_set({"status": status, "last_error": frappe.get_traceback()}, update_modified=False)
		return

	doc.db_set(
		{
			"status": "Done",
			"last_error": None,
			"result_doctype": result.get("doctype"),
			"result_name": result.get("name"),
			"response": frappe.as_json(result.get("response", result)),
		},
		update_modified=False,
	)


def retry_failed() -> None:
	"""Scheduler: retry failed requests as the user who sent them."""
	original_user = frappe.session.user
	for row in frappe.get_all(
		"Integration Inbox", filters={"status": "Failed"}, fields=["name", "received_by"], limit=200
	):
		try:
			frappe.set_user(row.received_by or "Administrator")
			process(frappe.get_doc("Integration Inbox", row.name))
			frappe.db.commit()
		finally:
			frappe.set_user(original_user)


def purge_old_done() -> None:
	"""Scheduler: delete finished requests older than the setting (default 90 days)."""
	days = frappe.get_cached_doc("SME Settings").inbox_keep_days or 90
	cutoff = add_days(now_datetime(), -days)
	frappe.db.delete("Integration Inbox", {"status": "Done", "creation": ("<", cutoff)})


@frappe.whitelist()
def retry_now(name: str) -> dict:
	"""Button on a failed request: try it again now, after the cause was fixed."""
	frappe.only_for("System Manager")
	doc = frappe.get_doc("Integration Inbox", name)
	if doc.status not in ("Failed", "Gave up"):
		frappe.throw("Only a failed request can be tried again.")
	doc.db_set({"status": "Failed", "attempts": 0}, update_modified=False)
	original = frappe.session.user
	try:
		# Run as the tool that sent it, so the same permissions apply.
		frappe.set_user(doc.received_by or "Administrator")
		process(doc)
	finally:
		frappe.set_user(original)
	doc.reload()
	return {"status": doc.status, "last_error": doc.last_error}

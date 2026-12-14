"""Integration Inbox and /api/v1 behaviour."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from sme_core.api import v1
from sme_core.api.users import create_or_reset_api_user
from sme_core.sme_core.doctype.integration_inbox import integration_inbox as inbox

CALLS = []


def flaky(payload, inbox=None):
	CALLS.append(payload)
	if payload.get("fail"):
		frappe.get_doc({"doctype": "ToDo", "description": "should be rolled back"}).insert()
		raise ValueError("boom")
	return {"response": {"seen": payload.get("n")}}


REAL_GET_HANDLER = inbox.get_handler


def fake_get_handler(endpoint):
	return flaky if endpoint == "member_app.test" else REAL_GET_HANDLER(endpoint)


class TestInbox(IntegrationTestCase):
	def setUp(self):
		CALLS.clear()
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")
		# retry_failed() commits, so clean up what these tests created.
		frappe.db.delete("Integration Inbox", {"idempotency_key": ("like", "test-%")})
		frappe.db.delete("Integration Inbox", {"endpoint": "member_app.test"})
		frappe.db.set_single_value("SME Settings", "inbox_max_attempts", 5)
		frappe.db.commit()

	def test_ping_handler(self):
		doc = inbox.receive("core.ping", {"a": 1}, key=f"test-ping-{frappe.generate_hash(length=8)}")
		self.assertEqual(doc.status, "Done")
		self.assertEqual(frappe.parse_json(doc.response)["pong"], True)

	def test_same_key_processed_once(self):
		with patch.object(inbox, "get_handler", side_effect=fake_get_handler):
			key = f"test-once-{frappe.generate_hash(length=8)}"
			a = inbox.receive("member_app.test", {"n": 1}, key=key)
			b = inbox.receive("member_app.test", {"n": 2}, key=key)
		self.assertEqual(a.name, b.name)
		self.assertEqual(len(CALLS), 1)

	def test_failure_rolls_back_and_gives_up(self):
		frappe.db.set_single_value("SME Settings", "inbox_max_attempts", 2)
		todos_before = frappe.db.count("ToDo", {"description": "should be rolled back"})
		with patch.object(inbox, "get_handler", side_effect=fake_get_handler):
			doc = inbox.receive(
				"member_app.test", {"fail": True}, key=f"test-fail-{frappe.generate_hash(length=8)}"
			)
			doc.reload()
			self.assertEqual(doc.status, "Failed")
			self.assertIn("boom", doc.last_error)
			inbox.retry_failed()
			doc.reload()
		self.assertEqual(doc.status, "Gave up")
		self.assertEqual(doc.attempts, 2)
		self.assertEqual(frappe.db.count("ToDo", {"description": "should be rolled back"}), todos_before)

	def test_retry_now_after_fix(self):
		payload = {"fail": True}
		with patch.object(inbox, "get_handler", side_effect=fake_get_handler):
			doc = inbox.receive(
				"member_app.test", payload, key=f"test-retry-{frappe.generate_hash(length=8)}"
			)
			self.assertEqual(doc.status, "Failed")
			# "Fix the cause": the next run of the handler succeeds.
			doc.db_set("payload", frappe.as_json({"n": 7}))
			result = inbox.retry_now(doc.name)
		self.assertEqual(result["status"], "Done")

	def test_unknown_endpoint_saves_nothing(self):
		count = frappe.db.count("Integration Inbox")
		with self.assertRaises(frappe.DoesNotExistError):
			inbox.receive("core.nope", {})
		self.assertEqual(frappe.db.count("Integration Inbox"), count)

	def test_tool_roles(self):
		creds = create_or_reset_api_user("delivery_planner")
		self.assertEqual(frappe.get_roles(creds["user"]).count("SME Delivery Planner Integration"), 1)
		self.assertNotIn("System Manager", frappe.get_roles(creds["user"]))
		frappe.set_user(creds["user"])
		self.assertEqual(
			v1._check_allowed("delivery_planner.stop_status"), "SME Delivery Planner Integration"
		)
		self.assertEqual(v1._check_allowed("core.ping"), "SME Delivery Planner Integration")
		with self.assertRaises(frappe.PermissionError):
			v1._check_allowed("member_app.order_submit")
		with self.assertRaises(frappe.PermissionError):
			v1._check_allowed("something.else")

	def test_key_from_another_tool_is_refused(self):
		key = f"test-shared-{frappe.generate_hash(length=8)}"
		inbox.receive("core.ping", {}, key=key)
		other = create_or_reset_api_user("floorstock")["user"]
		frappe.set_user(other)
		with self.assertRaises(frappe.PermissionError):
			inbox.receive("core.ping", {}, key=key)

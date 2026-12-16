"""Problem report and health checks."""

import frappe
from frappe.tests import IntegrationTestCase, UnitTestCase

from sme_core.support import build_report, health_checks, redact


class TestRedact(UnitTestCase):
	def test_hides_secrets_and_contacts(self):
		text = (
			"Authorization: token abc123:def456\n"
			'{"api_secret": "s3cr3t", "password": "hunter2"}\n'
			"owner@jinbbq.com called 012-345 6789 and +60123456789"
		)
		out = redact(text)
		for leaked in (
			"abc123",
			"def456",
			"s3cr3t",
			"hunter2",
			"owner@jinbbq.com",
			"345 6789",
			"60123456789",
		):
			self.assertNotIn(leaked, out)
		self.assertIn("<hidden>", out)
		self.assertIn("<email>", out)
		self.assertIn("<phone>", out)

	def test_keeps_normal_text(self):
		self.assertEqual(redact("Item LM-01 qty 20 on rack A-1"), "Item LM-01 qty 20 on rack A-1")


class TestReport(IntegrationTestCase):
	def test_health_checks_are_plain(self):
		checks = health_checks()
		self.assertGreaterEqual(len(checks), 6)
		for c in checks:
			self.assertEqual(set(c), {"ok", "title", "detail", "fix"})
			if not c["ok"]:
				self.assertTrue(c["fix"], f"'{c['title']}' needs a plain 'what to do'")

	def test_report_has_no_secrets(self):
		frappe.log_error("test error", "password=hunter2 token abc:def owner@example.com")
		report = build_report()
		self.assertIn("# Problem report", report)
		self.assertIn("sme_core", report)
		self.assertNotIn("hunter2", report)
		self.assertNotIn("owner@example.com", report)

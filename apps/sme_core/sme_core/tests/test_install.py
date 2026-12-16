"""Integration tests: run on a sandbox site (./dev/sandbox.sh test)."""

import frappe
from frappe.tests import IntegrationTestCase

from sme_core.api.v1 import INTEGRATION_ROLES
from sme_core.setup.install import LANGUAGES, get_custom_fields


class TestInstall(IntegrationTestCase):
	def test_roles_uoms_languages(self):
		for role in INTEGRATION_ROLES + ["SME Floor Worker", "SME Supervisor"]:
			self.assertTrue(frappe.db.exists("Role", role), role)
		self.assertTrue(frappe.db.exists("UOM", "PKT"))
		self.assertTrue(frappe.db.exists("UOM", "CTN"))
		for code in LANGUAGES:
			self.assertEqual(frappe.db.get_value("Language", code, "enabled"), 1, code)

	def test_custom_fields_exist(self):
		for doctype, fields in get_custom_fields().items():
			meta = frappe.get_meta(doctype)
			for f in fields:
				self.assertTrue(
					meta.has_field(f["fieldname"]) or f["fieldtype"] in ("Column Break",),
					f"{doctype}.{f['fieldname']}",
				)

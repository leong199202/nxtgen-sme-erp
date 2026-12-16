"""Industry templates: every file is valid, sets up cleanly, runs twice safely and can be removed."""

import copy

import frappe
from frappe.tests import IntegrationTestCase

from sme_core.setup.industry import (
	TemplateError,
	apply_template,
	list_templates,
	load_template,
	remove_template,
	validate_template,
)

COMPANY = "Industry Test Sdn Bhd"


def _company():
	# A fresh sandbox has not run ERPNext's first-run wizard, which makes this warehouse type.
	if not frappe.db.exists("Warehouse Type", "Transit"):
		frappe.get_doc({"doctype": "Warehouse Type", "name": "Transit"}).insert()
	for uom in ("Cubic Foot", "Kg", "Litre", "Meter", "Nos", "PKT", "Sheet"):
		if not frappe.db.exists("UOM", uom):
			frappe.get_doc({"doctype": "UOM", "uom_name": uom}).insert()
	if not frappe.db.exists("Item Group", "All Item Groups"):
		frappe.get_doc({"doctype": "Item Group", "item_group_name": "All Item Groups", "is_group": 1}).insert(
			ignore_permissions=True
		)
	if not frappe.db.exists("Company", COMPANY):
		frappe.get_doc(
			{
				"doctype": "Company",
				"company_name": COMPANY,
				"abbr": "ITS",
				"default_currency": "MYR",
				"country": "Malaysia",
			}
		).insert()
	return COMPANY


class TestTemplateFiles(IntegrationTestCase):
	def test_three_templates_ship(self):
		keys = {t["key"] for t in list_templates()}
		self.assertTrue({"food_meat", "furniture", "chemical"} <= keys, keys)

	def test_every_template_is_valid(self):
		for t in list_templates():
			data = load_template(t["key"])  # validates
			self.assertTrue(data["compliance"], t["key"])
			self.assertTrue(data["typical_equipment"], t["key"])
			for lang in ("ms", "zh", "my", "ne", "bn"):
				words = {w["name"] for w in data["workstations"]} | {o["name"] for o in data["operations"]}
				self.assertEqual(
					set(data["translations"][lang]), words, f"{t['key']} {lang} is missing words"
				)

	def test_bad_templates_are_refused(self):
		good = load_template("furniture")
		cases = []
		t = copy.deepcopy(good)
		t["operations"][0]["workstation"] = "No such machine"
		cases.append(t)
		t = copy.deepcopy(good)
		t["boms"][0]["items"].append(["NOT-AN-ITEM", 1])
		cases.append(t)
		t = copy.deepcopy(good)
		t["items"][0]["hazard"] = "Spicy"
		cases.append(t)
		t = copy.deepcopy(good)
		t["racks"] = "Factory / Store / A-1 / 2"
		cases.append(t)
		t = copy.deepcopy(good)
		t["quality_checks"][0]["readings"][0]["value"] = "Yes"  # has min/max too
		cases.append(t)
		for bad in cases:
			with self.assertRaises(TemplateError):
				validate_template(bad)
		with self.assertRaises(TemplateError):
			load_template("../../etc/passwd")


class TestApplyTemplate(IntegrationTestCase):
	def test_apply_each_template(self):
		company = _company()
		for t in list_templates():
			key = t["key"]
			data = load_template(key)
			fg = data["boms"][0]["item"]

			check = apply_template(key, company, dry_run=True)
			self.assertTrue(check["created"], key)
			self.assertFalse(frappe.db.exists("Item", fg), f"{key}: dry run must not write")

			done = apply_template(key, company, dry_run=False)
			bom = frappe.get_doc("BOM", {"item": fg, "company": company})
			self.assertEqual(bom.docstatus, 0, f"{key}: BOM must stay a draft")
			self.assertEqual(len(bom.operations), len(data["boms"][0]["operations"]))
			self.assertTrue(bom.routing)
			self.assertTrue(
				frappe.db.exists("Note", {"title": f"{data['title']}: rules to follow in Malaysia"})
			)
			self.assertEqual(
				frappe.db.get_value(
					"Translation",
					{"language": "ms", "source_text": data["operations"][0]["name"], "context": "Operation"},
					"translated_text",
				),
				data["translations"]["ms"][data["operations"][0]["name"]],
			)
			for i in data["items"]:
				if i.get("lead_time_days"):
					self.assertEqual(
						frappe.db.get_value("Item", i["code"], "lead_time_days"), i["lead_time_days"]
					)

			again = apply_template(key, company, dry_run=False)
			self.assertEqual(again["created"], [], f"{key}: second run must add nothing")

			removed = remove_template(done["log"])
			self.assertFalse(removed["kept"], f"{key}: unused records should all go: {removed['kept']}")
			self.assertFalse(frappe.db.exists("Item", fg))
			self.assertFalse(frappe.db.exists("BOM", {"item": fg}))

	def test_racks_skipped_when_company_has_racks(self):
		company = _company()
		from sme_core.setup.warehouses import create_rack_tree

		create_rack_tree("Factory / Store / Z / 1", company)
		report = apply_template("chemical", company, dry_run=True)
		self.assertTrue(any("already has racks" in s for s in report["skipped"]))

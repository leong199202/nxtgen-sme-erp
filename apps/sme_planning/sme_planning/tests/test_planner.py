"""Integration tests on the sandbox (./dev/sandbox.sh test --app sme_planning).

They use the made-up planning demo: two products, six materials, 14 days of production
where chicken use ran 7% over the recipe and sausage output ran at about 90% of plan.
"""

import frappe
from frappe.tests import IntegrationTestCase

from sme_planning import demo
from sme_planning.jobs import note_text
from sme_planning.outlook import build


class TestPlanner(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		demo.load()
		frappe.set_user("Administrator")

	def test_products_are_added_from_default_boms(self):
		doc = frappe.get_doc("SME Planned Product", "DEMO-CS500")
		self.assertEqual([r.material for r in doc.materials], ["DEMO-RM-CHK", "DEMO-RM-SPICE", "DEMO-RM-CASING", "DEMO-RM-BAG"])
		self.assertAlmostEqual(doc.materials[0].per_unit, 0.46)

	def test_losses_are_learned_from_real_production(self):
		doc = frappe.get_doc("SME Planned Product", "DEMO-CS500")
		chicken = next(r for r in doc.materials if r.material == "DEMO-RM-CHK")
		bag = next(r for r in doc.materials if r.material == "DEMO-RM-BAG")
		self.assertEqual(chicken.samples, 14)
		# 14 runs at 1.07, blended with 3 "plan" runs at 1.0
		self.assertAlmostEqual(chicken.usage_factor, (14 * 1.07 + 3) / 17, places=2)
		self.assertAlmostEqual(bag.usage_factor, 1.0, places=3)
		self.assertTrue(0.88 < doc.output_factor < 0.94, doc.output_factor)
		self.assertIn("Chicken thigh meat: 6% more", doc.learn_note)

	def test_outlook_numbers_hang_together(self):
		data = build()
		products = {p["item_code"]: p for p in data["products"]}
		materials = {m["item_code"]: m for m in data["materials"]}
		sausage = products["DEMO-CS500"]
		self.assertTrue(sausage["can_make"] > 0)
		self.assertIn(sausage["limit"], materials)
		self.assertAlmostEqual(sausage["expected_per_day"], 400 * sausage["output_factor"], places=1)
		self.assertEqual(len(sausage["history"]), 14)
		# Spice is shared by both products, so its daily use is the sum of both.
		spice = materials["DEMO-RM-SPICE"]
		self.assertEqual(sorted(spice["used_by"]), sorted([products["DEMO-CS500"]["name"], products["DEMO-LM340"]["name"]]))
		# The can (21 days lead time, about 17 working days left) must be on the order list.
		self.assertIn("DEMO-RM-CAN", [m["item_code"] for m in data["to_order"]])
		can = materials["DEMO-RM-CAN"]
		self.assertEqual(can["order_qty"] % 2000, 0)  # whole boxes of the minimum order

	def test_purchase_list_is_a_draft_and_counts_as_ordered(self):
		from sme_planning.api import make_purchase_list

		before = {m["item_code"]: m for m in build()["to_order"]}
		result = make_purchase_list()
		self.assertTrue(result["ok"])
		mr = frappe.get_doc("Material Request", result["name"])
		self.assertEqual(mr.docstatus, 0, "Only a person may submit the purchase list")
		self.assertEqual(mr.material_request_type, "Purchase")
		self.assertEqual({i.item_code for i in mr.items}, set(before))
		mr.delete()

	def test_morning_note_names_urgent_materials(self):
		data = build()
		data["to_order"] = [dict(m, status="today", days_to_order=0) for m in data["materials"][:1]]
		subject, body = note_text(data)
		self.assertIn("Order 1 material", subject)
		self.assertIn(frappe.utils.escape_html(data["materials"][0]["name"]), body)
		data["to_order"] = []
		self.assertIsNone(note_text(data))

	def test_planning_screen_needs_a_planner(self):
		from sme_planning.api import plan

		frappe.set_user("Guest")
		try:
			self.assertRaises(frappe.AuthenticationError, plan)
		finally:
			frappe.set_user("Administrator")
		self.assertIn("products", plan())

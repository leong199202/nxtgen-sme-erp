"""Pure-Python tests: rack text and AutoCount listings. No site data is touched."""

from frappe.tests import UnitTestCase

from sme_core.autocount.importer import normalise_phone, parse_customers, parse_items, storage_from_text
from sme_core.setup.warehouses import RackSpecError, parse_rack_spec


class TestRackSpec(UnitTestCase):
	def test_racks_and_levels(self):
		plan = parse_rack_spec(
			"""
			# site / room / rack / levels
			Factory / Freezer Room / A / 3
			Factory / Freezer Room / b / 2
			Factory / Dispatch
			Factory / Dry Store / D
			"""
		)
		self.assertEqual(len(plan.lines), 4)
		self.assertEqual(plan.lines[0].leaf_codes(), ["A-1", "A-2", "A-3"])
		self.assertEqual(plan.lines[1].leaf_codes(), ["B-1", "B-2"])  # upper-cased
		self.assertEqual(plan.lines[2].leaf_codes(), [])
		self.assertEqual(plan.lines[3].leaf_codes(), ["D"])

	def test_duplicate_code_names_both_lines(self):
		with self.assertRaises(RackSpecError) as e:
			parse_rack_spec("F / R1 / A / 2\nF / R2 / A / 1")
		self.assertIn("line 1", str(e.exception))

	def test_bad_levels(self):
		for text in ("F / R / A / x", "F / R / A / 99", "F", "F / / A", "F / R / A-1 / 2", ""):
			with self.assertRaises(RackSpecError, msg=text):
				parse_rack_spec(text)


class TestAutoCountParsing(UnitTestCase):
	def test_customers_with_title_rows_and_aliases(self):
		rows = [
			["Debtor Listing"],
			["Printed 14/12/2026"],
			[
				"Acc No.",
				"Company Name",
				"Phone1",
				"Address1",
				"Address2",
				"Address3",
				"Post Code",
				"Credit Limit",
				"Active",
			],
			[
				"300-A001",
				"Kedai Ah Seng",
				"012-345 6789",
				"No 1, Jalan Satu",
				"Taman Dua",
				"Klang",
				"41000",
				"5,000.00",
				"Yes",
			],
			["300-a002", "Restoran Maju", "", "", "", "", "", "", "No"],
			["300-A001", "Duplicate", "", "", "", "", "", "", ""],
			["", "No code", "", "", "", "", "", "", ""],
			["", "", "", "", "", "", "", "", ""],
		]
		parsed = parse_customers(rows)
		self.assertEqual(len(parsed.records), 1)
		rec = parsed.records[0]
		self.assertEqual(rec["code"], "300-A001")
		self.assertEqual(rec["phone"], "+60123456789")
		self.assertEqual(rec["credit_limit"], 5000.0)
		self.assertEqual(rec["address_lines"], ["No 1, Jalan Satu", "Taman Dua", "Klang"])
		self.assertEqual(len(parsed.skipped), 3)  # inactive, duplicate, missing code

	def test_items_storage_and_cartons(self):
		rows = [
			["Item Code", "Description", "Item Group", "Base UOM", "Price"],
			["LM-01", "Luncheon Meat 340g", "FROZEN FOOD", "PKT", "4.50"],
			["SS-02", "Chicken Sausage Chilled", "SAUSAGE", "PKT", ""],
			["BX-01", "Carton box", "PACKING", "UNIT", ""],
		]
		parsed = parse_items(rows, default_per_carton=20)
		by_code = {r["code"]: r for r in parsed.records}
		self.assertEqual(by_code["LM-01"]["storage"], "Frozen")
		self.assertEqual(by_code["LM-01"]["per_carton"], 20)
		self.assertEqual(by_code["LM-01"]["price"], 4.5)
		self.assertEqual(by_code["SS-02"]["storage"], "Chilled")
		self.assertIsNone(by_code["BX-01"]["per_carton"])
		self.assertEqual(by_code["BX-01"]["storage"], "Dry")

	def test_missing_code_column(self):
		with self.assertRaises(ValueError):
			parse_items([["Description"], ["x"]])

	def test_helpers(self):
		self.assertEqual(normalise_phone("+60 12-345 6789"), "+60123456789")
		self.assertEqual(normalise_phone("abc"), "abc")
		self.assertIsNone(normalise_phone(None))
		self.assertEqual(storage_from_text(None, "Ayam Beku"), "Frozen")

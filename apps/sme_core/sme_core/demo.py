"""Demo data for trying the screens on a sandbox. Every name here is made up.

    bench --site sandbox.localhost execute sme_core.demo.load

Never run this on a real company's site.
"""

import frappe

COMPANY = "Demo Foods Sdn Bhd"
ABBR = "DF"

RACKS = """
Factory / Freezer Room / A / 3
Factory / Freezer Room / B / 3
Factory / Chiller / C / 2
Factory / Dry Store / D / 4
Factory / Dispatch
"""

ITEMS = [
	# code, name, storage, packets per carton
	("DEMO-LM340", "Luncheon meat 340 g", "Frozen", 20),
	("DEMO-CS500", "Chicken sausage 500 g", "Frozen", 20),
	("DEMO-BB1K", "BBQ pork slices 1 kg", "Chilled", 10),
	("DEMO-SC250", "Chilli sauce 250 ml", "Dry", 24),
]

WORKERS = [
	# email, display name, language, PIN
	("aung.demo@example.com", "Aung", "my", "4826"),
	("sita.demo@example.com", "Sita", "ne", "5937"),
	("rahim.demo@example.com", "Rahim", "bn", "6048"),
	("siti.demo@example.com", "Siti", "ms", "7159"),
]


def _setup_company():
	if frappe.db.exists("Company", COMPANY):
		return
	if not frappe.db.get_single_value("System Settings", "setup_complete"):
		from frappe.desk.page.setup_wizard.setup_wizard import setup_complete

		setup_complete(
			{
				"language": "English",
				"country": "Malaysia",
				"timezone": "Asia/Kuala_Lumpur",
				"currency": "MYR",
				"company_name": COMPANY,
				"company_abbr": ABBR,
				"chart_of_accounts": "Standard",
				"fy_start_date": "2026-01-01",
				"fy_end_date": "2026-12-31",
				"full_name": "Demo Owner",
				"email": "owner.demo@example.com",
				"password": frappe.generate_hash(length=16),
				"setup_demo": 0,
			}
		)
	else:
		frappe.get_doc(
			{
				"doctype": "Company",
				"company_name": COMPANY,
				"abbr": ABBR,
				"default_currency": "MYR",
				"country": "Malaysia",
			}
		).insert()


def load():
	frappe.set_user("Administrator")
	_setup_company()
	settings = frappe.get_single("SME Settings")
	settings.company = COMPANY
	settings.racks_text = RACKS.strip()
	settings.save()

	from sme_core.setup.warehouses import create_rack_tree

	create_rack_tree(RACKS, COMPANY)

	for code, name, storage, per_carton in ITEMS:
		if frappe.db.exists("Item", code):
			continue
		item = frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": code,
				"item_name": name,
				"item_group": "All Item Groups",
				"stock_uom": "PKT",
				"is_stock_item": 1,
				"sme_storage": storage,
				"sme_packets_per_carton": per_carton,
				"uoms": [{"uom": "CTN", "conversion_factor": per_carton}],
			}
		)
		item.insert()

	def wh(code):
		return frappe.db.get_value("Warehouse", {"sme_rack_code": code, "company": COMPANY}, "name")

	if not frappe.db.exists("Stock Entry", {"remarks": "sme demo opening stock"}):
		se = frappe.get_doc(
			{
				"doctype": "Stock Entry",
				"stock_entry_type": "Material Receipt",
				"company": COMPANY,
				"remarks": "sme demo opening stock",
				"items": [
					{"item_code": "DEMO-LM340", "qty": 245, "t_warehouse": wh("A-1"), "basic_rate": 4.2},
					{"item_code": "DEMO-CS500", "qty": 120, "t_warehouse": wh("A-1"), "basic_rate": 6.0},
					{"item_code": "DEMO-CS500", "qty": 60, "t_warehouse": wh("A-2"), "basic_rate": 6.0},
					{"item_code": "DEMO-BB1K", "qty": 34, "t_warehouse": wh("C-1"), "basic_rate": 28.0},
					{"item_code": "DEMO-SC250", "qty": 96, "t_warehouse": wh("D-1"), "basic_rate": 3.1},
				],
			}
		)
		se.insert()
		se.submit()

	for email, name, lang, pin in WORKERS:
		if not frappe.db.exists("User", email):
			frappe.get_doc(
				{
					"doctype": "User",
					"email": email,
					"first_name": name,
					"send_welcome_email": 0,
					"roles": [{"role": "SME Floor Worker"}],
				}
			).insert(ignore_permissions=True)
		if not frappe.db.exists("SME Floor Worker", {"user": email}):
			frappe.get_doc(
				{
					"doctype": "SME Floor Worker",
					"user": email,
					"display_name": name,
					"language": lang,
					"pin": pin,
				}
			).insert(ignore_permissions=True)
	frappe.db.commit()
	print(f"Demo loaded: {COMPANY}, racks, {len(ITEMS)} items with stock, {len(WORKERS)} workers.")

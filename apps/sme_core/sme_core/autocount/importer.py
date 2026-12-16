"""Import customers (debtors) and items from AutoCount's own listings.

In AutoCount, open the Debtor Listing or Stock Item Listing, export it to Excel
(or CSV), and give the file to::

    bench --site <site> sme-import-autocount --customers debtors.xlsx --items items.xlsx --dry-run

Run with --dry-run first: it reads everything, writes nothing, and prints what
would be created, updated or skipped. AutoCount codes become the ERPNext names,
so history lines up with AutoCount on both sides.

Column names differ between AutoCount versions and languages, so each field
accepts several spellings (see the ALIASES tables). Unknown columns are ignored.
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from pathlib import Path

CUSTOMER_ALIASES = {
	"code": [
		"debtor code",
		"acc no",
		"acc no.",
		"account no",
		"account no.",
		"accno",
		"debtor account",
		"code",
	],
	"name": ["company name", "debtor name", "name", "customer name"],
	"phone": ["phone", "phone1", "phone 1", "mobile", "mobile no", "contact no", "tel"],
	"email": ["email", "email address", "e-mail"],
	"address1": ["address1", "address 1", "address line 1", "address"],
	"address2": ["address2", "address 2", "address line 2"],
	"address3": ["address3", "address 3"],
	"address4": ["address4", "address 4"],
	"postcode": ["postcode", "post code", "postal code", "zip"],
	"credit_limit": ["credit limit", "creditlimit"],
	"group": ["debtor type", "type", "customer group"],
	"area": ["area", "area code", "territory"],
	"tin": ["tin", "tax id", "tin no"],
	"active": ["active", "is active"],
}

ITEM_ALIASES = {
	"code": ["item code", "itemcode", "code", "stock code"],
	"name": ["description", "item description", "item name", "name"],
	"group": ["item group", "group", "itemgroup", "category"],
	"uom": ["base uom", "uom", "unit", "smallest uom"],
	"carton_rate": ["ctn rate", "carton rate", "rate (ctn)", "uom rate"],
	"price": ["price", "selling price", "price 1", "unit price"],
	"storage": ["storage", "storage type", "item type"],
	"barcode": ["barcode", "bar code"],
	"active": ["active", "is active"],
}

STORAGE_WORDS = {
	"frozen": "Frozen",
	"freezer": "Frozen",
	"beku": "Frozen",
	"chilled": "Chilled",
	"chill": "Chilled",
	"sejuk": "Chilled",
	"dry": "Dry",
	"kering": "Dry",
}

FALSE_WORDS = {"0", "no", "n", "false", "inactive", "tidak", "f"}


def _norm(header: str) -> str:
	return re.sub(r"\s+", " ", str(header or "").strip().lower().replace("_", " "))


def map_columns(headers: list[str], aliases: dict[str, list[str]]) -> dict[str, int]:
	"""Return {field: column index} for the headers we recognise."""
	normalised = [_norm(h) for h in headers]
	found = {}
	for fieldname, names in aliases.items():
		for name in names:
			if name in normalised:
				found[fieldname] = normalised.index(name)
				break
	return found


def read_table(path: str | Path) -> list[list]:
	"""Read a CSV or Excel file into rows (first row = headers)."""
	path = Path(path)
	if not path.exists():
		raise FileNotFoundError(f"File not found: {path}")
	data = path.read_bytes()
	if path.suffix.lower() in (".xlsx", ".xlsm"):
		from openpyxl import load_workbook

		wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
		return [list(r) for r in wb.active.iter_rows(values_only=True)]
	if path.suffix.lower() == ".xls":
		raise ValueError("Old .xls files are not supported: save the listing as .xlsx or .csv in Excel.")
	for enc in ("utf-8-sig", "cp1252"):
		try:
			text = data.decode(enc)
			break
		except UnicodeDecodeError:
			continue
	return [row for row in csv.reader(io.StringIO(text))]


def find_header_row(rows: list[list], aliases: dict[str, list[str]], limit: int = 15) -> int:
	"""AutoCount listings often start with a few title lines. Find the real header row."""
	for i, row in enumerate(rows[:limit]):
		if "code" in map_columns([str(c or "") for c in row], aliases):
			return i
	raise ValueError(
		"Could not find a header row with a code column (for example 'Debtor Code' or 'Item Code')."
	)


def _cell(row: list, idx: int | None):
	if idx is None or idx >= len(row):
		return None
	value = row[idx]
	if isinstance(value, str):
		value = value.strip()
		return value or None
	return value


def _number(value) -> float | None:
	if value in (None, ""):
		return None
	if isinstance(value, int | float):
		return float(value)
	try:
		return float(str(value).replace(",", "").strip())
	except ValueError:
		return None


def _is_active(value) -> bool:
	return value is None or str(value).strip().lower() not in FALSE_WORDS


def storage_from_text(*texts) -> str | None:
	for text in texts:
		for word, storage in STORAGE_WORDS.items():
			if text and word in str(text).lower():
				return storage
	return None


def normalise_phone(phone) -> str | None:
	"""Malaysian phone to +60 form; anything odd is kept as typed."""
	if not phone:
		return None
	digits = re.sub(r"\D", "", str(phone))
	if digits.startswith("60") and 9 <= len(digits) - 2 <= 10:
		return "+" + digits
	if digits.startswith("0") and 9 <= len(digits) - 1 <= 10:
		return "+60" + digits[1:]
	return str(phone).strip()


@dataclass
class Parsed:
	records: list[dict] = field(default_factory=list)
	skipped: list[str] = field(default_factory=list)
	columns: dict[str, int] = field(default_factory=dict)


def parse_customers(rows: list[list]) -> Parsed:
	header = find_header_row(rows, CUSTOMER_ALIASES)
	cols = map_columns([str(c or "") for c in rows[header]], CUSTOMER_ALIASES)
	out = Parsed(columns=cols)
	if "name" not in cols:
		raise ValueError("The debtor listing needs a name column (for example 'Company Name').")
	seen = set()
	for n, row in enumerate(rows[header + 1 :], start=header + 2):
		code = _cell(row, cols.get("code"))
		name = _cell(row, cols.get("name"))
		if not code and not name:
			continue
		if not code or not name:
			out.skipped.append(f"Row {n}: needs both a code and a name")
			continue
		code = str(code).strip().upper()
		if code in seen:
			out.skipped.append(f"Row {n}: debtor code {code} appears twice")
			continue
		seen.add(code)
		if not _is_active(_cell(row, cols.get("active"))):
			out.skipped.append(f"Row {n}: {code} is inactive in AutoCount")
			continue
		address = [_cell(row, cols.get(f"address{i}")) for i in range(1, 5)]
		out.records.append(
			{
				"code": code,
				"name": str(name),
				"phone": normalise_phone(_cell(row, cols.get("phone"))),
				"email": _cell(row, cols.get("email")),
				"address_lines": [str(a) for a in address if a],
				"postcode": _cell(row, cols.get("postcode")),
				"credit_limit": _number(_cell(row, cols.get("credit_limit"))),
				"group": _cell(row, cols.get("group")),
				"area": _cell(row, cols.get("area")),
				"tin": _cell(row, cols.get("tin")),
			}
		)
	return out


def parse_items(rows: list[list], default_per_carton: int = 20) -> Parsed:
	header = find_header_row(rows, ITEM_ALIASES)
	cols = map_columns([str(c or "") for c in rows[header]], ITEM_ALIASES)
	out = Parsed(columns=cols)
	seen = set()
	for n, row in enumerate(rows[header + 1 :], start=header + 2):
		code = _cell(row, cols.get("code"))
		if not code:
			continue
		code = str(code).strip().upper()
		if code in seen:
			out.skipped.append(f"Row {n}: item code {code} appears twice")
			continue
		seen.add(code)
		if not _is_active(_cell(row, cols.get("active"))):
			out.skipped.append(f"Row {n}: {code} is inactive in AutoCount")
			continue
		name = _cell(row, cols.get("name")) or code
		group = _cell(row, cols.get("group"))
		uom = str(_cell(row, cols.get("uom")) or "PKT").upper()
		per_carton = _number(_cell(row, cols.get("carton_rate")))
		out.records.append(
			{
				"code": code,
				"name": str(name)[:140],
				"group": str(group) if group else None,
				"uom": uom,
				"per_carton": int(per_carton)
				if per_carton and per_carton > 1
				else (default_per_carton if uom == "PKT" else None),
				"price": _number(_cell(row, cols.get("price"))),
				"storage": storage_from_text(_cell(row, cols.get("storage")), group, name) or "Dry",
				"barcode": _cell(row, cols.get("barcode")),
			}
		)
	return out


# ---------------------------------------------------------------------------
# Writing to ERPNext (needs a Frappe site)
# ---------------------------------------------------------------------------


def import_customers(parsed: Parsed, dry_run: bool = True) -> dict:
	import frappe

	report = {"create": [], "update": [], "skipped": list(parsed.skipped), "errors": []}
	default_group = _leaf("Customer Group", frappe.db.get_single_value("Selling Settings", "customer_group"))
	default_territory = _leaf("Territory", frappe.db.get_single_value("Selling Settings", "territory"))

	for rec in parsed.records:
		existing = frappe.db.get_value("Customer", {"sme_autocount_code": rec["code"]}, "name") or (
			frappe.db.exists("Customer", rec["code"])
		)
		action = "update" if existing else "create"
		report[action].append(f"{rec['code']} {rec['name']}")
		if dry_run:
			continue
		frappe.db.savepoint("sme_import_row")
		try:
			group = _ensure_tree_node("Customer Group", rec["group"], "All Customer Groups") or default_group
			territory = _ensure_tree_node("Territory", rec["area"], "All Territories") or default_territory
			if existing:
				doc = frappe.get_doc("Customer", existing)
				doc.customer_name = rec["name"]
			else:
				doc = frappe.new_doc("Customer")
				doc.customer_name = rec["name"]
				doc.customer_type = "Company"
				doc.customer_group = group
				doc.territory = territory
			doc.sme_autocount_code = rec["code"]
			if rec["phone"]:
				doc.sme_member_phone = doc.sme_member_phone or rec["phone"]
			if rec["tin"] and doc.meta.has_field("tax_id"):
				doc.tax_id = rec["tin"]
			if rec["credit_limit"] and not existing:
				company = frappe.db.get_single_value("SME Settings", "company")
				if company:
					doc.append("credit_limits", {"company": company, "credit_limit": rec["credit_limit"]})
			if existing:
				doc.save()
			else:
				doc.insert(set_name=rec["code"])
			if rec["address_lines"] and not existing:
				_add_address(doc.name, rec)
		except Exception as e:
			frappe.db.rollback(save_point="sme_import_row")
			report["errors"].append(f"{rec['code']}: {e}")
	return report


def _leaf(doctype: str, preferred: str | None) -> str | None:
	"""A tree node that records may point at: the preferred one if usable, else the first leaf."""
	import frappe

	if preferred and not frappe.db.get_value(doctype, preferred, "is_group"):
		return preferred
	return frappe.db.get_value(doctype, {"is_group": 0}, "name", order_by="lft asc")


def _add_address(customer: str, rec: dict) -> None:
	import frappe

	lines = rec["address_lines"]
	city = lines[-1] if len(lines) > 1 else "-"
	frappe.get_doc(
		{
			"doctype": "Address",
			"address_title": rec["name"],
			"address_type": "Billing",
			"address_line1": lines[0][:140],
			"address_line2": ", ".join(lines[1:-1])[:140] if len(lines) > 2 else None,
			"city": city[:140],
			"pincode": rec["postcode"],
			"country": "Malaysia",
			"phone": rec["phone"],
			"email_id": rec["email"],
			"is_primary_address": 1,
			"links": [{"link_doctype": "Customer", "link_name": customer}],
		}
	).insert()


def _ensure_tree_node(doctype: str, value, parent_root: str) -> str | None:
	import frappe

	if not value:
		return None
	value = str(value).strip()
	if frappe.db.exists(doctype, value):
		return value
	field = {
		"Customer Group": "customer_group_name",
		"Territory": "territory_name",
		"Item Group": "item_group_name",
	}[doctype]
	parent_field = {
		"Customer Group": "parent_customer_group",
		"Territory": "parent_territory",
		"Item Group": "parent_item_group",
	}[doctype]
	frappe.get_doc({"doctype": doctype, field: value, parent_field: parent_root, "is_group": 0}).insert()
	return value


def import_items(parsed: Parsed, dry_run: bool = True) -> dict:
	import frappe

	report = {"create": [], "update": [], "skipped": list(parsed.skipped), "errors": []}
	for rec in parsed.records:
		existing = frappe.db.get_value(
			"Item", {"sme_autocount_code": rec["code"]}, "name"
		) or frappe.db.exists("Item", rec["code"])
		action = "update" if existing else "create"
		report[action].append(f"{rec['code']} {rec['name']}")
		if dry_run:
			continue
		frappe.db.savepoint("sme_import_row")
		try:
			if not frappe.db.exists("UOM", rec["uom"]):
				frappe.get_doc({"doctype": "UOM", "uom_name": rec["uom"], "must_be_whole_number": 1}).insert()
			group = _ensure_tree_node("Item Group", rec["group"], "All Item Groups") or _leaf(
				"Item Group", None
			)
			if existing:
				doc = frappe.get_doc("Item", existing)
				doc.item_name = rec["name"]
			else:
				doc = frappe.new_doc("Item")
				doc.item_code = rec["code"]
				doc.item_name = rec["name"]
				doc.item_group = group
				doc.stock_uom = rec["uom"]
				doc.is_stock_item = 1
				doc.include_item_in_manufacturing = 1
			doc.sme_autocount_code = rec["code"]
			doc.sme_storage = rec["storage"]
			if rec["per_carton"] and rec["uom"] != "CTN":
				doc.sme_packets_per_carton = rec["per_carton"]
				if not any(u.uom == "CTN" for u in doc.uoms):
					doc.append("uoms", {"uom": "CTN", "conversion_factor": rec["per_carton"]})
			if rec["barcode"] and not any(b.barcode == str(rec["barcode"]) for b in doc.barcodes):
				doc.append("barcodes", {"barcode": str(rec["barcode"])})
			doc.save() if existing else doc.insert()
			if rec["price"] is not None and not existing:
				_set_price(doc.name, rec["price"], rec["uom"])
		except Exception as e:
			frappe.db.rollback(save_point="sme_import_row")
			report["errors"].append(f"{rec['code']}: {e}")
	return report


def _set_price(item_code: str, rate: float, uom: str) -> None:
	import frappe

	price_list = frappe.db.get_single_value("Selling Settings", "selling_price_list") or "Standard Selling"
	if not frappe.db.exists("Price List", price_list):
		return
	frappe.get_doc(
		{
			"doctype": "Item Price",
			"item_code": item_code,
			"price_list": price_list,
			"price_list_rate": rate,
			"uom": uom,
		}
	).insert()


def run_import(customers: str | None = None, items: str | None = None, dry_run: bool = True) -> dict:
	"""Entry point used by the bench command and tests."""
	import frappe

	per_carton = frappe.db.get_single_value("SME Settings", "packets_per_carton") or 20
	result = {}
	if customers:
		result["customers"] = import_customers(parse_customers(read_table(customers)), dry_run=dry_run)
	if items:
		result["items"] = import_items(parse_items(read_table(items), per_carton), dry_run=dry_run)
	if not dry_run:
		frappe.db.commit()
	return result

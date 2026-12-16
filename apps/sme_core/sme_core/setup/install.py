"""Install and migrate steps for sme_core.

Everything here is safe to run again: it only creates what is missing.
ERPNext's own doctypes are never edited; we only add Custom Fields, Roles,
UOMs and Languages, so upgrades stay clean.
"""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from sme_core.api.v1 import INTEGRATION_ROLES

# Staff screen languages (Lee, 14 Dec 2026). Code -> name shown in the picker.
LANGUAGES = {
	"en": "English",
	"ms": "Bahasa Melayu",
	"zh": "中文",
	"my": "မြန်မာ",  # Burmese
	"ne": "नेपाली",  # Nepali
	"bn": "বাংলা",  # Bengali
}

FLOOR_ROLES = ["SME Floor Worker", "SME Supervisor"]

PACKET_UOM = "PKT"
CARTON_UOM = "CTN"


def after_install():
	setup()


def after_migrate():
	setup()


def setup():
	create_roles()
	create_uoms()
	create_languages()
	create_custom_fields(get_custom_fields(), ignore_validate=True, update=True)
	from sme_core.config import sync_modules

	sync_modules()
	frappe.db.commit()


def create_roles():
	for role in INTEGRATION_ROLES + FLOOR_ROLES:
		if not frappe.db.exists("Role", role):
			frappe.get_doc(
				{
					"doctype": "Role",
					"role_name": role,
					# Integration users and floor workers never see the ERPNext desk.
					"desk_access": 1 if role == "SME Supervisor" else 0,
				}
			).insert(ignore_permissions=True)


def create_uoms():
	for uom in (PACKET_UOM, CARTON_UOM):
		if not frappe.db.exists("UOM", uom):
			frappe.get_doc(
				{"doctype": "UOM", "uom_name": uom, "must_be_whole_number": 1, "enabled": 1}
			).insert(ignore_permissions=True)
	# The carton size per item lives on each Item (UOM table). This global factor is
	# only the default that ERPNext offers when a new item gets a CTN row.
	per_carton = frappe.db.get_single_value("SME Settings", "packets_per_carton") or 20
	if not frappe.db.exists("UOM Category", "SME Packaging"):
		frappe.get_doc({"doctype": "UOM Category", "category_name": "SME Packaging"}).insert(
			ignore_permissions=True
		)
	if not frappe.db.exists("UOM Conversion Factor", {"from_uom": CARTON_UOM, "to_uom": PACKET_UOM}):
		frappe.get_doc(
			{
				"doctype": "UOM Conversion Factor",
				"category": "SME Packaging",
				"from_uom": CARTON_UOM,
				"to_uom": PACKET_UOM,
				"value": per_carton,
			}
		).insert(ignore_permissions=True)


def create_languages():
	for code, name in LANGUAGES.items():
		if frappe.db.exists("Language", code):
			frappe.db.set_value("Language", code, "enabled", 1, update_modified=False)
		else:
			frappe.get_doc(
				{"doctype": "Language", "language_code": code, "language_name": name, "enabled": 1}
			).insert(ignore_permissions=True)


def _f(fieldname, label, fieldtype="Data", insert_after=None, **kw):
	field = {"fieldname": fieldname, "label": label, "fieldtype": fieldtype, "module": "SME Core"}
	if insert_after:
		field["insert_after"] = insert_after
	field.update(kw)
	return field


URGENCY = "Normal\nPriority\nLast minute"


def get_custom_fields() -> dict:
	"""Custom fields used by the member app, Delivery Planner, Floorstock and AutoCount bridge.

	All fieldnames start with ``sme_`` so they never clash with ERPNext's own.
	"""
	return {
		"Customer": [
			_f("sme_section", "SME ERP", "Section Break", "customer_name", collapsible=1),
			_f(
				"sme_autocount_code",
				"AutoCount debtor code",
				insert_after="sme_section",
				unique=1,
				in_standard_filter=1,
				search_index=1,
			),
			_f(
				"sme_member_phone",
				"Member phone (login)",
				insert_after="sme_autocount_code",
				options="Phone",
				search_index=1,
			),
			_f(
				"sme_source_id",
				"ID in member app",
				insert_after="sme_member_phone",
				read_only=1,
				search_index=1,
			),
		],
		"Item": [
			_f("sme_section", "SME ERP", "Section Break", "stock_uom", collapsible=1),
			_f(
				"sme_storage",
				"Storage",
				"Select",
				"sme_section",
				options="Dry\nChilled\nFrozen",
				default="Dry",
				in_standard_filter=1,
			),
			_f(
				"sme_autocount_code",
				"AutoCount item code",
				insert_after="sme_storage",
				unique=1,
				search_index=1,
			),
			_f(
				"sme_packets_per_carton", "Packets in one carton", "Int", "sme_autocount_code", non_negative=1
			),
			_f(
				"sme_hazard",
				"Chemical hazard",
				"Select",
				"sme_packets_per_carton",
				options="\nFlammable\nCorrosive\nToxic\nOxidiser\nIrritant\nCompressed gas\nEnvironmental hazard",
				in_standard_filter=1,
				description="Fill in for chemicals, paints, solvents and gases. Leave empty for safe items.",
			),
			_f(
				"sme_sds",
				"Safety Data Sheet (SDS)",
				"Attach",
				"sme_hazard",
				depends_on="sme_hazard",
				description="The supplier's SDS, in Bahasa Melayu and English.",
			),
			_f("sme_sds_date", "Date printed on the SDS", "Date", "sme_sds", depends_on="sme_hazard"),
		],
		"Address": [
			_f("sme_lat", "Map latitude", "Float", "pincode", precision="7"),
			_f("sme_lng", "Map longitude", "Float", "sme_lat", precision="7"),
		],
		"Sales Order": [
			_f("sme_section", "Delivery and collection", "Section Break", "delivery_date", collapsible=1),
			_f("sme_collection_date", "Collection date", "Date", "sme_section"),
			_f("sme_urgency", "Urgency", "Select", "sme_collection_date", options=URGENCY, default="Normal"),
			_f("sme_pickup_warehouse", "Pick up from", "Link", "sme_urgency", options="Warehouse"),
			_f("sme_col_break", "", "Column Break", "sme_pickup_warehouse"),
			_f("sme_window_from", "Deliver from", "Time", "sme_col_break"),
			_f("sme_window_to", "Deliver by", "Time", "sme_window_from"),
			_f("sme_source", "Came from", "Data", "sme_window_to", read_only=1),
			_f("sme_source_id", "ID in that tool", "Data", "sme_source", read_only=1, search_index=1),
		],
		"Sales Order Item": [
			_f("sme_party", "Party", "Data", "item_name", in_list_view=1, columns=1),
		],
		"Delivery Note": [
			_f("sme_section", "Signatures and delivery", "Section Break", "posting_time", collapsible=1),
			_f("sme_urgency", "Urgency", "Select", "sme_section", options=URGENCY, default="Normal"),
			_f("sme_window_from", "Deliver from", "Time", "sme_urgency"),
			_f("sme_window_to", "Deliver by", "Time", "sme_window_from"),
			_f("sme_col_break", "", "Column Break", "sme_window_to"),
			_f("sme_staff_signature", "Staff signature", "Signature", "sme_col_break", allow_on_submit=1),
			_f(
				"sme_member_signature",
				"Customer signature",
				"Signature",
				"sme_staff_signature",
				allow_on_submit=1,
			),
			_f("sme_received_by", "Received by", "Data", "sme_member_signature", allow_on_submit=1),
			_f(
				"sme_signed_pdf",
				"Signed delivery order (PDF)",
				"Attach",
				"sme_received_by",
				allow_on_submit=1,
			),
		],
		"Delivery Note Item": [
			_f("sme_party", "Party", "Data", "item_name", in_list_view=1, columns=1),
			_f("sme_collected", "Collected", "Check", "sme_party", allow_on_submit=1),
		],
		"Warehouse": [
			_f(
				"sme_rack_code",
				"Rack code (on the QR label)",
				"Data",
				"parent_warehouse",
				search_index=1,
				in_standard_filter=1,
			),
			_f("sme_level", "Rack level", "Int", "sme_rack_code"),
		],
	}

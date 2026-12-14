import frappe
from frappe.model.document import Document


class SMESettings(Document):
	pass


def get_settings() -> "SMESettings":
	return frappe.get_cached_doc("SME Settings")


def _file_path(file_url: str) -> str:
	if not file_url:
		return None
	return frappe.get_doc("File", {"file_url": file_url}).get_full_path()


@frappe.whitelist()
def create_racks(dry_run: int = 1) -> dict:
	"""Button on SME Settings: build the rack tree from the Rack list box."""
	frappe.only_for("System Manager")
	from sme_core.setup.warehouses import RackSpecError, create_rack_tree

	settings = get_settings()
	if not settings.company:
		frappe.throw("Pick the Company first, then save.")
	try:
		return create_rack_tree(settings.racks_text or "", settings.company, dry_run=bool(int(dry_run)))
	except RackSpecError as e:
		frappe.throw(str(e))


@frappe.whitelist()
def import_autocount(dry_run: int = 1) -> dict:
	"""Button on SME Settings: check or import the attached AutoCount listings."""
	frappe.only_for("System Manager")
	from sme_core.autocount.importer import run_import

	settings = get_settings()
	customers = _file_path(settings.autocount_customers_file)
	items = _file_path(settings.autocount_items_file)
	if not customers and not items:
		frappe.throw("Attach the AutoCount Debtor listing, the Stock item listing, or both, then save.")
	try:
		return run_import(customers=customers, items=items, dry_run=bool(int(dry_run)))
	except ValueError as e:
		frappe.throw(str(e))

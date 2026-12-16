import json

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


@frappe.whitelist()
def industry_templates() -> list[dict]:
	"""Button on SME Settings: the industries an owner can pick."""
	frappe.only_for("System Manager")
	from sme_core.setup.industry import list_templates

	return list_templates()


@frappe.whitelist()
def apply_industry_template(template: str, dry_run: int = 1) -> dict:
	"""Button on SME Settings: check, or set up, one industry template."""
	frappe.only_for("System Manager")
	from sme_core.setup.industry import TemplateError, apply_template

	settings = frappe.get_single("SME Settings")
	try:
		report = apply_template(template, settings.company, dry_run=bool(int(dry_run)))
	except TemplateError as e:
		frappe.throw(str(e))
	if not report["dry_run"]:
		log = json.loads(settings.industry_log or "[]") + report["log"]
		settings.industry_template = template
		settings.industry_applied_on = frappe.utils.now_datetime()
		settings.industry_log = json.dumps(log)
		settings.save()
	report.pop("log", None)
	return report


@frappe.whitelist()
def remove_industry_template() -> dict:
	"""Button on SME Settings: take back what the template made, except anything in use."""
	frappe.only_for("System Manager")
	from sme_core.setup.industry import remove_template

	settings = frappe.get_single("SME Settings")
	log = json.loads(settings.industry_log or "[]")
	if not log:
		frappe.throw("No template records to remove.")
	report = remove_template(log)
	still_there = [r for r in log if frappe.db.exists(r[0], r[1])]
	settings.industry_log = json.dumps(still_there)
	if not still_there:
		settings.industry_template = None
		settings.industry_applied_on = None
	settings.save()
	return report

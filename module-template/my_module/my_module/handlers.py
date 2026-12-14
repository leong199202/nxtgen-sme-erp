import frappe


def example(payload: dict, inbox=None) -> dict:
	"""Example handler. Create documents with frappe.get_doc(...).insert(), never SQL."""
	item = frappe.db.get_value("Item", payload.get("item_code"), ["name", "item_name"], as_dict=True)
	if not item:
		frappe.throw("Unknown item")
	return {"response": {"item": item.name, "name": item.item_name}}

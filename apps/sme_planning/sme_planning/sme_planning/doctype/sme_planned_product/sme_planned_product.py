import frappe
from frappe.model.document import Document


class SMEPlannedProduct(Document):
	def validate(self):
		if self.units_per_day and self.units_per_day < 0:
			frappe.throw("How many you make in a day cannot be below zero.")
		for f in ("output_override",):
			if self.get(f) and self.get(f) < 0:
				frappe.throw("A factor cannot be below zero.")
		for row in self.materials:
			if row.usage_override and row.usage_override < 0:
				frappe.throw("A factor cannot be below zero.")

	def on_update(self):
		# Recipe or plan changed: refresh the materials list from the BOM.
		if self.has_value_changed("bom") or self.has_value_changed("item_code"):
			from sme_planning.learn import refresh_materials

			if refresh_materials(self):
				self.db_update_all()

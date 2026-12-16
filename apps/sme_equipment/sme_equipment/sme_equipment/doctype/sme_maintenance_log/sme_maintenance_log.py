"""One thing done to a machine: a care job, a repair, a breakdown, a cleaning."""

import frappe
from frappe.model.document import Document
from frappe.utils import getdate


class SMEMaintenanceLog(Document):
	def validate(self):
		if self.kind == "Breakdown" and self.outcome == "OK":
			self.outcome = "Machine stopped"

	def after_insert(self):
		self.update_machine()

	def update_machine(self):
		"""Mark the care job as done and keep the machine's status in step."""
		machine = frappe.get_doc("SME Equipment", self.equipment)
		changed = False
		row = machine.task_row(self.task)
		if row and self.outcome != "Machine stopped" and (not row.last_done or getdate(self.date) >= getdate(row.last_done)):
			row.last_done = self.date
			changed = True
		new_status = None
		if self.outcome == "Machine stopped":
			new_status = "Not working"
		elif self.outcome == "Problem found" and machine.status == "Working":
			new_status = "Needs attention"
		elif self.kind == "Repair" and self.outcome == "OK" and machine.status in ("Not working", "Needs attention"):
			new_status = "Working"
		if new_status and machine.status != "Retired":
			machine.status = new_status
			changed = True
		if changed:
			machine.flags.ignore_permissions = True  # a floor worker may log a job without editing the machine
			machine.save()

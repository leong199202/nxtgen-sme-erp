"""A machine or piece of equipment in the factory, with its care plan.

Kept as our own record instead of ERPNext's Asset, because an Asset needs
fixed-asset accounts and depreciation (accounts stay in AutoCount for many
owners). Link the optional ``asset`` field when a business does use Assets.
"""

import frappe
from frappe.model.document import Document
from frappe.utils import add_days, add_months, add_years, cint, getdate, today

DUE_SOON_DAYS = 7


def next_due_date(last_done, every, unit, start=None):
	"""When a care job is due next: last time done (or the start date) plus the interval."""
	base = getdate(last_done or start or today())
	every = max(cint(every), 1)
	if unit == "Days":
		return add_days(base, every)
	if unit == "Weeks":
		return add_days(base, every * 7)
	if unit == "Years":
		return add_years(base, every)
	return add_months(base, every)


def care_status_for(next_due) -> str:
	if not next_due:
		return "No care plan"
	days = (getdate(next_due) - getdate(today())).days
	if days < 0:
		return "Overdue"
	if days <= DUE_SOON_DAYS:
		return "Due soon"
	return "OK"


class SMEEquipment(Document):
	def validate(self):
		if not (self.equipment_name or "").strip():
			self.equipment_name = self.kind or self.model or frappe._("New machine")
		start = getdate(self.creation) if self.creation else getdate(today())
		for row in self.tasks:
			row.next_due = next_due_date(row.last_done, row.every, row.unit, start)
		self.update_care_status()

	def update_care_status(self):
		dues = [getdate(r.next_due) for r in self.tasks if r.next_due]
		self.next_due = min(dues) if dues else None
		self.care_status = "OK" if self.status == "Retired" else care_status_for(self.next_due)

	def task_row(self, task: str):
		task = (task or "").strip().lower()
		return next((r for r in self.tasks if (r.task or "").strip().lower() == task), None) if task else None

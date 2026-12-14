import re

import frappe
from frappe.model.document import Document

# Roles that must never sign in with a 4-digit PIN: they need a real password.
PRIVILEGED_ROLES = {"Administrator", "System Manager", "Accounts Manager", "Stock Manager", "Sales Manager"}


class SMEFloorWorker(Document):
	def validate(self):
		pin = self.get("pin")
		# A Password field holds "*****" when the PIN was not changed in this save.
		if pin and not set(pin) <= {"*"}:
			if not re.fullmatch(r"\d{4}", pin):
				frappe.throw("The PIN must be exactly 4 digits.")
			if pin in ("0000", "1111", "1234", "4321", "2580"):
				frappe.throw("That PIN is too easy to guess. Pick another one.")
			self.failed_attempts = 0
			self.locked_until = None
		roles = set(frappe.get_roles(self.user))
		if roles & PRIVILEGED_ROLES:
			frappe.throw(
				f"{self.user} has a manager role. Managers sign in with their password, not a PIN."
			)

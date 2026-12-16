"""The nightly run. Works with no AI and no person present."""

from __future__ import annotations

import frappe
from frappe.utils import now_datetime

from sme_core.config import is_enabled
from sme_planning.learn import learn_all, settings, sync_products
from sme_planning.outlook import build


def nightly() -> None:
	if not is_enabled("planning"):
		return
	sync_products()
	learn_all()
	s = frappe.get_doc("SME Planning Settings")
	s.last_run = now_datetime()
	s.flags.ignore_permissions = True
	s.save()
	frappe.clear_document_cache("SME Planning Settings", "SME Planning Settings")
	if s.notify:
		send_morning_note(build())


def planners() -> list[str]:
	users = set()
	for role in ("SME Planner", "Manufacturing Manager"):
		users.update(
			frappe.get_all("Has Role", filters={"role": role, "parenttype": "User"}, pluck="parent")
		)
	if not users:
		users.update(frappe.get_all("Has Role", filters={"role": "System Manager", "parenttype": "User"}, pluck="parent"))
	users.discard("Administrator")
	users.discard("Guest")
	return sorted(u for u in users if frappe.db.get_value("User", u, "enabled"))


def note_text(data: dict) -> tuple[str, str] | None:
	urgent = [r for r in data["to_order"] if r["status"] in ("late", "today")]
	if not urgent:
		return None
	lines = []
	for r in urgent:
		when = "Order today" if r["status"] == "today" else f"Order now, {abs(r['days_to_order'])} day(s) late"
		lines.append(
			f"<li><b>{frappe.utils.escape_html(r['name'])}</b>: {when}. "
			f"Order {r['order_qty']:g} {frappe.utils.escape_html(r['uom'] or '')}. "
			f"Lasts {r['days_left']:g} working days, supplier needs {r['lead_time_days']:g} days.</li>"
		)
	subject = f"Order {len(urgent)} material(s) today"
	body = f"<ul>{''.join(lines)}</ul><p><a href=\"/plan\">Open the plan</a></p>"
	return subject, body


def send_morning_note(data: dict) -> int:
	note = note_text(data)
	if not note:
		return 0
	subject, body = note
	sent = 0
	for user in planners():
		frappe.get_doc(
			{
				"doctype": "Notification Log",
				"for_user": user,
				"type": "Alert",
				"subject": subject,
				"email_content": body,
				"document_type": "SME Planning Settings",
				"document_name": "SME Planning Settings",
			}
		).insert(ignore_permissions=True)
		sent += 1
	return sent

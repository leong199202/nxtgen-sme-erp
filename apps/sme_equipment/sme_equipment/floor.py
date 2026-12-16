"""Server side of the Machines screens in the floor app (/floor).

Floor workers can: see machines and their care jobs, add a machine by taking
two photos, tick a care job as done, and report a problem. Everything else
(details, manuals, emails, care plans) is done by the office in the desk.
"""

from __future__ import annotations

import base64
import binascii

import frappe
from frappe import _
from frappe.utils import cint, getdate, today

from sme_core import ai
from sme_core.floor.api import _require_floor_user

MAX_PHOTO_BYTES = 6 * 1024 * 1024  # the phone shrinks photos first; this is a safety net
PHOTO_TYPES = {b"\xff\xd8\xff": ("jpg", "image/jpeg"), b"\x89PNG": ("png", "image/png"), b"RIFF": ("webp", "image/webp")}


def _decode_photo(data_url: str | None) -> tuple[bytes, str] | None:
	if not data_url:
		return None
	raw = data_url.split(",", 1)[1] if data_url.startswith("data:") else data_url
	try:
		data = base64.b64decode(raw, validate=True)
	except (binascii.Error, ValueError):
		frappe.throw(_("The photo could not be read."))
	if len(data) > MAX_PHOTO_BYTES:
		frappe.throw(_("The photo is too big."))
	for magic, (ext, _mime) in PHOTO_TYPES.items():
		if data.startswith(magic):
			return data, ext
	frappe.throw(_("Only photos can be added."))


def _attach(doctype: str, name: str, field: str, photo: tuple[bytes, str], label: str) -> str:
	data, ext = photo
	f = frappe.get_doc({
		"doctype": "File", "file_name": f"{name}-{label}.{ext}", "content": data, "is_private": 1,
		"attached_to_doctype": doctype, "attached_to_name": name, "attached_to_field": field,
	}).insert(ignore_permissions=True)
	return f.file_url


def _due_text(next_due) -> dict:
	if not next_due:
		return {"state": "none", "days": None}
	days = (getdate(next_due) - getdate(today())).days
	return {"state": "overdue" if days < 0 else "soon" if days <= 7 else "ok", "days": days}


@frappe.whitelist(methods=["GET"])
def machines() -> dict:
	_require_floor_user()
	rows = frappe.get_all(
		"SME Equipment",
		filters={"status": ("!=", "Retired")},
		fields=["name", "equipment_name", "photo", "location", "status", "care_status", "next_due"],
		order_by="equipment_name asc",
		limit_page_length=500,
	)
	return {
		"machines": [
			{
				"id": r.name, "name": r.equipment_name, "photo": r.photo, "location": r.location,
				"status": r.status, "care": r.care_status, "due": _due_text(r.next_due),
			}
			for r in rows
		],
		"can_add": True,
	}


@frappe.whitelist(methods=["GET"])
def summary() -> dict:
	"""Count for the home tile badge."""
	_require_floor_user()
	return {
		"attention": frappe.db.count("SME Equipment", {"status": ("!=", "Retired"), "care_status": "Overdue"})
		+ frappe.db.count("SME Equipment", {"status": "Not working"}),
	}


@frappe.whitelist(methods=["GET"])
def machine(id: str) -> dict:
	_require_floor_user()
	doc = frappe.get_doc("SME Equipment", id)
	doc.check_permission("read")
	logs = frappe.get_all(
		"SME Maintenance Log",
		filters={"equipment": doc.name},
		fields=["date", "kind", "task", "outcome", "photo", "owner"],
		order_by="date desc, creation desc",
		limit_page_length=6,
		ignore_permissions=True,  # the history is shared on the floor; workers only add their own
	)
	return {
		"id": doc.name,
		"name": doc.equipment_name,
		"photo": doc.photo,
		"label_photo": doc.nameplate_photo,
		"location": doc.location,
		"status": doc.status,
		"brand": doc.brand,
		"model": doc.model,
		"manual": doc.manual_file or doc.manual_url,
		"tasks": sorted(
			[
				{"task": r.task, "every": r.every, "unit": r.unit, "last_done": str(r.last_done or ""),
				 "legal": cint(r.legal), "due": _due_text(r.next_due)}
				for r in doc.tasks
			],
			key=lambda t: t["due"]["days"] if t["due"]["days"] is not None else 99999,
		),
		"history": [
			{"date": str(l.date), "kind": l.kind, "task": l.task, "outcome": l.outcome,
			 "by": frappe.utils.get_fullname(l.owner)}
			for l in logs
		],
	}


@frappe.whitelist(methods=["POST"])
def add_machine(photo: str, label_photo: str | None = None, location: str | None = None) -> dict:
	"""A worker photographs a new machine (and its label). The office checks the details later."""
	_require_floor_user()
	main = _decode_photo(photo)
	if not main:
		frappe.throw(_("Take a photo of the machine first."))
	label = _decode_photo(label_photo)
	doc = frappe.get_doc({
		"doctype": "SME Equipment",
		"equipment_name": _("New machine"),
		"location": (location or "").strip()[:140] or None,
		"details_checked": 0,
	}).insert(ignore_permissions=True)
	doc.photo = _attach("SME Equipment", doc.name, "photo", main, "machine")
	if label:
		doc.nameplate_photo = _attach("SME Equipment", doc.name, "nameplate_photo", label, "label")
	doc.flags.ignore_permissions = True
	doc.save()
	if label and ai.enabled():
		frappe.enqueue("sme_equipment.api.read_label_job", name=doc.name, queue="short", enqueue_after_commit=True)
	return {"ok": True, "id": doc.name, "reading": bool(label and ai.enabled())}


@frappe.whitelist(methods=["POST"])
def log_job(id: str, kind: str = "Care job", task: str | None = None, outcome: str = "OK",
            photo: str | None = None, notes: str | None = None) -> dict:
	"""A worker ticks a care job as done, or reports a problem."""
	_require_floor_user()
	if kind not in ("Care job", "Breakdown", "Cleaning", "Inspection"):
		frappe.throw(_("Unknown kind of job."))
	if outcome not in ("OK", "Problem found", "Machine stopped"):
		frappe.throw(_("Unknown result."))
	machine = frappe.get_doc("SME Equipment", id)
	machine.check_permission("read")
	if task and not machine.task_row(task):
		frappe.throw(_("This machine has no care job called {0}.").format(task))
	log = frappe.get_doc({
		"doctype": "SME Maintenance Log",
		"equipment": machine.name,
		"date": today(),
		"kind": kind,
		"task": task,
		"outcome": outcome,
		"notes": (notes or "").strip()[:1000] or None,
		"done_by": frappe.session.user,
	})
	log.insert(ignore_permissions=True)
	pic = _decode_photo(photo)
	if pic:
		log.db_set("photo", _attach("SME Maintenance Log", log.name, "photo", pic, "job"))
	if outcome != "OK":
		_tell_office(machine, log)
	return {"ok": True, "log": log.name}


def _tell_office(machine, log) -> None:
	"""A problem on the floor becomes a to-do for whoever looks after the machine."""
	user = machine.looked_after_by
	if not user:
		return
	frappe.get_doc({
		"doctype": "ToDo",
		"allocated_to": user,
		"reference_type": "SME Maintenance Log",
		"reference_name": log.name,
		"description": _("{0} on {1}, reported by {2}").format(
			_(log.outcome), machine.equipment_name, frappe.utils.get_fullname(frappe.session.user)),
		"date": today(),
		"priority": "High" if log.outcome == "Machine stopped" else "Medium",
	}).insert(ignore_permissions=True)

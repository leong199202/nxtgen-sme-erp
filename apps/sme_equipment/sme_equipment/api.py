"""Office (desk) actions on a machine: read the label, find the manual, ask the
supplier, suggest care jobs. Each one works without AI; AI only fills drafts
that a person checks and saves.
"""

from __future__ import annotations

import ipaddress
import json
import socket
from urllib.parse import quote_plus, urljoin, urlparse

import frappe
import requests
from frappe import _
from frappe.utils import cint, get_fullname, now_datetime, today

from sme_core import ai
from sme_core.config import is_enabled
from sme_equipment import starters

MAX_MANUAL_MB = 50
LABEL_FIELDS = ("brand", "model", "serial_no", "year_made", "power", "kind")


def _machine(name: str, perm: str = "write"):
	doc = frappe.get_doc("SME Equipment", name)
	doc.check_permission(perm)
	return doc


def _file_bytes(file_url: str) -> tuple[bytes, str]:
	f = frappe.get_doc("File", {"file_url": file_url})
	data = f.get_content()
	if isinstance(data, str):
		data = data.encode()
	name = (f.file_name or file_url).lower()
	mime = "image/png" if name.endswith(".png") else "image/webp" if name.endswith(".webp") else "image/jpeg"
	if name.endswith(".pdf"):
		mime = "application/pdf"
	return data, mime


# ---------------------------------------------------------------- what can be offered


@frappe.whitelist(methods=["GET"])
def options(name: str) -> dict:
	"""Which buttons the form shows, so nothing is offered that cannot work."""
	doc = _machine(name, "read")
	return {
		"ai": ai.status(),
		"search_links": search_links(doc),
		"kinds": starters.kinds(),
	}


# ---------------------------------------------------------------- read the label (AI)

LABEL_PROMPT = """These are photos of a factory machine and of its nameplate (the metal or sticker label).
Read the nameplate. Fill in only what you can actually read; use null when unsure. Do not guess serial numbers.
Return JSON with these keys:
 "brand": maker's name,
 "model": model number or name,
 "serial_no": serial number,
 "year_made": 4-digit year as a number,
 "power": power and voltage as written (for example "7.5 kW 415 V 50 Hz"),
 "kind": what type of machine this is, in plain English (for example "Air compressor", "Blast freezer", "CNC router"),
 "maker_contact": any phone, email or website printed on the label,
 "notes": one short sentence on anything else useful (for example a pressure rating), or null."""


def read_label_now(doc) -> dict:
	"""Ask the AI to read the nameplate photo and fill EMPTY fields only. Returns what it read."""
	images = []
	for field in ("nameplate_photo", "photo"):
		if doc.get(field):
			try:
				images.append(_file_bytes(doc.get(field)))
			except Exception:
				pass
	if not images:
		raise ai.AINotAvailable(_("Add a photo of the label first."))
	data = ai.ask_json(LABEL_PROMPT, images=images[:2], max_tokens=2000)
	filled = []
	for field in LABEL_FIELDS:
		value = data.get(field)
		if value in (None, "", "null") or doc.get(field):
			continue
		if field == "year_made":
			value = cint(value)
			if not 1950 <= value <= now_datetime().year:
				continue
		doc.set(field, str(value)[:140] if field != "year_made" else value)
		filled.append(field)
	if not doc.equipment_name or doc.equipment_name == _("New machine"):
		doc.equipment_name = " ".join(x for x in (doc.brand, doc.kind or doc.model) if x)[:140] or doc.equipment_name
	notes = [f"{k}: {data.get(k)}" for k in ("maker_contact", "notes") if data.get(k)]
	doc.ai_notes = "\n".join([_("Read from the label photo. Please check.")] + notes)
	doc.ai_read_on = now_datetime()
	return {"filled": filled, "read": data}


@frappe.whitelist(methods=["POST"])
def read_label(name: str) -> dict:
	doc = _machine(name)
	try:
		result = read_label_now(doc)
	except ai.AINotAvailable as e:
		return {"ok": False, "message": str(e)}
	doc.save()
	return {"ok": True, **result}


def read_label_job(name: str) -> None:
	"""Background job after a phone adds a machine. Quietly does nothing without AI."""
	if not ai.enabled():
		return
	doc = frappe.get_doc("SME Equipment", name)
	try:
		read_label_now(doc)
	except ai.AINotAvailable:
		return
	doc.flags.ignore_permissions = True
	doc.save()


# ---------------------------------------------------------------- find the manual


def search_links(doc) -> list[dict]:
	"""Plain web-search links the office can open. Works with no AI."""
	words = " ".join(x for x in (doc.brand, doc.model) if x).strip()
	if not words:
		words = (doc.kind or doc.equipment_name or "").strip()
	if not words:
		return []
	return [
		{"label": _("Search for the manual (PDF)"), "url": f"https://www.google.com/search?q={quote_plus(words + ' manual pdf')}"},
		{"label": _("Search for the service manual"), "url": f"https://www.google.com/search?q={quote_plus(words + ' service maintenance manual')}"},
		{"label": _("Search ManualsLib"), "url": f"https://www.manualslib.com/a/{quote_plus(words)}.html"},
	]


FIND_PROMPT = """Find the instruction / operation / service manual for this machine:
brand: {brand}
model: {model}
type: {kind}
Search the web. Prefer the maker's own website and direct PDF links. Do not invent links: only give URLs you saw in search results.
Also find how to contact the maker or its Malaysian distributor about manuals (email or contact page), if you can.
Return JSON:
 "manuals": list of up to 3 objects {{"title": str, "url": str, "from_maker": true/false}},
 "contact": {{"name": str or null, "email": str or null, "phone": str or null, "url": str or null}},
 "maintenance": list of up to 10 objects {{"task": str, "every": number, "unit": "Days"|"Weeks"|"Months"|"Years"}} if the manual or maker's page gives a maintenance schedule, else [],
 "note": one short sentence for the owner."""


@frappe.whitelist(methods=["POST"])
def find_manual(name: str) -> dict:
	"""Search the web for the manual with AI. Never saves a link by itself: the office picks one."""
	doc = _machine(name)
	if not (doc.brand or doc.model):
		return {"ok": False, "message": _("Fill in the brand and model first (or read the label photo).")}
	if not ai.status()["web"]:
		return {"ok": False, "message": _("Web search needs the Claude API in SME AI Settings. Use the search links instead."),
		        "links": search_links(doc)}
	try:
		data = ai.ask_json(FIND_PROMPT.format(brand=doc.brand or "", model=doc.model or "", kind=doc.kind or ""),
		                   web=True, max_tokens=6000)
	except ai.AINotAvailable as e:
		return {"ok": False, "message": str(e), "links": search_links(doc)}
	manuals = [
		m for m in (data.get("manuals") or [])
		if isinstance(m, dict) and str(m.get("url", "")).startswith(("https://", "http://"))
	][:3]
	contact = data.get("contact") if isinstance(data.get("contact"), dict) else {}
	if not manuals and doc.manual_status == "Not looked for yet":
		doc.manual_status = "Not found online"
		doc.manual_notes = (data.get("note") or _("No manual found online.")) + _(" Searched on {0}.").format(today())
		doc.save()
	return {
		"ok": True,
		"manuals": manuals,
		"contact": contact,
		"maintenance": _clean_tasks(data.get("maintenance"), "Manual"),
		"note": data.get("note"),
		"links": search_links(doc),
	}


@frappe.whitelist(methods=["POST"])
def use_manual_link(name: str, url: str, title: str = "") -> dict:
	doc = _machine(name)
	if not str(url).startswith(("https://", "http://")):
		frappe.throw(_("That is not a web link."))
	doc.manual_url = url[:500]
	if doc.manual_status != "Have a copy":
		doc.manual_status = "Found online"
	if title:
		doc.manual_notes = (_("Found online: {0}").format(title))[:500]
	doc.save()
	return {"ok": True}


def _safe_public_url(url: str) -> None:
	"""Only fetch public web addresses, never the office network or this server."""
	parts = urlparse(url)
	if parts.scheme not in ("https", "http") or not parts.hostname:
		frappe.throw(_("Only web links (https://...) can be saved."))
	try:
		infos = socket.getaddrinfo(parts.hostname, parts.port or (443 if parts.scheme == "https" else 80))
	except socket.gaierror:
		frappe.throw(_("Could not reach {0}.").format(parts.hostname))
	for info in infos:
		ip = ipaddress.ip_address(info[4][0])
		if not ip.is_global:
			frappe.throw(_("That link points inside a private network and cannot be saved."))


@frappe.whitelist(methods=["POST"])
def save_manual_copy(name: str, url: str | None = None) -> dict:
	"""Download the manual PDF and keep a private copy, so it is there even if the link dies."""
	doc = _machine(name)
	url = url or doc.manual_url
	if not url:
		frappe.throw(_("There is no manual link to save."))
	limit = MAX_MANUAL_MB * 1024 * 1024
	for _hop in range(4):
		_safe_public_url(url)
		r = requests.get(url, stream=True, timeout=60, allow_redirects=False,
		                 headers={"User-Agent": "Mozilla/5.0 (SME ERP manual saver)"})
		if r.is_redirect and r.headers.get("location"):
			url = urljoin(url, r.headers["location"])
			continue
		break
	else:
		frappe.throw(_("The link sends us around in circles."))
	r.raise_for_status()
	chunks, size = [], 0
	for chunk in r.iter_content(1024 * 256):
		size += len(chunk)
		if size > limit:
			frappe.throw(_("The file is bigger than {0} MB.").format(MAX_MANUAL_MB))
		chunks.append(chunk)
	data = b"".join(chunks)
	if not data.startswith(b"%PDF"):
		return {"ok": False, "message": _("That link is a web page, not a PDF file. Open it and download the PDF by hand, then attach it.")}
	filename = (urlparse(url).path.rsplit("/", 1)[-1] or "manual.pdf")[:100]
	if not filename.lower().endswith(".pdf"):
		filename += ".pdf"
	f = frappe.get_doc({
		"doctype": "File", "file_name": filename, "content": data, "is_private": 1,
		"attached_to_doctype": "SME Equipment", "attached_to_name": doc.name, "attached_to_field": "manual_file",
	}).insert()
	doc.manual_file = f.file_url
	doc.manual_status = "Have a copy"
	doc.save()
	return {"ok": True, "file_url": f.file_url}


# ---------------------------------------------------------------- ask the supplier (email draft)

EMAIL = {
	"en": {
		"subject": "Request for instruction manual: {machine}",
		"body": """Dear {contact},

We use the following machine at {company}:

{details}

Could you please send us the instruction manual and the service / maintenance manual (PDF if possible), including the recommended maintenance schedule and spare parts list?

Thank you very much.

Best regards,
{sender}
{company}{phone_line}""",
	},
	"ms": {
		"subject": "Permohonan manual arahan: {machine}",
		"body": """Kepada {contact},

Kami menggunakan mesin berikut di {company}:

{details}

Mohon jasa baik pihak tuan/puan untuk menghantar manual arahan dan manual servis / penyelenggaraan (PDF jika ada), termasuk jadual penyelenggaraan yang disyorkan dan senarai alat ganti.

Terima kasih.

Yang benar,
{sender}
{company}{phone_line}""",
	},
	"zh": {
		"subject": "索取使用说明书：{machine}",
		"body": """{contact} 您好，

我们 {company} 正在使用以下机器：

{details}

请问能否提供这台机器的使用说明书和保养/维修手册（最好是 PDF），包括建议的保养时间表和零件清单？

非常感谢。

此致，
{sender}
{company}{phone_line}""",
	},
}

DETAIL_LABELS = {
	"en": {"kind": "Type", "brand": "Brand", "model": "Model", "serial_no": "Serial number", "year_made": "Year", "power": "Power", "purchase_date": "Bought on"},
	"ms": {"kind": "Jenis", "brand": "Jenama", "model": "Model", "serial_no": "No. siri", "year_made": "Tahun", "power": "Kuasa", "purchase_date": "Tarikh beli"},
	"zh": {"kind": "类型", "brand": "品牌", "model": "型号", "serial_no": "序列号", "year_made": "年份", "power": "功率", "purchase_date": "购买日期"},
}


def supplier_email_for(doc) -> str:
	if doc.supplier_email:
		return doc.supplier_email
	if doc.supplier:
		email = frappe.db.get_value("Supplier", doc.supplier, "email_id")
		if email:
			return email
	return ""


@frappe.whitelist(methods=["GET"])
def draft_manual_request(name: str, language: str = "en") -> dict:
	"""A ready-to-edit email asking the supplier for the manual. Nothing is sent here:
	the office reads it, changes it if they like, and presses Send themselves."""
	doc = _machine(name, "read")
	lang = language if language in EMAIL else "en"
	labels = DETAIL_LABELS[lang]
	details = "\n".join(f"- {labels[f]}: {doc.get(f)}" for f in labels if doc.get(f))
	company = frappe.db.get_single_value("SME Settings", "company") or frappe.defaults.get_global_default("company") or ""
	phone = frappe.db.get_value("User", frappe.session.user, "mobile_no") or ""
	contact = doc.supplier_contact_name or {"en": "Sir / Madam", "ms": "Tuan / Puan", "zh": "负责人"}[lang]
	machine = " ".join(x for x in (doc.brand, doc.model) if x) or doc.equipment_name
	values = dict(
		machine=machine, contact=contact, company=company, details=details or f"- {doc.equipment_name}",
		sender=get_fullname(frappe.session.user), phone_line=f"\n{phone}" if phone else "",
	)
	has_photo = bool(doc.nameplate_photo)
	return {
		"recipients": supplier_email_for(doc),
		"subject": EMAIL[lang]["subject"].format(**values),
		"message": EMAIL[lang]["body"].format(**values),
		"attach_label_photo": has_photo,
		"label_photo": doc.nameplate_photo if has_photo else None,
	}


def on_communication(doc, method=None):
	"""When an email about a machine's manual goes out, remember that we asked."""
	if doc.reference_doctype != "SME Equipment" or doc.sent_or_received != "Sent" or doc.communication_medium != "Email":
		return
	subject = (doc.subject or "").lower()
	if not any(w in subject for w in ("manual", "说明书")):
		return
	machine = frappe.get_doc("SME Equipment", doc.reference_name)
	if machine.manual_status in ("Have a copy",):
		return
	machine.manual_status = "Asked supplier"
	machine.manual_asked_on = today()
	machine.flags.ignore_permissions = True
	machine.save()


@frappe.whitelist(methods=["POST"])
def mark_asked(name: str) -> dict:
	"""For owners who sent the email from their own phone or email app."""
	doc = _machine(name)
	if doc.manual_status != "Have a copy":
		doc.manual_status = "Asked supplier"
	doc.manual_asked_on = today()
	doc.save()
	return {"ok": True}


# ---------------------------------------------------------------- care jobs (recommended maintenance)


def _clean_tasks(rows, source: str) -> list[dict]:
	out = []
	for r in rows or []:
		if not isinstance(r, dict) or not str(r.get("task") or "").strip():
			continue
		unit = r.get("unit") if r.get("unit") in ("Days", "Weeks", "Months", "Years") else "Months"
		every = max(cint(r.get("every") or 1), 1)
		out.append({
			"task": str(r["task"]).strip()[:140], "every": every, "unit": unit, "source": source,
			"how": str(r.get("how") or "")[:500], "legal": cint(r.get("legal")),
		})
	return out[:20]


MANUAL_PROMPT = """This is the manual of a factory machine ({machine}).
List the maintenance the maker recommends: every routine job with how often to do it.
Use the maker's own intervals. If the manual gives running hours, convert using {hours} running hours a day.
Return JSON: {{"tasks": [{{"task": short instruction, "every": number, "unit": "Days"|"Weeks"|"Months"|"Years", "how": one sentence or ""}}]}}
Give at most 15 tasks, most frequent first."""


def _manual_text(file_url: str, max_chars: int = 60000) -> str:
	from pypdf import PdfReader
	import io

	data, _mime = _file_bytes(file_url)
	reader = PdfReader(io.BytesIO(data))
	text = []
	for page in reader.pages[:60]:
		text.append(page.extract_text() or "")
		if sum(len(t) for t in text) > max_chars:
			break
	return "\n".join(text)[:max_chars]


@frappe.whitelist(methods=["POST"])
def suggest_tasks(name: str, use_manual: int = 1, hours_per_day: int = 8) -> dict:
	"""Care jobs to choose from. From the manual (with AI) when there is one, else from
	the industry template or the starter list (no AI). Nothing is added until the office picks."""
	doc = _machine(name)
	result = {"source": None, "tasks": [], "message": ""}
	machine = " ".join(x for x in (doc.brand, doc.model, doc.kind) if x) or doc.equipment_name
	if cint(use_manual) and doc.manual_file and doc.manual_file.lower().endswith(".pdf") and ai.enabled():
		try:
			prompt = MANUAL_PROMPT.format(machine=machine, hours=cint(hours_per_day) or 8)
			if ai.settings().provider == "Claude API":
				pdf, _mime = _file_bytes(doc.manual_file)
				data = ai.ask_json(prompt, pdf=pdf, max_tokens=4000)
			else:
				data = ai.ask_json(prompt + "\n\nManual text:\n" + _manual_text(doc.manual_file), max_tokens=4000)
			tasks = _clean_tasks(data.get("tasks"), "Manual")
			if tasks:
				return {"source": "manual", "tasks": tasks,
				        "message": _("Read from the manual by AI. Please check each one against the manual.")}
		except ai.AINotAvailable as e:
			result["message"] = _("Could not read the manual with AI ({0}). Showing common practice instead.").format(e)
		except Exception:
			frappe.log_error(title="Could not read machine manual")
			result["message"] = _("Could not read the manual. Showing common practice instead.")
	s = starters.suggest(doc.kind, doc.equipment_name, doc.model)
	result.update(source=s["from"], tasks=s["tasks"], matched=s.get("matched"))
	if not result["message"]:
		result["message"] = (
			_("Common practice for: {0}. Check against the maker's manual.").format(s["matched"])
			if s.get("matched") else _("General care jobs for any machine. Change them to suit this one.")
		)
	return result


@frappe.whitelist(methods=["POST"])
def add_tasks(name: str, tasks: str | list) -> dict:
	"""Add the care jobs the office ticked. Skips jobs the machine already has."""
	doc = _machine(name)
	rows = json.loads(tasks) if isinstance(tasks, str) else tasks
	added = 0
	for row in _clean_tasks(rows, "Our own"):
		src = next((r.get("source") for r in rows if isinstance(r, dict) and str(r.get("task", "")).strip()[:140] == row["task"]), None)
		if src in ("Our own", "Manual", "Supplier", "Law", "Common practice", "AI suggestion"):
			row["source"] = src
		if doc.task_row(row["task"]):
			continue
		doc.append("tasks", row)
		added += 1
	doc.save()
	return {"ok": True, "added": added}


# ---------------------------------------------------------------- daily check


def daily() -> None:
	"""Refresh every machine's care status and give overdue jobs a to-do."""
	if not is_enabled("equipment"):
		return
	for name in frappe.get_all("SME Equipment", filters={"status": ("!=", "Retired")}, pluck="name"):
		doc = frappe.get_doc("SME Equipment", name)
		before = (doc.care_status, str(doc.next_due or ""))
		doc.update_care_status()
		if (doc.care_status, str(doc.next_due or "")) != before:
			frappe.db.set_value("SME Equipment", name, {"care_status": doc.care_status, "next_due": doc.next_due},
			                    update_modified=False)
		if doc.care_status == "Overdue" and doc.looked_after_by:
			_todo_for_overdue(doc)
	frappe.db.commit()


def _todo_for_overdue(doc) -> None:
	if frappe.db.exists("ToDo", {"reference_type": "SME Equipment", "reference_name": doc.name, "status": "Open",
	                             "allocated_to": doc.looked_after_by}):
		return
	late = [r.task for r in doc.tasks if r.next_due and str(r.next_due) < today()]
	frappe.get_doc({
		"doctype": "ToDo",
		"allocated_to": doc.looked_after_by,
		"reference_type": "SME Equipment",
		"reference_name": doc.name,
		"description": _("Care job overdue on {0}: {1}").format(doc.equipment_name, ", ".join(late[:5])),
		"date": today(),
		"priority": "Medium",
	}).insert(ignore_permissions=True)

"""Server side of the setup guide at /start. Only a System Manager may use it."""

import json

import frappe

from sme_core import config
from sme_core.setup.install import LANGUAGES


def _only_owner() -> None:
	frappe.only_for("System Manager")


@frappe.whitelist(methods=["GET"])
def status() -> dict:
	"""What the guide shows: the current answers and the choices."""
	_only_owner()
	s = frappe.get_single("SME Settings")
	b = config.brand()
	return {
		"business_name": s.business_name or "",
		"brand_color": b["color"],
		"logo": b["logo"],
		"language": b["language"],
		"languages": [{"code": c, "name": n} for c, n in LANGUAGES.items()],
		"company": s.company or "",
		"modules": [m for m in config.modules() if m["key"] != config.CORE_KEY],
		"done": bool(s.setup_done),
	}


@frappe.whitelist(methods=["POST"])
def save(business_name: str, brand_color: str = "", language: str = "en", modules: str = "{}") -> dict:
	"""Save the guide's answers. `modules` is JSON like {"planning": 1, "equipment": 0}."""
	_only_owner()
	name = (business_name or "").strip()
	if not name:
		frappe.throw("Please type the name of your business.")
	if len(name) > 60:
		frappe.throw("Please use a shorter business name (60 letters at most).")
	if language not in LANGUAGES:
		frappe.throw("That language is not one of the six.")
	try:
		choices = json.loads(modules or "{}")
	except ValueError:
		frappe.throw("The module list could not be read.")
	if not isinstance(choices, dict):
		frappe.throw("The module list could not be read.")

	s = frappe.get_single("SME Settings")
	s.business_name = name
	s.brand_color = config.clean_color(brand_color)
	s.default_language = language if frappe.db.exists("Language", language) else s.default_language
	known = {r.module_key: r for r in s.get("modules") or []}
	for key, on in choices.items():
		if key in known:
			known[key].enabled = 1 if int(on) else 0
	s.setup_done = 1
	s.save()
	frappe.clear_cache()
	return {"ok": True}

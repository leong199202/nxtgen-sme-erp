"""Business-specific choices, read from SME Settings instead of written in code.

Everything that differs from one business to the next lives here: the name and
colour on the screens, which modules are switched on, and the default language.
Code elsewhere asks this file; it never hard-codes a business.

A module (an app made from `module-template/`) announces itself with the
`sme_modules` hook, so the owner can switch it on or off in SME Settings and in
the setup guide at /start. Nothing is deleted when a module is switched off:
its screens and nightly jobs stop, its data stays.
"""

import re

import frappe

DEFAULT_COLOR = "#14212b"  # the floor app's dark ink
HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")
CORE_KEY = "core"


def clean_color(value: str | None) -> str:
	"""A safe #rrggbb colour, or the default. Anything else could break a page."""
	value = (value or "").strip()
	return value.lower() if HEX_COLOR.match(value) else DEFAULT_COLOR


def ink_for(color: str) -> str:
	"""Black or white text, whichever reads better on this background."""
	r, g, b = (int(clean_color(color)[i : i + 2], 16) for i in (1, 3, 5))
	luminance = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255
	return "#14212b" if luminance > 0.6 else "#ffffff"


def merge_modules(registered: list[dict], saved: dict[str, int]) -> list[dict]:
	"""Registered modules with the owner's on/off choice.

	`saved` maps key -> 0/1 from SME Settings. A module the owner has never
	seen follows its own `default_on` (1 if it does not say).
	"""
	out = []
	seen = set()
	for m in registered:
		key = m.get("key")
		if not key or key in seen:
			continue
		seen.add(key)
		default = int(m.get("default_on", 1))
		out.append(
			{
				"key": key,
				"title": m.get("title") or key.replace("_", " ").title(),
				"description": m.get("description") or "",
				"icon": m.get("icon") or "",
				"enabled": int(saved.get(key, default)),
			}
		)
	return out


def registered_modules() -> list[dict]:
	"""Every module that used the `sme_modules` hook, core first."""
	found = [
		{
			"key": CORE_KEY,
			"title": "Core",
			"description": "Settings, racks, the floor app and outside tools. Always on.",
		}
	]
	for app in frappe.get_installed_apps():
		for entry in frappe.get_hooks("sme_modules", app_name=app) or []:
			if isinstance(entry, dict):
				found.append(entry)
	return found


def modules() -> list[dict]:
	saved = {}
	if frappe.db.exists("DocType", "SME Module Switch"):
		rows = frappe.get_all(
			"SME Module Switch",
			filters={"parent": "SME Settings", "parenttype": "SME Settings"},
			fields=["module_key", "enabled"],
		)
		saved = {r.module_key: int(r.enabled) for r in rows}
	merged = merge_modules(registered_modules(), saved)
	for m in merged:
		if m["key"] == CORE_KEY:
			m["enabled"] = 1
	return merged


def is_enabled(key: str) -> bool:
	"""Is this module switched on? Unknown keys count as on, so nothing breaks."""
	for m in modules():
		if m["key"] == key:
			return bool(m["enabled"])
	return True


def brand() -> dict:
	"""What the screens show as the business: name, colour, logo, language."""
	s = frappe.get_cached_doc("SME Settings")
	color = clean_color(s.get("brand_color"))
	return {
		"name": (s.get("business_name") or "").strip() or "Our factory",
		"color": color,
		"ink": ink_for(color),
		"logo": s.get("logo") or "",
		"language": s.get("default_language") or "en",
	}


def sync_modules() -> None:
	"""Add a row in SME Settings for each new module. Never changes a choice."""
	if not frappe.db.exists("DocType", "SME Module Switch"):
		return
	settings = frappe.get_single("SME Settings")
	have = {r.module_key for r in settings.get("modules") or []}
	added = False
	for m in merge_modules(registered_modules(), {}):
		if m["key"] == CORE_KEY or m["key"] in have:
			continue
		settings.append(
			"modules",
			{
				"module_key": m["key"],
				"title": m["title"],
				"description": m["description"],
				"enabled": m["enabled"],
			},
		)
		added = True
	if added:
		settings.flags.ignore_permissions = True
		settings.save()

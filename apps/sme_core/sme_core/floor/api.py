"""Server side of the floor app (/floor).

The floor app is for factory and store workers on their phones. It is meant
for the office network only: the tunnel publishes /api/v1, never these.
"""

import hmac

import frappe
from frappe.rate_limiter import rate_limit
from frappe.sessions import get_csrf_token
from frappe.utils import add_to_date, cint, flt, get_datetime, now_datetime
from frappe.utils.password import get_decrypted_password

from sme_core.config import is_enabled
from sme_core.sme_core.doctype.sme_floor_worker.sme_floor_worker import PRIVILEGED_ROLES

MAX_WRONG_PINS = 5
LOCK_MINUTES = 15
FLOOR_ROLES = {"SME Floor Worker", "SME Supervisor"}


def _require_floor_user() -> None:
	if frappe.session.user == "Guest":
		raise frappe.AuthenticationError
	roles = set(frappe.get_roles())
	if not roles & (FLOOR_ROLES | {"System Manager", "Stock User", "Stock Manager"}):
		frappe.throw("You cannot use the floor app.", frappe.PermissionError)


@frappe.whitelist(allow_guest=True, methods=["GET"])
@rate_limit(limit=120, seconds=60)
def app_config() -> dict:
	"""Name, colour and logo for the sign-in screens, and which modules are on.

	Public on purpose (it is shown before sign-in), so it holds nothing private.
	"""
	from sme_core import config

	b = config.brand()
	return {
		"name": b["name"],
		"color": b["color"],
		"ink": b["ink"],
		"logo": b["logo"],
		"language": b["language"],
		"modules": [m["key"] for m in config.modules() if m["enabled"]],
	}


@frappe.whitelist(allow_guest=True, methods=["GET"])
@rate_limit(limit=120, seconds=60)
def workers() -> list[dict]:
	"""Photos and first names for the sign-in screen."""
	rows = frappe.get_all(
		"SME Floor Worker",
		filters={"enabled": 1},
		fields=["name", "display_name", "photo", "language"],
		order_by="display_name asc",
	)
	return [{"id": r.name, "name": r.display_name, "photo": r.photo, "language": r.language} for r in rows]


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=30, seconds=60)
def sign_in(worker: str, pin: str) -> dict:
	"""Check a worker's PIN and start their session.

	Answers {"ok": true} or {"ok": false, "reason": "wrong_pin" | "locked", ...}
	so the screen can show a picture and play the right voice line.
	"""
	doc = frappe.db.get_value(
		"SME Floor Worker",
		{"name": worker, "enabled": 1},
		["name", "user", "failed_attempts", "locked_until", "display_name", "language"],
		as_dict=True,
	)
	if not doc:
		return {"ok": False, "reason": "unknown"}

	if doc.locked_until and get_datetime(doc.locked_until) > now_datetime():
		return {"ok": False, "reason": "locked", "until": str(doc.locked_until)}

	user_ok = frappe.db.get_value("User", doc.user, "enabled")
	roles = set(frappe.get_roles(doc.user))
	if not user_ok or roles & PRIVILEGED_ROLES or not roles & FLOOR_ROLES:
		return {"ok": False, "reason": "not_allowed"}

	stored = get_decrypted_password("SME Floor Worker", doc.name, "pin", raise_exception=False) or ""
	if not stored or not hmac.compare_digest(str(pin or "").encode(), stored.encode()):
		attempts = cint(doc.failed_attempts) + 1
		update = {"failed_attempts": attempts}
		if attempts >= MAX_WRONG_PINS:
			update = {"failed_attempts": 0, "locked_until": add_to_date(now_datetime(), minutes=LOCK_MINUTES)}
		frappe.db.set_value("SME Floor Worker", doc.name, update, update_modified=False)
		frappe.db.commit()  # keep the count even though we answer normally
		if "locked_until" in update:
			return {"ok": False, "reason": "locked", "until": str(update["locked_until"])}
		return {"ok": False, "reason": "wrong_pin", "left": MAX_WRONG_PINS - attempts}

	frappe.db.set_value(
		"SME Floor Worker", doc.name, {"failed_attempts": 0, "locked_until": None}, update_modified=False
	)
	frappe.local.login_manager.login_as(doc.user)
	return {"ok": True, "name": doc.display_name, "language": doc.language}


@frappe.whitelist(methods=["GET"])
def me() -> dict:
	_require_floor_user()
	worker = (
		frappe.db.get_value(
			"SME Floor Worker",
			{"user": frappe.session.user},
			["display_name", "photo", "language"],
			as_dict=True,
		)
		or {}
	)
	roles = set(frappe.get_roles())
	return {
		"user": frappe.session.user,
		"name": worker.get("display_name") or frappe.utils.get_fullname(frappe.session.user),
		"photo": worker.get("photo"),
		"language": worker.get("language"),
		"supervisor": bool(roles & {"SME Supervisor", "System Manager", "Stock Manager"}),
		"csrf_token": get_csrf_token(),
		"modules": floor_modules(roles),
	}


def _photo_reader_ready() -> bool:
	from sme_core import ocr

	try:
		return ocr.reader_ready()
	except Exception:  # a broken reader must never hide the other floor screens
		return False


def floor_modules(roles: set[str]) -> list[dict]:
	"""Extra floor screens that other apps add with the ``sme_floor_modules`` hook.

	Each entry: {"key", "script", "i18n", "roles"}. ``script`` is an ES module under
	/assets/ that exports ``register(floor)``; ``i18n`` is a folder holding <lang>.json.
	"""
	out = []
	for m in frappe.get_hooks("sme_floor_modules") or []:
		if not isinstance(m, dict) or not str(m.get("script", "")).startswith("/assets/"):
			continue
		allowed = set(m.get("roles") or [])
		if allowed and not (allowed & roles) and "System Manager" not in roles:
			continue
		# A floor screen belongs to a module the owner can switch off ("module" defaults to "key").
		if not is_enabled(m.get("module") or m.get("key") or ""):
			continue
		if m.get("needs_photo_reader") and not _photo_reader_ready():
			continue
		out.append({"key": m.get("key"), "script": m["script"], "i18n": m.get("i18n")})
	return out


@frappe.whitelist(methods=["POST"])
def sign_out() -> dict:
	frappe.local.login_manager.logout()
	return {"ok": True}


@frappe.whitelist(methods=["GET"])
def racks() -> list[dict]:
	"""Every place stock can sit that has a QR code, grouped by room on the screen."""
	_require_floor_user()
	rows = frappe.get_all(
		"Warehouse",
		filters={"sme_rack_code": ("is", "set"), "is_group": 0, "disabled": 0},
		fields=["name", "sme_rack_code", "parent_warehouse", "sme_level"],
		order_by="sme_rack_code asc",
	)
	parents = {r.parent_warehouse for r in rows if r.parent_warehouse}
	parent_info = {
		p.name: p
		for p in frappe.get_all(
			"Warehouse",
			filters={"name": ("in", list(parents) or [""])},
			fields=["name", "warehouse_name", "parent_warehouse", "sme_rack_code"],
		)
	}
	room_names = {}
	for p in parent_info.values():
		# A rack group's parent is the room; a room-level rack's parent is the room itself.
		room = p.parent_warehouse if p.warehouse_name.startswith("Rack ") else p.name
		room_names[p.name] = (
			frappe.db.get_value("Warehouse", room, "warehouse_name") if room else p.warehouse_name
		)
	return [
		{
			"code": r.sme_rack_code,
			"warehouse": r.name,
			"room": room_names.get(r.parent_warehouse, ""),
			"level": r.sme_level,
		}
		for r in rows
	]


@frappe.whitelist(methods=["GET"])
def rack_stock(code: str) -> dict:
	"""What sits on one rack (scanned QR code or picked from the list)."""
	_require_floor_user()
	code = (code or "").strip().upper()
	# QR labels may carry a prefix like "RACK:A-1".
	if ":" in code:
		code = code.split(":", 1)[1]
	wh = frappe.db.get_value(
		"Warehouse",
		{"sme_rack_code": code, "is_group": 0},
		["name", "warehouse_name", "parent_warehouse"],
		as_dict=True,
	)
	if not wh:
		return {"found": False, "code": code}

	bins = frappe.get_all(
		"Bin",
		filters={"warehouse": wh.name, "actual_qty": ("!=", 0)},
		fields=["item_code", "actual_qty", "stock_uom"],
		order_by="item_code asc",
	)
	items = []
	if bins:
		info = {
			i.name: i
			for i in frappe.get_all(
				"Item",
				filters={"name": ("in", [b.item_code for b in bins])},
				fields=["name", "item_name", "image", "sme_storage", "sme_packets_per_carton"],
			)
		}
		for b in bins:
			item = info.get(b.item_code) or frappe._dict()
			per_carton = cint(item.sme_packets_per_carton)
			qty = flt(b.actual_qty)
			cartons, loose = (
				divmod(int(qty), per_carton) if per_carton and qty > 0 and qty == int(qty) else (None, None)
			)
			items.append(
				{
					"item_code": b.item_code,
					"name": item.item_name or b.item_code,
					"image": item.image,
					"storage": item.sme_storage,
					"qty": qty,
					"uom": b.stock_uom,
					"cartons": cartons,
					"loose": loose,
				}
			)
	room = (
		frappe.db.get_value("Warehouse", wh.parent_warehouse, "warehouse_name") if wh.parent_warehouse else ""
	)
	if room and room.startswith("Rack "):
		grand = frappe.db.get_value("Warehouse", wh.parent_warehouse, "parent_warehouse")
		room = frappe.db.get_value("Warehouse", grand, "warehouse_name") if grand else room
	return {"found": True, "code": code, "warehouse": wh.name, "room": room, "items": items}

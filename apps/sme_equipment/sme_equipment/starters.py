"""Starter care plans that work with no AI and no internet.

These are common good practice, not the maker's instructions. The office should
check them against the manual and change the times to suit the factory.
Industry templates (sme_core.setup.industry, when installed) can add more kinds.
"""

from __future__ import annotations

import re

import frappe


def _t(task, every, unit, how="", legal=False, source="Common practice"):
	return {"task": task, "every": every, "unit": unit, "how": how, "legal": int(legal), "source": source}


# kind slug -> (label, words that identify it, care jobs)
STARTERS: dict[str, tuple[str, tuple[str, ...], list[dict]]] = {
	"air_compressor": (
		"Air compressor",
		("compressor", "kompresor"),
		[
			_t("Drain water from the air tank", 1, "Days"),
			_t("Check oil level", 1, "Weeks"),
			_t("Clean the air intake filter", 1, "Months"),
			_t("Change oil and oil filter", 6, "Months"),
			_t("Check belts and safety valve", 3, "Months"),
			_t("Air receiver inspection for Certificate of Fitness (CF)", 15, "Months",
			   "Air tanks are pressure vessels under the Factories and Machinery Act. Check the date on your CF.",
			   legal=True, source="Law"),
		],
	),
	"boiler": (
		"Steam boiler",
		("boiler", "dandang"),
		[
			_t("Blow down the boiler", 1, "Days"),
			_t("Check water level glass and pressure gauge", 1, "Days"),
			_t("Clean burner and check flame", 3, "Months"),
			_t("Boiler inspection for Certificate of Fitness (CF)", 15, "Months",
			   "Steam boilers need a valid CF from DOSH. Check the date on your CF.", legal=True, source="Law"),
		],
	),
	"freezer": (
		"Freezer / chiller / cold room",
		("freezer", "chiller", "cold room", "blast", "refrigerat", "peti sejuk", "bilik sejuk"),
		[
			_t("Check and write down the temperature", 1, "Days"),
			_t("Clean door seals and check they close tight", 1, "Weeks"),
			_t("Clean condenser coils", 3, "Months"),
			_t("Defrost and clean evaporator", 1, "Months"),
			_t("Service by refrigeration technician (gas, fans, controls)", 6, "Months"),
		],
	),
	"mixer": (
		"Mixer / grinder / mincer",
		("mixer", "grinder", "mincer", "mincing", "bowl cutter", "cutter", "pengisar"),
		[
			_t("Clean and sanitise after use", 1, "Days"),
			_t("Check blades and plates for wear", 1, "Weeks"),
			_t("Check safety guard and stop switch", 1, "Weeks"),
			_t("Grease bearings and gearbox check", 3, "Months"),
		],
	),
	"filler": (
		"Filler / sausage stuffer",
		("filler", "stuffer", "sausage"),
		[
			_t("Clean and sanitise after use", 1, "Days"),
			_t("Check seals and pistons", 1, "Months"),
			_t("Lubricate with food-grade grease", 1, "Months"),
		],
	),
	"vacuum_packer": (
		"Vacuum packer / sealer",
		("vacuum", "sealer", "packer", "packing"),
		[
			_t("Clean sealing bar and chamber", 1, "Days"),
			_t("Check vacuum pump oil level", 1, "Weeks"),
			_t("Change vacuum pump oil", 6, "Months"),
			_t("Replace sealing tape and lid gasket if worn", 3, "Months"),
		],
	),
	"forklift": (
		"Forklift / pallet truck",
		("forklift", "pallet", "stacker", "reach truck"),
		[
			_t("Daily check: tyres, horn, brakes, forks, leaks", 1, "Days"),
			_t("Charge battery / check water in battery", 1, "Weeks"),
			_t("Service by technician", 3, "Months"),
		],
	),
	"generator": (
		"Generator",
		("generator", "genset", "janakuasa"),
		[
			_t("Run for 15 minutes with load", 1, "Weeks"),
			_t("Check fuel, oil and coolant", 1, "Weeks"),
			_t("Change oil and filters", 6, "Months"),
		],
	),
	"conveyor": (
		"Conveyor",
		("conveyor", "belt"),
		[
			_t("Clean belt and check tracking", 1, "Days"),
			_t("Check rollers and bearings", 1, "Months"),
			_t("Grease bearings and check motor", 3, "Months"),
		],
	),
	"saw": (
		"Saw / CNC router / woodworking machine",
		("saw", "cnc", "router", "planer", "spindle", "sander", "edge bander", "thicknesser"),
		[
			_t("Clean dust and chips", 1, "Days"),
			_t("Check blade or cutter sharpness", 1, "Weeks"),
			_t("Check guards and emergency stop", 1, "Weeks"),
			_t("Lubricate slides and screws", 1, "Months"),
		],
	),
	"dust_extractor": (
		"Dust extractor / LEV",
		("dust", "extractor", "collector", "lev", "fume", "exhaust"),
		[
			_t("Empty dust bin / bag", 1, "Weeks"),
			_t("Clean or shake filters", 1, "Months"),
			_t("Local exhaust ventilation (LEV) test by registered hygiene technician", 12, "Months",
			   "Needed where workers are exposed to chemicals or dust under USECHH. Check with your safety officer.",
			   legal=True, source="Law"),
		],
	),
	"spray_booth": (
		"Spray booth",
		("spray", "booth", "paint"),
		[
			_t("Change floor and ceiling filters", 1, "Months"),
			_t("Clean booth walls", 1, "Weeks"),
			_t("Check fans and airflow", 3, "Months"),
		],
	),
	"pump": (
		"Pump",
		("pump", "pam"),
		[
			_t("Check for leaks and strange noise", 1, "Weeks"),
			_t("Check seals and couplings", 3, "Months"),
			_t("Grease bearings", 6, "Months"),
		],
	),
	"tank_reactor": (
		"Tank / reactor / mixer vessel",
		("reactor", "tank", "vessel", "agitator"),
		[
			_t("Check for leaks, gaskets and valves", 1, "Weeks"),
			_t("Check agitator gearbox oil", 3, "Months"),
			_t("Inspect inside and clean", 6, "Months"),
			_t("Pressure vessel inspection for Certificate of Fitness (CF), if it works under pressure", 15, "Months",
			   "Only for vessels that work under pressure. Check the date on your CF.", legal=True, source="Law"),
		],
	),
	"crane_hoist": (
		"Crane / hoist / lift",
		("crane", "hoist", "lift", "kren"),
		[
			_t("Check hook, chain or wire rope", 1, "Days"),
			_t("Check limit switches and brakes", 1, "Months"),
			_t("Inspection for Certificate of Fitness (CF)", 15, "Months",
			   "Cranes, hoists and passenger or goods lifts need a CF. Check the date on your CF.", legal=True,
			   source="Law"),
		],
	),
	"weighing_scale": (
		"Weighing scale",
		("scale", "weigh", "timbang"),
		[
			_t("Check with a known weight", 1, "Weeks"),
			_t("Calibration / verification stamp", 12, "Months",
			   "Scales used for trade need a yearly verification stamp (Metrology Corporation Malaysia).",
			   legal=True, source="Law"),
		],
	),
}

GENERIC = [
	_t("Clean the machine", 1, "Days"),
	_t("Check guards, cables and emergency stop", 1, "Weeks"),
	_t("Lubricate moving parts", 1, "Months"),
	_t("General service by technician", 6, "Months"),
]


def kinds() -> list[dict]:
	return [{"key": k, "label": v[0]} for k, v in STARTERS.items()]


def guess_kind(*texts: str) -> str | None:
	"""Match a machine's type, name or model to a starter kind (or None)."""
	text = " ".join(t for t in texts if t).lower()
	if not text:
		return None
	for key, (label, words, _) in STARTERS.items():
		if key.replace("_", " ") in text or label.lower() in text:
			return key
	for key, (_, words, _) in STARTERS.items():
		if any(re.search(rf"\b{re.escape(w)}", text) for w in words):
			return key
	return None


def _industry_equipment() -> list[dict]:
	"""typical_equipment of the owner's industry template, if that feature is installed."""
	try:
		key = frappe.db.get_single_value("SME Settings", "industry_template")
	except Exception:
		return []
	if not key:
		return []
	try:
		from sme_core.setup.industry import load_template
	except ImportError:
		return []
	try:
		return list((load_template(key) or {}).get("typical_equipment") or [])
	except Exception:
		frappe.log_error(title="Could not read industry template")
		return []


def _from_industry(entry: dict) -> list[dict]:
	out = []
	for t in entry.get("tasks") or []:
		days = int(t.get("every_days") or 0)
		if not t.get("task") or days <= 0:
			continue
		every, unit = _days_to_interval(days)
		out.append(_t(t["task"], every, unit, t.get("how", ""), bool(t.get("legal")),
		              "Law" if t.get("legal") else "Common practice"))
	return out


def _days_to_interval(days: int) -> tuple[int, str]:
	if days % 365 == 0:
		return days // 365, "Years"
	if days % 30 == 0:
		return days // 30, "Months"
	if days % 7 == 0:
		return days // 7, "Weeks"
	return days, "Days"


def suggest(kind: str = "", name: str = "", model: str = "") -> dict:
	"""Care jobs for a machine, best match first: industry template, starter kind, generic."""
	text = " ".join(x for x in (kind, name, model) if x).lower()
	for entry in _industry_equipment():
		key = (entry.get("kind") or "").lower()
		label = (entry.get("name") or "").lower()
		if (key and key.replace("_", " ") in text) or (label and (label in text or (text and text in label))):
			tasks = _from_industry(entry)
			if tasks:
				return {"matched": entry.get("name"), "from": "industry", "tasks": tasks}
	key = guess_kind(kind, name, model)
	if key:
		label, _, tasks = STARTERS[key]
		return {"matched": label, "from": "starter", "kind": key, "tasks": [dict(t) for t in tasks]}
	return {"matched": None, "from": "generic", "tasks": [dict(t) for t in GENERIC]}

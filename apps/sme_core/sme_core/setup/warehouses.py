"""Build the warehouse tree (site / room / rack / level) from a short text.

Example text, one rack or room per line::

    # site       / room         / rack / levels
    Factory      / Freezer Room / A    / 3
    Factory      / Freezer Room / B    / 3
    Factory      / Dry Store    / D    / 4
    Factory      / Dispatch

That makes::

    All Warehouses
      Factory
        Freezer Room
          Rack A        (group)
            A-1  A-2  A-3     <- stock sits here; rack code A-1 goes on the QR label
          Rack B ...
        Dry Store ...
        Dispatch       <- a room with no racks holds stock itself

Rack codes must be unique in a company because they are printed on QR labels.
Running the same text again only adds what is missing.
"""

from __future__ import annotations

from dataclasses import dataclass, field


class RackSpecError(ValueError):
	pass


@dataclass
class RackLine:
	site: str
	room: str
	rack: str | None = None
	levels: int = 0
	line_no: int = 0

	def leaf_codes(self) -> list[str]:
		"""QR codes of the places where stock can sit for this line."""
		if not self.rack:
			return []
		if not self.levels:
			return [self.rack]
		return [f"{self.rack}-{n}" for n in range(1, self.levels + 1)]


@dataclass
class RackPlan:
	lines: list[RackLine] = field(default_factory=list)

	@property
	def leaf_count(self) -> int:
		return sum(len(line.leaf_codes()) or 1 for line in self.lines)


def parse_rack_spec(text: str) -> RackPlan:
	"""Turn the short text into a plan. Raises RackSpecError naming the bad line."""
	plan = RackPlan()
	seen_codes: dict[str, int] = {}
	for line_no, raw in enumerate(text.splitlines(), start=1):
		line = raw.split("#", 1)[0].strip()
		if not line:
			continue
		parts = [p.strip() for p in line.split("/")]
		if len(parts) < 2 or len(parts) > 4 or not all(parts):
			raise RackSpecError(
				f"Line {line_no}: write 'site / room' or 'site / room / rack / levels', got: {raw.strip()}"
			)
		site, room = parts[0], parts[1]
		rack = parts[2].upper() if len(parts) >= 3 else None
		levels = 0
		if len(parts) == 4:
			try:
				levels = int(parts[3])
			except ValueError:
				raise RackSpecError(f"Line {line_no}: levels must be a number, got '{parts[3]}'") from None
			if not 0 <= levels <= 20:
				raise RackSpecError(f"Line {line_no}: levels must be between 0 and 20")
		if rack and ("-" in rack or len(rack) > 10):
			raise RackSpecError(f"Line {line_no}: rack code '{rack}' must be short and have no '-'")
		entry = RackLine(site=site, room=room, rack=rack, levels=levels, line_no=line_no)
		for code in entry.leaf_codes() or ([rack] if rack else []):
			if code in seen_codes:
				raise RackSpecError(
					f"Line {line_no}: rack code {code} is already used on line {seen_codes[code]}"
				)
			seen_codes[code] = line_no
		plan.lines.append(entry)
	if not plan.lines:
		raise RackSpecError("The rack list is empty.")
	return plan


def create_rack_tree(text: str, company: str, dry_run: bool = False) -> dict:
	"""Create the warehouses for ``text`` in ``company``. Returns a short report."""
	import frappe

	plan = parse_rack_spec(text)
	root = frappe.db.get_value(
		"Warehouse", {"company": company, "is_group": 1, "parent_warehouse": ("in", ("", None))}, "name"
	)
	if not root:
		frappe.throw(f"Company {company} has no root warehouse group.")

	report = {"created": [], "existing": [], "dry_run": dry_run}

	def ensure(label: str, parent: str, is_group: bool, rack_code: str | None = None, level: int = 0) -> str:
		name = frappe.db.get_value(
			"Warehouse", {"warehouse_name": label, "parent_warehouse": parent, "company": company}, "name"
		)
		if name:
			report["existing"].append(name)
			if is_group and not frappe.db.get_value("Warehouse", name, "is_group"):
				frappe.throw(f"{name} holds stock already and cannot become a group of racks.")
			return name
		if rack_code:
			clash = frappe.db.get_value("Warehouse", {"company": company, "sme_rack_code": rack_code}, "name")
			if clash:
				frappe.throw(f"Rack code {rack_code} is already used by {clash}.")
		if dry_run:
			fake = f"{label} (new)"
			report["created"].append(fake)
			return fake
		doc = frappe.get_doc(
			{
				"doctype": "Warehouse",
				"warehouse_name": label,
				"parent_warehouse": parent,
				"company": company,
				"is_group": 1 if is_group else 0,
				"sme_rack_code": rack_code,
				"sme_level": level or None,
			}
		).insert()
		report["created"].append(doc.name)
		return doc.name

	for line in plan.lines:
		site = ensure(line.site, root, True)
		room_is_group = bool(line.rack)
		room = ensure(line.room, site, room_is_group)
		if not line.rack:
			continue
		if not line.levels:
			ensure(f"Rack {line.rack}", room, False, rack_code=line.rack)
			continue
		rack = ensure(f"Rack {line.rack}", room, True)
		for n, code in enumerate(line.leaf_codes(), start=1):
			ensure(code, rack, False, rack_code=code, level=n)

	return report

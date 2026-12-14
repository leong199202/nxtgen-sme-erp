"""The planner's arithmetic, kept free of the database so it is easy to read and test.

Words used here:
- per_unit: how much of a material one finished unit needs, from the BOM (recipe).
- usage factor: how much material you really use compared with the recipe.
  1.06 means 6% more than the recipe (trimming, spills, broken product).
- output factor: how much you really make compared with your plan.
  0.92 means a normal day gives 92% of the planned units.
Both factors are learned from past production and start at 1.0 (trust the plan).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, timedelta

# How many past runs count as much as "the plan is right". With few runs the
# learned factor stays near 1.0, so one bad day cannot swing the estimates.
PRIOR_WEIGHT = 3
USAGE_LIMITS = (0.5, 2.0)
OUTPUT_LIMITS = (0.2, 1.5)
SOON_DAYS = 3


def learned_factor(observed: float | None, samples: int, limits: tuple[float, float], prior_weight: int = PRIOR_WEIGHT) -> float:
	"""Blend what really happened with the plan, by how much history there is."""
	if not samples or observed is None or observed <= 0:
		return 1.0
	blended = (samples * observed + prior_weight * 1.0) / (samples + prior_weight)
	low, high = limits
	return round(min(max(blended, low), high), 4)


def to_calendar_days(working_days: float, working_days_per_week: int) -> float:
	"""Turn working days into calendar days (a 6 day week stretches 6 days of work over 7)."""
	wdpw = min(max(int(working_days_per_week or 7), 1), 7)
	return working_days * 7.0 / wdpw


@dataclass
class Line:
	material: str
	per_unit: float
	usage_factor: float = 1.0

	@property
	def real_per_unit(self) -> float:
		return self.per_unit * (self.usage_factor or 1.0)


@dataclass
class Product:
	item_code: str
	units_per_day: float
	output_factor: float = 1.0
	lines: list[Line] = field(default_factory=list)

	@property
	def expected_per_day(self) -> float:
		return max(self.units_per_day or 0.0, 0.0) * (self.output_factor or 1.0)


@dataclass
class Material:
	item_code: str
	stock: float = 0.0
	incoming: float = 0.0  # already ordered or on a submitted purchase list
	lead_time_days: float = 0.0
	min_order_qty: float = 0.0


def can_make(product: Product, materials: dict[str, Material]) -> tuple[int, str | None]:
	"""How many units the stock on hand allows, and which material runs out first.

	Counts each product as if it had all the stock to itself.
	"""
	best = None
	limit = None
	for line in product.lines:
		need = line.real_per_unit
		if need <= 0:
			continue
		have = materials.get(line.material, Material(line.material)).stock
		units = max(have, 0.0) / need
		if best is None or units < best:
			best, limit = units, line.material
	if best is None:
		return 0, None
	# Small rounding noise (0.9999999) must not lose a whole unit.
	return int(math.floor(best + 1e-9)), limit


def daily_use(products: list[Product]) -> dict[str, float]:
	"""How much of each material a normal working day uses, across all products."""
	use: dict[str, float] = {}
	for p in products:
		per_day = p.expected_per_day
		if per_day <= 0:
			continue
		for line in p.lines:
			use[line.material] = use.get(line.material, 0.0) + per_day * line.real_per_unit
	return use


def round_up_order(qty: float, min_order_qty: float) -> float:
	if qty <= 0:
		return 0.0
	if min_order_qty and min_order_qty > 0:
		return max(math.ceil(qty / min_order_qty - 1e-9), 1) * min_order_qty
	return math.ceil(qty * 100 - 1e-6) / 100


def material_outlook(
	material: Material,
	use_per_day: float,
	today: date,
	horizon_days: int,
	safety_days: int,
	working_days_per_week: int,
) -> dict:
	"""Days left, the last day to order, and how much to order for one material.

	horizon_days and safety_days are working days. Lead time is calendar days,
	because suppliers count calendar days.
	"""
	out = {
		"use_per_day": use_per_day,
		"days_left": None,
		"runs_out_on": None,
		"order_by": None,
		"status": "unused",
		"need": 0.0,
		"shortfall": 0.0,
		"order_qty": 0.0,
	}
	if use_per_day <= 0:
		return out

	stock = max(material.stock, 0.0)
	days_left = stock / use_per_day
	with_incoming = (stock + max(material.incoming, 0.0)) / use_per_day
	runs_out_on = today + timedelta(days=math.floor(to_calendar_days(days_left, working_days_per_week)))
	# What is already ordered counts: only order again if that also runs short.
	covered_until = today + timedelta(days=math.floor(to_calendar_days(with_incoming, working_days_per_week)))
	order_by = covered_until - timedelta(days=math.ceil(material.lead_time_days or 0)) - timedelta(
		days=math.ceil(to_calendar_days(safety_days, working_days_per_week))
	)

	# Enough to keep going for the plan horizon, plus the days the supplier needs.
	lead_working = (material.lead_time_days or 0) * min(max(int(working_days_per_week or 7), 1), 7) / 7.0
	need = use_per_day * (horizon_days + safety_days + lead_working)
	shortfall = max(need - stock - max(material.incoming, 0.0), 0.0)

	if order_by < today:
		status = "late"
	elif order_by == today:
		status = "today"
	elif (order_by - today).days <= SOON_DAYS:
		status = "soon"
	else:
		status = "ok"
	if shortfall <= 0 and status in ("soon", "ok"):
		status = "ok"

	out.update(
		days_left=round(days_left, 1),
		runs_out_on=runs_out_on,
		order_by=order_by,
		status=status,
		need=need,
		shortfall=shortfall,
		# Only suggest an order when it is time to order; later days will catch the rest.
		order_qty=round_up_order(shortfall, material.min_order_qty) if status in ("late", "today", "soon") else 0.0,
	)
	return out

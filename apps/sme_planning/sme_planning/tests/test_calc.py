"""The planner's arithmetic (no database needed)."""

import json
from datetime import date
from pathlib import Path

from frappe.tests import UnitTestCase

from sme_planning import calc

TODAY = date(2026, 12, 14)  # a Monday


class TestCalc(UnitTestCase):
	def test_module_does_not_need_ai(self):
		data = json.loads((Path(__file__).parents[2] / "module.json").read_text())
		self.assertFalse(data["needs_ai"], "Daily work must not depend on AI")

	def test_learned_factor_starts_at_plan_and_moves_with_history(self):
		self.assertEqual(calc.learned_factor(None, 0, calc.USAGE_LIMITS), 1.0)
		self.assertEqual(calc.learned_factor(1.2, 0, calc.USAGE_LIMITS), 1.0)
		one = calc.learned_factor(1.2, 1, calc.USAGE_LIMITS)
		many = calc.learned_factor(1.2, 30, calc.USAGE_LIMITS)
		self.assertAlmostEqual(one, 1.05)  # one run moves it only a little
		self.assertTrue(1.17 < many < 1.2)
		self.assertEqual(calc.learned_factor(9.0, 100, calc.USAGE_LIMITS), 2.0)  # a typo cannot run away

	def test_can_make_finds_the_material_that_runs_out_first(self):
		p = calc.Product("SAUSAGE", 400, 1.0, [calc.Line("MEAT", 0.5, 1.1), calc.Line("BAG", 1)])
		stock = {"MEAT": calc.Material("MEAT", stock=110), "BAG": calc.Material("BAG", stock=1000)}
		self.assertEqual(calc.can_make(p, stock), (200, "MEAT"))  # 110 / (0.5 * 1.1)
		stock["BAG"].stock = 150
		self.assertEqual(calc.can_make(p, stock), (150, "BAG"))
		self.assertEqual(calc.can_make(calc.Product("X", 1), stock), (0, None))

	def test_daily_use_adds_up_products_and_learned_output(self):
		a = calc.Product("A", 100, 0.9, [calc.Line("MEAT", 0.5, 1.1)])
		b = calc.Product("B", 200, 1.0, [calc.Line("MEAT", 0.25)])
		use = calc.daily_use([a, b, calc.Product("C", 0, 1.0, [calc.Line("MEAT", 1)])])
		self.assertAlmostEqual(use["MEAT"], 90 * 0.55 + 200 * 0.25)

	def test_order_by_date_counts_lead_time_safety_and_week(self):
		m = calc.Material("MEAT", stock=100, lead_time_days=3)
		# 10 working days of stock in a 7 day week, supplier needs 3, 2 safety days.
		o = calc.material_outlook(m, 10, TODAY, horizon_days=10, safety_days=2, working_days_per_week=7)
		self.assertEqual(o["days_left"], 10)
		self.assertEqual(o["runs_out_on"], date(2026, 12, 24))
		self.assertEqual(o["order_by"], date(2026, 12, 19))
		self.assertEqual(o["status"], "ok")
		# need = 10 a day for (10 + 2 + 3) days = 150, so 50 short, but it is not yet time to order
		self.assertAlmostEqual(o["shortfall"], 50)
		self.assertEqual(o["order_qty"], 0)

	def test_late_today_soon(self):
		m = calc.Material("CAN", stock=60, lead_time_days=5, min_order_qty=100)
		o = calc.material_outlook(m, 10, TODAY, 10, 0, 7)
		self.assertEqual(o["order_by"], date(2026, 12, 15))
		self.assertEqual(o["status"], "soon")
		self.assertEqual(o["order_qty"], 100)  # need 150, have 60, round up to boxes of 100
		o = calc.material_outlook(calc.Material("CAN", stock=50, lead_time_days=5), 10, TODAY, 10, 0, 7)
		self.assertEqual(o["status"], "today")
		o = calc.material_outlook(calc.Material("CAN", stock=20, lead_time_days=5), 10, TODAY, 10, 0, 7)
		self.assertEqual(o["status"], "late")

	def test_goods_already_ordered_count(self):
		m = calc.Material("CAN", stock=20, incoming=500, lead_time_days=5)
		o = calc.material_outlook(m, 10, TODAY, 10, 0, 7)
		self.assertEqual(o["status"], "ok")
		self.assertEqual(o["order_qty"], 0)
		self.assertEqual(o["days_left"], 2)  # what is on the shelf still runs out soon

	def test_six_day_week_stretches_days(self):
		self.assertAlmostEqual(calc.to_calendar_days(6, 6), 7)
		m = calc.Material("MEAT", stock=60)
		o = calc.material_outlook(m, 10, TODAY, 10, 0, 6)
		self.assertEqual(o["runs_out_on"], date(2026, 12, 21))

	def test_unused_material(self):
		o = calc.material_outlook(calc.Material("OLD", stock=5), 0, TODAY, 10, 2, 6)
		self.assertEqual(o["status"], "unused")
		self.assertIsNone(o["order_by"])

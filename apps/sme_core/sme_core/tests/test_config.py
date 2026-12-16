"""Business settings: colour safety, module switches, brand, setup guide."""

import json

import frappe
from frappe.tests import IntegrationTestCase, UnitTestCase

from sme_core import config


class TestPureHelpers(UnitTestCase):
	def test_colour_is_safe(self):
		self.assertEqual(config.clean_color("#A8510F"), "#a8510f")
		for bad in ("red", "#12", "javascript:alert(1)", '"><script>', "", None):
			self.assertEqual(config.clean_color(bad), config.DEFAULT_COLOR)

	def test_text_colour_follows_background(self):
		self.assertEqual(config.ink_for("#ffffff"), "#14212b")
		self.assertEqual(config.ink_for("#14212b"), "#ffffff")

	def test_merge_follows_default_until_owner_chooses(self):
		registered = [
			{"key": "a", "title": "A"},
			{"key": "b", "title": "B", "default_on": 0},
			{"key": "a", "title": "dup"},
			{"title": "no key"},
		]
		out = {m["key"]: m["enabled"] for m in config.merge_modules(registered, {})}
		self.assertEqual(out, {"a": 1, "b": 0})
		out = {m["key"]: m["enabled"] for m in config.merge_modules(registered, {"a": 0, "b": 1})}
		self.assertEqual(out, {"a": 0, "b": 1})


class TestSettings(IntegrationTestCase):
	def setUp(self):
		self.settings = frappe.get_single("SME Settings")

	def test_core_is_always_on_and_unknown_modules_do_not_break(self):
		self.assertTrue(config.is_enabled("core"))
		self.assertTrue(config.is_enabled("module_nobody_installed"))

	def test_brand_has_defaults(self):
		b = config.brand()
		self.assertTrue(b["name"])
		self.assertRegex(b["color"], r"^#[0-9a-f]{6}$")

	def test_floor_config_is_public_and_holds_no_secrets(self):
		from sme_core.floor.api import app_config

		frappe.set_user("Guest")
		try:
			c = app_config()
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(set(c), {"name", "color", "ink", "logo", "language", "modules"})

	def test_setup_guide_saves_and_needs_a_name(self):
		from sme_core.start import api

		with self.assertRaises(frappe.ValidationError):
			api.save(business_name="  ")
		api.save(business_name="Test Foods", brand_color="#1d6b3f", language="ms", modules="{}")
		frappe.clear_cache()
		b = config.brand()
		self.assertEqual((b["name"], b["color"]), ("Test Foods", "#1d6b3f"))
		self.assertTrue(frappe.get_single("SME Settings").setup_done)

	def test_setup_guide_rejects_bad_colour_by_falling_back(self):
		from sme_core.start import api

		api.save(business_name="Test Foods", brand_color="url(x)", modules=json.dumps({}))
		frappe.clear_cache()
		self.assertEqual(config.brand()["color"], config.DEFAULT_COLOR)

	def test_only_owner_may_use_setup_guide(self):
		from sme_core.start import api

		frappe.set_user("Guest")
		try:
			with self.assertRaises(frappe.PermissionError):
				api.status()
		finally:
			frappe.set_user("Administrator")


class TestModuleRegistration(IntegrationTestCase):
	"""Equipment and planner announce themselves, so the owner can switch them off."""

	def test_modules_are_registered_when_installed(self):
		keys = {m["key"] for m in config.registered_modules()}
		installed = set(frappe.get_installed_apps())
		if "sme_equipment" in installed:
			self.assertIn("equipment", keys)
		if "sme_planning" in installed:
			self.assertIn("planning", keys)

	def test_industry_step_lists_templates(self):
		from sme_core.start.api import industry_list

		keys = {i["key"] for i in industry_list()}
		self.assertTrue({"food_meat", "furniture", "chemical"} <= keys)

from frappe.tests import UnitTestCase


class TestExample(UnitTestCase):
	def test_module_json_is_filled_in(self):
		import json
		from pathlib import Path

		data = json.loads((Path(__file__).parents[2] / "module.json").read_text())
		self.assertFalse(data["needs_ai"], "Daily work must not depend on AI")

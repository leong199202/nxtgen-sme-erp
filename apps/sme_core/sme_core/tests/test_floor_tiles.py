"""Every home-screen tile colour that a screen asks for must have a style, or the tile
shows white text on a pale card (found in the first trial run: "Read a paper")."""

import re
from pathlib import Path

from frappe.tests import UnitTestCase

APPS = Path(__file__).resolve().parents[3]


class TestFloorTileColours(UnitTestCase):
	def test_each_tile_kind_has_a_style(self):
		css = "".join(p.read_text() for p in APPS.glob("*/*/public/floor/*.css"))
		kinds = set()
		for js in APPS.glob("*/*/public/floor/**/*.js"):
			kinds |= set(re.findall(r'floor\.tile\(\{[^}]*kind:\s*"([\w-]+)"', js.read_text()))
		self.assertTrue(kinds, "no tiles found: the test is looking in the wrong place")
		for kind in kinds:
			self.assertIn(f".job--{kind}", css, f"tile kind '{kind}' has no .job--{kind} style")

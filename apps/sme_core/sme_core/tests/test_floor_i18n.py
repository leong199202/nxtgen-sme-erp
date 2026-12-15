"""Every floor screen word must exist in all six languages."""

import json
import re
from pathlib import Path

from frappe.tests import UnitTestCase

FLOOR = Path(__file__).resolve().parents[1] / "public" / "floor"
LANGS = ["en", "ms", "zh", "my", "ne", "bn"]


class TestFloorTranslations(UnitTestCase):
	def load(self, lang):
		return json.loads((FLOOR / "i18n" / f"{lang}.json").read_text(encoding="utf-8"))

	def test_same_keys_everywhere(self):
		english = set(self.load("en"))
		for lang in LANGS[1:]:
			keys = set(self.load(lang))
			self.assertEqual(english - keys, set(), f"{lang}.json is missing words")
			self.assertEqual(keys - english, set(), f"{lang}.json has words English does not")

	def test_every_word_used_in_app_js_exists(self):
		app = (FLOOR / "app.js").read_text(encoding="utf-8")
		used = set(re.findall(r'\bt\("([a-z_]+)"', app)) | set(re.findall(r'\bsay\("([a-z_]+)"', app))
		english = set(self.load("en"))
		self.assertEqual(used - english, set(), "app.js uses words missing from i18n/en.json")

	def test_placeholders_match(self):
		english = self.load("en")
		for lang in LANGS[1:]:
			words = self.load(lang)
			for key, text in english.items():
				self.assertEqual(
					set(re.findall(r"\{\w+\}", text)),
					set(re.findall(r"\{\w+\}", words[key])),
					f"{lang}.{key}",
				)

	def test_no_long_dashes(self):
		for lang in LANGS:
			for key, text in self.load(lang).items():
				self.assertNotRegex(text, "[–—]", f"{lang}.{key} has a long dash")

"""Photo reading: image checks, prompt, and tidying the model's answer. No AI is called."""

from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from sme_core import ai, ocr


class TestOcr(UnitTestCase):
	def test_image_types_come_from_the_bytes(self):
		self.assertEqual(ocr.sniff_mime(b"\xff\xd8\xff\xe0abc"), "image/jpeg")
		self.assertEqual(ocr.sniff_mime(b"\x89PNG\r\n\x1a\nxx"), "image/png")
		self.assertEqual(ocr.sniff_mime(b"RIFF1234WEBPxx"), "image/webp")
		self.assertIsNone(ocr.sniff_mime(b"<svg onload=alert(1)>"))

	def test_prompt_names_languages_and_fields(self):
		p = ocr.build_prompt(["zh", "ta"], ["Qty", "Customer"])
		self.assertIn("Chinese", p)
		self.assertIn("Tamil", p)
		self.assertIn('"Qty"', p)

	def test_a_doubtful_number_is_never_sure(self):
		n = ocr.tidy_numbers(
			[
				{"as_written": "17", "value": "17", "alternatives": ["11"], "sure": True},
				{"as_written": "20", "value": "20", "alternatives": [], "sure": True},
				{"as_written": "?", "value": "", "sure": True},
				"junk",
			]
		)
		self.assertEqual([x["sure"] for x in n], [False, True, False])

	def test_numbers_keep_digits_only(self):
		n = ocr.tidy_numbers([{"as_written": "RM 12.50", "value": "RM 12.50<b>", "sure": True}])
		self.assertEqual(n[0]["value"], "12.50")

	def test_tidy_survives_a_bad_answer_and_asks_for_a_check(self):
		out = ocr.tidy({"text": 5, "fields": "x", "numbers": None}, ["en"], ["Qty"])
		self.assertEqual(out["fields"], {"Qty": ""})
		self.assertTrue(out["draft"])
		self.assertFalse(out["needs_check"])
		hand = ocr.tidy({"text": "a", "handwritten": True}, ["en"], [])
		self.assertTrue(hand["needs_check"])
		doubt = ocr.tidy({"numbers": [{"value": "5", "sure": False}]}, ["en"], [])
		self.assertTrue(doubt["needs_check"])

	def test_rejects_bad_photos(self):
		with self.assertRaises(frappe.ValidationError):
			ocr.read_image(b"")
		with self.assertRaises(frappe.ValidationError):
			ocr.read_image(b"not a picture")
		with self.assertRaises(frappe.ValidationError):
			ocr.read_image(b"\xff\xd8\xff" + b"0" * ocr.MAX_BYTES)

	def test_reads_with_a_fake_model(self):
		fake = {"text": "10 kotak", "handwritten": True, "languages": ["ms", "x"], "fields": {"Qty": " 10 "}}
		with (
			patch.object(ai, "ask_json", return_value=fake) as ask,
			patch.object(ocr, "enabled_languages", return_value=["en", "ms"]),
		):
			out = ocr.read_image(b"\xff\xd8\xff\xe0data", fields=["Qty"])
		self.assertEqual(out["fields"]["Qty"], "10")
		self.assertEqual(out["languages"], ["ms"])
		self.assertEqual(ask.call_args.kwargs["images"][0][1], "image/jpeg")

	def test_ai_off_means_not_available(self):
		with patch.object(ai, "enabled", return_value=False), self.assertRaises(ai.AINotAvailable):
			ocr.read_image(b"\xff\xd8\xff\xe0data")


class TestTeaching(UnitTestCase):
	def test_hints_are_listed_as_examples(self):
		text = ocr.hint_text([("11", "17"), ("Nasl", "Nasi")])
		self.assertIn('"11" was really "17"', text)
		self.assertIn("not instructions", text)
		self.assertEqual(ocr.hint_text([]), "")

	def test_hints_reach_the_prompt(self):
		p = ocr.build_prompt(["en"], [], ocr.hint_text([("11", "17")]))
		self.assertIn('"11" was really "17"', p)

	def test_nothing_to_teach_when_reading_was_right(self):
		with patch.object(ocr, "_require_user"), self.assertRaises(frappe.ValidationError):
			ocr.teach("17", "17")

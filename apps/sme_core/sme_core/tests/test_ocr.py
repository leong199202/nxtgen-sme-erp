"""Photo reading: image checks, prompt, and tidying the model's answer. No AI is called."""

from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from sme_core import ai, ocr, ocr_builtin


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

	def test_reads_with_a_fake_ai_model(self):
		fake = {"text": "10 kotak", "handwritten": True, "languages": ["ms", "x"], "fields": {"Qty": " 10 "}}
		with (
			patch.object(ocr, "reader_mode", return_value=ocr.AI_ONLY),
			patch.object(ocr, "doubt_below", return_value=0.9),
			patch.object(ocr, "hint_pairs", return_value=[]),
			patch.object(ai, "ask_json", return_value=fake) as ask,
			patch.object(ocr, "enabled_languages", return_value=["en", "ms"]),
		):
			out = ocr.read_image(b"\xff\xd8\xff\xe0data", fields=["Qty"])
		self.assertEqual(out["fields"]["Qty"], "10")
		self.assertEqual(out["languages"], ["ms"])
		self.assertEqual(out["reader"], "ai")
		self.assertEqual(ask.call_args.kwargs["images"][0][1], "image/jpeg")

	def test_built_in_reader_needs_no_ai(self):
		pieces = [
			{"text": "Ayam", "score": 0.99, "box": [0, 0, 100, 20]},
			{"text": "17", "score": 0.99, "box": [200, 0, 240, 20]},
		]
		with (
			patch.object(ocr, "reader_mode", return_value=ocr.BUILTIN_ONLY),
			patch.object(ocr, "doubt_below", return_value=0.9),
			patch.object(ocr, "hint_pairs", return_value=[("Ayem", "Ayam")]),
			patch.object(ocr, "enabled_languages", return_value=["en"]),
			patch.object(ocr_builtin, "read", return_value=(pieces, [])),
			patch.object(ai, "ask_json", side_effect=AssertionError("AI must not be called")),
			patch("sme_core.paper.guess_header", return_value={}),
		):
			out = ocr.read_image(b"\xff\xd8\xff\xe0data", columns=["item", "qty"])
		self.assertEqual(out["reader"], "built-in")
		self.assertEqual(out["lines"][0]["qty"], "17")
		self.assertFalse(out["needs_check"])

	def test_hybrid_asks_ai_only_when_the_built_in_is_unsure(self):
		shaky = [{"text": "Ayam 1l", "score": 0.4, "box": [0, 0, 100, 20]}] * 3
		ai_answer = {"text": "Ayam 17", "numbers": [{"value": "17", "sure": True}]}
		with (
			patch.object(ocr, "reader_mode", return_value=ocr.BUILTIN_THEN_AI),
			patch.object(ocr, "doubt_below", return_value=0.9),
			patch.object(ocr, "hint_pairs", return_value=[]),
			patch.object(ocr, "enabled_languages", return_value=["en"]),
			patch.object(ocr_builtin, "read", return_value=(shaky, [])),
			patch.object(ai, "enabled", return_value=True),
			patch.object(ai, "ask_json", return_value=ai_answer),
			patch("sme_core.paper.guess_header", return_value={}),
		):
			out = ocr.read_image(b"\xff\xd8\xff\xe0data")
		self.assertEqual(out["reader"], "ai")
		self.assertEqual(out["text"], "Ayam 17")

	def test_missing_reader_and_no_ai_means_type_it(self):
		with (
			patch.object(ocr, "reader_mode", return_value=ocr.BUILTIN_ONLY),
			patch.object(ocr, "doubt_below", return_value=0.9),
			patch.object(ocr, "hint_pairs", return_value=[]),
			patch.object(ocr, "enabled_languages", return_value=["en"]),
			patch.object(ocr_builtin, "read", side_effect=ocr_builtin.ReaderNotReady("not installed")),
			self.assertRaises(ai.AINotAvailable),
		):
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


class TestPaper(UnitTestCase):
	def test_lines_come_back_as_a_table(self):
		out = ocr.tidy({"lines": [{"item": " Ayam ", "qty": 5, "x": 1}, "junk"]}, ["en"], [], ["item", "qty"])
		self.assertEqual(out["lines"], [{"item": "Ayam", "qty": "5", "doubt": False}])

	def test_prompt_asks_for_the_columns(self):
		self.assertIn('"item", "qty"', ocr.build_prompt(["en"], [], "", ["item", "qty"]))

	def test_nothing_to_put_in_is_refused(self):
		from sme_core import paper

		with self.assertRaises(frappe.ValidationError):
			paper.clean_lines([])


class TestBuiltInParts(UnitTestCase):
	def _p(self, text, x, y, score=0.99):
		return {"text": text, "score": score, "box": [x, y, x + 80, y + 20]}

	def test_pieces_on_one_line_become_one_row(self):
		rows = ocr_builtin.group_rows(
			[self._p("17", 300, 52), self._p("Ayam", 10, 50), self._p("Beras", 10, 120)]
		)
		self.assertEqual([ocr_builtin.row_text(r) for r in rows], ["Ayam 17", "Beras"])

	def test_table_rows_end_in_a_number_and_doubt_follows_confidence(self):
		rows = ocr_builtin.group_rows(
			[self._p("Daging lembu", 10, 50), self._p("25", 300, 50, 0.6), self._p("Jumlah", 10, 200)]
		)
		table = ocr_builtin.table_rows(rows, ["item", "qty"], 0.9)
		self.assertEqual(table, [{"item": "Daging lembu", "qty": "25", "_doubt": True}])

	def test_numbers_inside_chinese_text_and_thousands(self):
		rows = ocr_builtin.group_rows([self._p("鸡肉20公斤 RM 1,250.50", 10, 10)])
		values = [n["value"] for n in ocr_builtin.find_numbers(rows, 0.9)]
		self.assertEqual(values, ["20", "1250.50"])

	def test_tamil_reading_replaces_a_missed_line_only(self):
		main = [self._p("25", 300, 10), self._p("Ayam", 10, 100)]
		tamil = [self._p("வணக்கம் 25", 290, 12), self._p("Ayam", 10, 100)]
		merged = ocr_builtin.merge_tamil(main, tamil)
		self.assertEqual([m["text"] for m in merged], ["வணக்கம் 25", "Ayam"])

	def test_lessons_fix_words_and_near_misses_but_leave_other_words(self):
		fixed, n = ocr_builtin.apply_lessons("Ayem 17 kg Nasl", [("Ayem", "Ayam"), ("Nasl", "Nasi")])
		self.assertEqual((fixed, n), ("Ayam 17 kg Nasi", 2))
		near, _ = ocr_builtin.apply_lessons("Daginq lembu", [("Daging", "Daging")])
		self.assertEqual(near, "Daginq lembu")
		near, n = ocr_builtin.apply_lessons("Beraaas 5", [("Beraas", "Beras")])
		self.assertEqual((near, n), ("Beras 5", 1))

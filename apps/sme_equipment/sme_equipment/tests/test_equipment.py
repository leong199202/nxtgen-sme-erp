"""Run on a sandbox site: ./dev/sandbox.sh test"""

import base64
import json
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, add_months, today

from sme_core import ai
from sme_equipment import api, floor, starters
from sme_equipment.planning import machines_down
from sme_equipment.sme_equipment.doctype.sme_equipment.sme_equipment import care_status_for, next_due_date

# a tiny real JPEG
JPEG = "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/2wBDAQkJCQwLDBgNDRgyIRwhMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjL/wAARCAAEAAQDASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwDkKKKK8U/TD//Z"


def make_machine(**kw):
	doc = frappe.get_doc({"doctype": "SME Equipment", "equipment_name": "Test mixer", "kind": "Mixer", **kw})
	return doc.insert(ignore_permissions=True)


class TestCarePlan(IntegrationTestCase):
	def test_next_due_units(self):
		self.assertEqual(str(next_due_date("2026-01-31", 1, "Days")), "2026-02-01")
		self.assertEqual(str(next_due_date("2026-01-01", 2, "Weeks")), "2026-01-15")
		self.assertEqual(str(next_due_date("2026-01-31", 1, "Months")), "2026-02-28")
		self.assertEqual(str(next_due_date("2026-01-01", 1, "Years")), "2027-01-01")

	def test_care_status(self):
		self.assertEqual(care_status_for(None), "No care plan")
		self.assertEqual(care_status_for(add_days(today(), -1)), "Overdue")
		self.assertEqual(care_status_for(add_days(today(), 3)), "Due soon")
		self.assertEqual(care_status_for(add_days(today(), 30)), "OK")

	def test_machine_status_follows_tasks(self):
		m = make_machine(tasks=[
			{"task": "Oil", "every": 1, "unit": "Months", "last_done": add_months(today(), -2)},
			{"task": "Clean", "every": 1, "unit": "Years", "last_done": today()},
		])
		self.assertEqual(m.care_status, "Overdue")
		self.assertEqual(str(m.next_due), str(next_due_date(add_months(today(), -2), 1, "Months")))

	def test_no_tasks_means_no_plan(self):
		self.assertEqual(make_machine().care_status, "No care plan")


class TestMaintenanceLog(IntegrationTestCase):
	def log(self, m, **kw):
		return frappe.get_doc({"doctype": "SME Maintenance Log", "equipment": m.name, "date": today(), **kw}).insert(ignore_permissions=True)

	def test_care_job_resets_clock(self):
		m = make_machine(tasks=[{"task": "Oil", "every": 1, "unit": "Months", "last_done": add_months(today(), -2)}])
		self.assertEqual(m.care_status, "Overdue")
		self.log(m, kind="Care job", task="oil")  # case does not matter
		m.reload()
		self.assertEqual(str(m.tasks[0].last_done), today())
		self.assertEqual(m.care_status, "OK")

	def test_stopped_and_repaired(self):
		m = make_machine()
		self.log(m, kind="Breakdown", outcome="OK")  # a breakdown is never "OK"
		m.reload()
		self.assertEqual(m.status, "Not working")
		self.assertIn(m.name, [r["equipment"] for r in machines_down()])
		self.log(m, kind="Repair", outcome="OK")
		m.reload()
		self.assertEqual(m.status, "Working")
		self.assertNotIn(m.name, [r["equipment"] for r in machines_down()])

	def test_problem_does_not_reset_clock(self):
		m = make_machine(tasks=[{"task": "Oil", "every": 1, "unit": "Months", "last_done": add_months(today(), -2)}])
		self.log(m, kind="Care job", task="Oil", outcome="Machine stopped")
		m.reload()
		self.assertNotEqual(str(m.tasks[0].last_done), today())

	def test_retired_status_is_kept(self):
		m = make_machine(status="Retired")
		self.log(m, kind="Breakdown")
		m.reload()
		self.assertEqual(m.status, "Retired")


class TestStarters(IntegrationTestCase):
	def test_guess_kind(self):
		self.assertEqual(starters.guess_kind("Big compressor"), "air_compressor")
		self.assertEqual(starters.guess_kind("Blast freezer"), "freezer")
		self.assertEqual(starters.guess_kind("CNC router"), "saw")
		self.assertIsNone(starters.guess_kind("Thing"))

	def test_suggest_falls_back_to_generic(self):
		s = starters.suggest("Thing")
		self.assertEqual(s["from"], "generic")
		self.assertTrue(s["tasks"])

	def test_every_starter_is_valid(self):
		for key, (label, _words, tasks) in starters.STARTERS.items():
			self.assertTrue(tasks, key)
			for t in tasks:
				self.assertIn(t["unit"], ("Days", "Weeks", "Months", "Years"), key)
				self.assertGreater(t["every"], 0)

	def test_industry_template_is_used_when_present(self):
		entry = {"name": "Blast freezer", "kind": "freezer", "tasks": [{"task": "Check door seals", "every_days": 30, "legal": False}]}
		with patch.object(starters, "_industry_equipment", return_value=[entry]):
			s = starters.suggest("Freezer")
		self.assertEqual(s["from"], "industry")
		self.assertEqual((s["tasks"][0]["every"], s["tasks"][0]["unit"]), (1, "Months"))

	def test_add_tasks_skips_duplicates(self):
		m = make_machine(tasks=[{"task": "Oil", "every": 1, "unit": "Months"}])
		r = api.add_tasks(m.name, json.dumps([{"task": "oil", "every": 2, "unit": "Months"}, {"task": "Grease", "every": 3, "unit": "Months"}]))
		self.assertEqual(r["added"], 1)


class TestNoAI(IntegrationTestCase):
	"""Everything must work with AI off."""

	def setUp(self):
		frappe.db.set_single_value("SME AI Settings", "provider", "Off")
		frappe.clear_cache()

	def test_ai_is_off(self):
		self.assertFalse(ai.enabled())
		with self.assertRaises(ai.AINotAvailable):
			ai.ask("hi")

	def test_buttons_degrade(self):
		m = make_machine(brand="Acme", model="X1")
		self.assertFalse(api.options(m.name)["ai"]["enabled"])
		self.assertTrue(api.options(m.name)["search_links"])
		self.assertFalse(api.read_label(m.name)["ok"])
		self.assertFalse(api.find_manual(m.name)["ok"])
		s = api.suggest_tasks(m.name)
		self.assertTrue(s["tasks"])  # starter list, no AI

	def test_email_is_a_draft_never_sent(self):
		m = make_machine(brand="Acme", model="X1", supplier_email="sales@example.com")
		before = frappe.db.count("Communication")
		d = api.draft_manual_request(m.name, "ms")
		self.assertEqual(d["recipients"], "sales@example.com")
		self.assertIn("X1", d["message"])
		self.assertEqual(frappe.db.count("Communication"), before)
		self.assertEqual(frappe.db.get_value("SME Equipment", m.name, "manual_status"), "Not looked for yet")

	def test_mark_asked(self):
		m = make_machine()
		api.mark_asked(m.name)
		self.assertEqual(frappe.db.get_value("SME Equipment", m.name, "manual_status"), "Asked supplier")


class TestAIParsing(IntegrationTestCase):
	def test_parse_json_variants(self):
		self.assertEqual(ai.parse_json('```json\n{"a": 1}\n```'), {"a": 1})
		self.assertEqual(ai.parse_json('Sure! {"a": 1} Hope that helps'), {"a": 1})
		with self.assertRaises(ai.AINotAvailable):
			ai.parse_json("no json here")

	def test_label_fills_only_empty_fields(self):
		m = make_machine(brand="Keep me")
		answer = {"brand": "Other", "model": "ZX-9", "serial_no": None, "year_made": 1800, "power": "5 kW", "kind": "Mixer"}
		with patch.object(ai, "ask_json", return_value=answer), patch.object(api, "_file_bytes", return_value=(b"x", "image/jpeg")):
			m.nameplate_photo = "/private/files/x.jpg"
			result = api.read_label_now(m)
		self.assertEqual(m.brand, "Keep me")
		self.assertEqual(m.model, "ZX-9")
		self.assertFalse(m.year_made)  # 1800 is not believable
		self.assertIn("model", result["filled"])
		self.assertTrue(m.ai_notes)

	def test_find_manual_keeps_only_web_links(self):
		m = make_machine(brand="Acme", model="X1")
		data = {"manuals": [{"title": "ok", "url": "https://acme.example/x1.pdf"}, {"title": "bad", "url": "javascript:alert(1)"}], "contact": {}}
		with patch.object(ai, "status", return_value={"enabled": True, "web": True, "provider": "Claude API"}), patch.object(ai, "ask_json", return_value=data):
			r = api.find_manual(m.name)
		self.assertEqual([x["url"] for x in r["manuals"]], ["https://acme.example/x1.pdf"])

	def test_private_addresses_are_refused(self):
		for url in ("http://127.0.0.1/x.pdf", "http://192.168.1.5/x.pdf", "ftp://example.com/x.pdf"):
			with self.assertRaises(frappe.ValidationError):
				api._safe_public_url(url)


class TestFloor(IntegrationTestCase):
	def test_add_machine_from_photos(self):
		r = floor.add_machine(photo="data:image/jpeg;base64," + JPEG, label_photo="data:image/jpeg;base64," + JPEG, location="Hall A")
		doc = frappe.get_doc("SME Equipment", r["id"])
		self.assertFalse(doc.details_checked)
		self.assertTrue(doc.photo and doc.nameplate_photo)
		self.assertTrue(frappe.get_doc("File", {"file_url": doc.photo}).is_private)

	def test_rejects_non_photos(self):
		with self.assertRaises(frappe.ValidationError):
			floor.add_machine(photo=base64.b64encode(b"<html>not a photo</html>").decode())

	def test_log_job_and_problem_todo(self):
		user = frappe.db.get_value("User", {"enabled": 1, "name": ("not in", ("Guest",))}, "name")
		m = make_machine(looked_after_by=user, tasks=[{"task": "Oil", "every": 1, "unit": "Months"}])
		floor.log_job(m.name, "Care job", "Oil")
		floor.log_job(m.name, "Breakdown", None, "Machine stopped")
		m.reload()
		self.assertEqual(m.status, "Not working")
		self.assertTrue(frappe.db.exists("ToDo", {"reference_type": "SME Maintenance Log", "allocated_to": user}))
		with self.assertRaises(frappe.ValidationError):
			floor.log_job(m.name, "Care job", "Not a job")

	def test_machine_detail_lists_jobs_by_urgency(self):
		m = make_machine(tasks=[
			{"task": "Later", "every": 1, "unit": "Years", "last_done": today()},
			{"task": "Late", "every": 1, "unit": "Days", "last_done": add_days(today(), -5)},
		])
		d = floor.machine(m.name)
		self.assertEqual([t["task"] for t in d["tasks"]], ["Late", "Later"])
		self.assertEqual(d["tasks"][0]["due"]["state"], "overdue")

	def test_daily_job_makes_one_todo(self):
		user = frappe.db.get_value("User", {"enabled": 1, "name": ("not in", ("Guest",))}, "name")
		m = make_machine(looked_after_by=user, tasks=[{"task": "Oil", "every": 1, "unit": "Days", "last_done": add_days(today(), -9)}])
		api.daily()
		api.daily()
		self.assertEqual(frappe.db.count("ToDo", {"reference_type": "SME Equipment", "reference_name": m.name}), 1)

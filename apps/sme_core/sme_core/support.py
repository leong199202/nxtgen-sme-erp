"""Health check and "problem report for AI".

The owner presses a button (SME Settings > Help), gets plain-language checks,
and can copy one block of text to paste into any AI assistant (Claude, ChatGPT,
Gemini, Copilot...). The report holds versions, settings, failed requests and
recent errors, but no passwords, API keys or customer lists.

Also available without the desk:  bench --site <site> sme-problem-report
"""

from __future__ import annotations

import re

import frappe
from frappe.utils import add_days, cint, get_datetime, now_datetime

REPORT_HEADER = """\
# Problem report: NxtGen SME ERP

I run NxtGen SME ERP (ERPNext v16 + the sme_core app) on an office PC.
Source code: https://github.com/leong199202/nxtgen-sme-erp
Please read AGENTS.md, docs/ARCHITECTURE.md and docs/FIXING.md in that repository,
then help me fix the problem below. Explain each step in plain words, and tell me
before anything that changes data. I am not a programmer.

## What I was doing when it went wrong
(write it here in your own words)
"""

SECRET_PATTERNS = [
	(re.compile(r"(token\s+)[A-Za-z0-9]+:[A-Za-z0-9]+", re.I), r"\1<hidden>"),
	(
		re.compile(
			r"((?:api_secret|api_key|password|passwd|pwd|secret|token)[\"']?\s*[:=]\s*[\"']?)[^\s\"',}]+",
			re.I,
		),
		r"\1<hidden>",
	),
	(re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "<email>"),
	(re.compile(r"(?<!\d)(?:\+?6?0)1\d[\s-]?\d{3,4}[\s-]?\d{4}(?!\d)"), "<phone>"),
]


def redact(text: str | None) -> str:
	"""Remove keys, passwords, emails and Malaysian phone numbers from text."""
	text = text or ""
	for pattern, repl in SECRET_PATTERNS:
		text = pattern.sub(repl, text)
	return text


def _short_trace(trace: str | None, lines: int = 25) -> str:
	trace = redact(trace).strip().splitlines()
	return "\n".join(trace[-lines:])


def health_checks() -> list[dict]:
	"""Plain-language checks. Each: {ok, title, detail, fix}."""
	checks = []

	def add(ok, title, detail="", fix=""):
		checks.append({"ok": bool(ok), "title": title, "detail": detail, "fix": "" if ok else fix})

	settings = frappe.get_single("SME Settings")
	add(
		settings.company,
		"A company is chosen on SME Settings",
		settings.company or "No company chosen",
		"Open SME Settings, pick the Company, save.",
	)

	add(
		settings.setup_done,
		"The setup guide was finished",
		settings.business_name or "No business name yet",
		"Open /start in your browser, or press Setup guide on SME Settings.",
	)

	racks = frappe.db.count("Warehouse", {"sme_rack_code": ("is", "set")})
	add(
		racks,
		"Racks are set up",
		f"{racks} rack places with a QR code",
		"Open SME Settings, write the rack list, press Racks > Create racks.",
	)

	from frappe.utils.scheduler import is_scheduler_disabled

	scheduler_on = not is_scheduler_disabled(verbose=False)
	add(
		scheduler_on,
		"Automatic jobs are switched on",
		"",
		"Ask your helper to run: bench --site <site> enable-scheduler",
	)

	last_job = frappe.db.get_value("Scheduled Job Log", {}, "creation", order_by="creation desc")
	recent = last_job and get_datetime(last_job) > add_days(now_datetime(), -1 / 24)
	add(
		recent,
		"Automatic jobs ran in the last hour",
		f"Last run: {last_job}" if last_job else "Never ran",
		"Restart the office PC. If it stays red, run problem-report.sh and send it to your AI or helper.",
	)

	stuck = frappe.db.count(
		"Integration Inbox",
		{"status": ("in", ("Failed", "Gave up")), "modified": (">", add_days(now_datetime(), -7))},
	)
	add(
		not stuck,
		"No stuck requests from outside tools",
		f"{stuck} request(s) failed this week" if stuck else "All clear",
		"Open Integration Inbox, filter Status = Gave up, read 'Last error'. Copy the problem report for your AI.",
	)

	errors = frappe.db.count("Error Log", {"creation": (">", add_days(now_datetime(), -1))})
	add(
		errors < 20,
		"Few errors in the last 24 hours",
		f"{errors} error(s)",
		"Copy the problem report and paste it into your AI assistant.",
	)

	workers = frappe.db.count("SME Floor Worker", {"enabled": 1})
	add(
		workers,
		"Floor workers can sign in",
		f"{workers} worker(s) with a PIN",
		"Create a User with role SME Floor Worker, then an SME Floor Worker record with photo and PIN.",
	)

	backup = _last_backup()
	add(
		backup and get_datetime(backup) > add_days(now_datetime(), -2),
		"A backup was made in the last 2 days",
		f"Last backup: {backup}" if backup else "No backup found",
		"Check the USB drive is plugged in. Ask your helper to run deploy/office-pc/backup.sh.",
	)
	return checks


def _last_backup():
	import os

	from frappe.utils.backups import get_backup_path

	try:
		path = get_backup_path()
		files = [os.path.join(path, f) for f in os.listdir(path) if f.endswith("-database.sql.gz")]
	except Exception:
		return None
	if not files:
		return None
	from datetime import datetime

	return datetime.fromtimestamp(max(os.path.getmtime(f) for f in files))


def _versions() -> list[str]:
	out = []
	for app in frappe.get_installed_apps():
		try:
			version = frappe.get_attr(f"{app}.__version__")
		except Exception:
			version = "?"
		out.append(f"{app} {version}")
	return out


def build_report() -> str:
	parts = [REPORT_HEADER]

	parts.append("## System\n")
	parts.append(f"- Apps: {', '.join(_versions())}")
	parts.append(f"- Site time: {now_datetime()}")
	parts.append(f"- Developer mode: {cint(frappe.conf.developer_mode)}")

	parts.append("\n## Health checks\n")
	for c in health_checks():
		mark = "OK " if c["ok"] else "BAD"
		line = f"- [{mark}] {c['title']}"
		if c["detail"]:
			line += f" ({redact(c['detail'])})"
		parts.append(line)

	failed = frappe.get_all(
		"Integration Inbox",
		filters={"status": ("in", ("Failed", "Gave up"))},
		fields=["name", "endpoint", "status", "attempts", "modified", "last_error"],
		order_by="modified desc",
		limit=5,
	)
	parts.append("\n## Failed requests from outside tools (newest 5)\n")
	if not failed:
		parts.append("None.")
	for row in failed:
		parts.append(f"### {row.endpoint} ({row.status}, {row.attempts} attempts, {row.modified})\n")
		parts.append("```\n" + _short_trace(row.last_error) + "\n```")

	errors = frappe.get_all(
		"Error Log",
		fields=["method", "error", "creation"],
		order_by="creation desc",
		limit=5,
	)
	parts.append("\n## Recent errors (newest 5)\n")
	if not errors:
		parts.append("None.")
	for row in errors:
		parts.append(f"### {redact(row.method) or 'Error'} ({row.creation})\n")
		parts.append("```\n" + _short_trace(row.error) + "\n```")

	parts.append(
		"\n---\nPasswords, API keys, emails and phone numbers were removed from this report. "
		"Read it once before sending in case a customer name appears in an error."
	)
	return "\n".join(parts)


@frappe.whitelist()
def get_health() -> list[dict]:
	frappe.only_for(("System Manager", "SME Supervisor"))
	return health_checks()


@frappe.whitelist()
def get_problem_report() -> str:
	frappe.only_for(("System Manager", "SME Supervisor"))
	return build_report()

"""Serves the setup guide at /start (one owner-only page, no build step)."""

from html import escape
from pathlib import Path

import frappe
from frappe.sessions import get_csrf_token
from frappe.website.page_renderers.base_renderer import BaseRenderer

import sme_core
from sme_core import config

HERE = Path(__file__).parent


class StartPage(BaseRenderer):
	def can_render(self):
		return self.path == "start"

	def render(self):
		if frappe.session.user == "Guest":
			frappe.local.flags.redirect_location = "/login?redirect-to=/start"
			raise frappe.Redirect
		b = config.brand()
		html = (
			(HERE / "shell.html")
			.read_text(encoding="utf-8")
			.replace("{{version}}", sme_core.__version__)
			.replace("{{csrf}}", escape(get_csrf_token()))
			.replace("{{color}}", b["color"])
		)
		response = self.build_response(html)
		response.headers["Cache-Control"] = "no-store"
		response.headers["X-Frame-Options"] = "DENY"
		response.headers["Content-Security-Policy"] = (
			"default-src 'self'; img-src 'self' data: blob:; style-src 'self'; script-src 'self'; "
			"connect-src 'self'; frame-ancestors 'none'"
		)
		frappe.local.response.from_cache = False
		return response

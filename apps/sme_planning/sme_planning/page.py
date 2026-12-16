"""Serves the owner's planning screen at /plan (no website header or footer)."""

from pathlib import Path

import frappe
from frappe.website.page_renderers.base_renderer import BaseRenderer

from sme_core.config import is_enabled

import sme_planning

HERE = Path(__file__).parent


class PlanPage(BaseRenderer):
	def can_render(self):
		return self.path == "plan" and is_enabled("planning")

	def render(self):
		if frappe.session.user == "Guest":
			frappe.local.flags.redirect_location = "/login?redirect-to=/plan"
			raise frappe.Redirect
		html = (HERE / "plan.html").read_text(encoding="utf-8").replace("{{version}}", sme_planning.__version__)
		response = self.build_response(html)
		response.headers["Cache-Control"] = "no-cache"
		response.headers["X-Frame-Options"] = "DENY"
		response.headers["Referrer-Policy"] = "same-origin"
		response.headers["Content-Security-Policy"] = (
			"default-src 'self'; img-src 'self' data: blob:; style-src 'self'; script-src 'self'; "
			"connect-src 'self'; frame-ancestors 'none'"
		)
		frappe.local.response.from_cache = False
		return response

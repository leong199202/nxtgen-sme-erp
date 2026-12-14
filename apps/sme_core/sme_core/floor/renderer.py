"""Serves the floor app at /floor without the website's header and footer.

/floor                      the app shell (one page; the screens are drawn by app.js)
/floor/sw.js                service worker, so the app installs to the home screen
/floor/manifest.webmanifest install details (name, icon, colours)
"""

from pathlib import Path

import frappe
from frappe.website.page_renderers.base_renderer import BaseRenderer

import sme_core

HERE = Path(__file__).parent
PUBLIC = HERE.parent / "public" / "floor"

FILES = {
	"floor/sw.js": (PUBLIC / "sw.js", "application/javascript"),
	"floor/manifest.webmanifest": (PUBLIC / "manifest.webmanifest", "application/manifest+json"),
}


class FloorPage(BaseRenderer):
	def can_render(self):
		return self.path == "floor" or self.path in FILES

	def render(self):
		if self.path in FILES:
			path, mimetype = FILES[self.path]
			response = self.build_response(path.read_text(encoding="utf-8"))
			response.mimetype = mimetype
			response.headers["Cache-Control"] = "no-cache"
			if self.path.endswith("sw.js"):
				response.headers["Service-Worker-Allowed"] = "/floor"
			return response

		html = (HERE / "shell.html").read_text(encoding="utf-8").replace("{{version}}", sme_core.__version__)
		response = self.build_response(html)
		response.headers["Cache-Control"] = "no-cache"
		response.headers["X-Frame-Options"] = "DENY"
		response.headers["Referrer-Policy"] = "same-origin"
		response.headers["Content-Security-Policy"] = (
			"default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; "
			"style-src 'self'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'"
		)
		frappe.local.response.from_cache = False
		return response

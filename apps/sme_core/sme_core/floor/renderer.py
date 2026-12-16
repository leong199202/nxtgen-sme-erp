"""Serves the floor app at /floor without the website's header and footer.

/floor                      the app shell (one page; the screens are drawn by app.js)
/floor/sw.js                service worker, so the app installs to the home screen
/floor/manifest.webmanifest install details (name, icon, colours)
"""

import json
from html import escape
from pathlib import Path

import frappe
from frappe.website.page_renderers.base_renderer import BaseRenderer

import sme_core
from sme_core import config

HERE = Path(__file__).parent
PUBLIC = HERE.parent / "public" / "floor"

FILES = {
	"floor/sw.js": (PUBLIC / "sw.js", "application/javascript"),
	"floor/manifest.webmanifest": (PUBLIC / "manifest.webmanifest", "application/manifest+json"),
}


def brand_manifest(text: str) -> str:
	"""The install details with this business's name and colour."""
	b = config.brand()
	data = json.loads(text)
	data["name"] = data["short_name"] = b["name"][:30]
	data["theme_color"] = b["color"]
	return json.dumps(data)


class FloorPage(BaseRenderer):
	def can_render(self):
		return self.path == "floor" or self.path in FILES

	def render(self):
		if self.path in FILES:
			path, mimetype = FILES[self.path]
			text = path.read_text(encoding="utf-8")
			if self.path.endswith("manifest.webmanifest"):
				text = brand_manifest(text)
			response = self.build_response(text)
			response.mimetype = mimetype
			response.headers["Cache-Control"] = "no-cache"
			if self.path.endswith("sw.js"):
				response.headers["Service-Worker-Allowed"] = "/floor"
			return response

		b = config.brand()
		html = (
			(HERE / "shell.html")
			.read_text(encoding="utf-8")
			.replace("{{version}}", sme_core.__version__)
			.replace("{{title}}", escape(b["name"]))
			.replace("{{color}}", b["color"])
		)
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

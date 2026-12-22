app_name = "sme_core"
app_title = "SME Core"
app_publisher = "SME ERP contributors"
app_description = "Core of the SME ERP: settings, integration inbox and API, custom fields, AutoCount import"
app_email = "noreply@example.com"
app_license = "gpl-3.0"
required_apps = ["erpnext"]

after_install = "sme_core.setup.install.after_install"
after_migrate = "sme_core.setup.install.after_migrate"

# Handlers for Integration Inbox entries, keyed by endpoint name.
# Other apps add their own with the same hook; later apps win on a clash.
sme_inbox_handlers = {
	"core.ping": "sme_core.api.handlers.ping",
}

# The floor app at /floor (phone screens for factory and store workers).
# /start is the owner's first-run setup guide (business name, colour, modules).
page_renderer = ["sme_core.floor.renderer.FloorPage", "sme_core.start.renderer.StartPage"]

# Other apps announce themselves with this hook so the owner can switch them on
# or off (SME Settings, /start). One dict per module; see docs/EXTENDING.md.
#   sme_modules = [{"key": "planning", "title": "Production planner",
#                   "description": "What to order and by when", "default_on": 1}]

# Other apps add their own floor screens (a tile on the home screen plus routes) with
#   sme_floor_modules = [{"key": "machines", "script": "/assets/<app>/floor/<file>.js",
#                         "i18n": "/assets/<app>/floor/i18n", "roles": ["SME Floor Worker"]}]
# See public/floor/app.js ("modules") for the register(floor) contract.
# "needs_photo_reader": True hides the tile when no reader works on this PC.
sme_floor_modules = [
	{
		"key": "paper",
		"module": "core",
		"script": "/assets/sme_core/floor/paper.js",
		"i18n": "/assets/sme_core/floor/paper/i18n",
		"roles": ["SME Floor Worker", "SME Supervisor"],
		"needs_photo_reader": True,
	}
]

scheduler_events = {
	"cron": {
		"*/5 * * * *": ["sme_core.sme_core.doctype.integration_inbox.integration_inbox.retry_failed"],
	},
	"daily": ["sme_core.sme_core.doctype.integration_inbox.integration_inbox.purge_old_done"],
}

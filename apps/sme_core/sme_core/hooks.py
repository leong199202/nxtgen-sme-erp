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
page_renderer = ["sme_core.floor.renderer.FloorPage"]

# Other apps add their own floor screens (a tile on the home screen plus routes) with
#   sme_floor_modules = [{"key": "machines", "script": "/assets/<app>/floor/<file>.js",
#                         "i18n": "/assets/<app>/floor/i18n", "roles": ["SME Floor Worker"]}]
# See public/floor/app.js ("modules") for the register(floor) contract.

scheduler_events = {
	"cron": {
		"*/5 * * * *": ["sme_core.sme_core.doctype.integration_inbox.integration_inbox.retry_failed"],
	},
	"daily": ["sme_core.sme_core.doctype.integration_inbox.integration_inbox.purge_old_done"],
}

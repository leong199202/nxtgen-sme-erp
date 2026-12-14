app_name = "my_module"
app_title = "My Module"
app_publisher = "NxtGen SME ERP contributors"
app_description = "One sentence: what this module does"
app_email = "noreply@example.com"
app_license = "gpl-3.0"
required_apps = ["erpnext", "sme_core"]

# Requests from outside tools arrive through sme_core's inbox. Name each
# endpoint "<module>.<action>" and point it at a function (payload, inbox) -> dict.
sme_inbox_handlers = {
	"my_module.example": "my_module.handlers.example",
}

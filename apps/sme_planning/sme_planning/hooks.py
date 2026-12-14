app_name = "sme_planning"
app_title = "SME Planning"
app_publisher = "NxtGen SME ERP contributors"
app_description = "Production planner: what you can make, what to order and by when, learned from what you really made"
app_email = "noreply@example.com"
app_license = "gpl-3.0"
required_apps = ["erpnext", "sme_core"]

after_install = "sme_planning.setup.after_install"
after_migrate = "sme_planning.setup.after_install"

# The owner's planning screen at /plan (phone first).
page_renderer = ["sme_planning.page.PlanPage"]

# Runs every night with no AI: add new products, learn from what was really
# made, then tell the owner what must be ordered today.
scheduler_events = {
	"daily": ["sme_planning.jobs.nightly"],
}

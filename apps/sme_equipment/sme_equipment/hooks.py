app_name = "sme_equipment"
app_title = "SME Equipment"
app_publisher = "NxtGen SME ERP contributors"
app_description = "Machines and equipment: photo list, instruction manuals, care plans and maintenance records"
app_email = "noreply@example.com"
app_license = "gpl-3.0"
required_apps = ["erpnext", "sme_core"]

# Lets the owner switch this module on or off (SME Settings, and the setup guide at /start).
sme_modules = [
	{
		"key": "equipment",
		"title": "Machines and maintenance",
		"description": "Machine list with photos, manuals, care plans and repair records.",
		"default_on": 1,
	}
]

# Machines screens in the floor app (/floor): a home tile plus routes.
sme_floor_modules = [
	{
		"key": "machines",
		"module": "equipment",  # the switch in SME Settings (see sme_modules below)
		"script": "/assets/sme_equipment/floor/machines.js",
		"i18n": "/assets/sme_equipment/floor/i18n",
		"roles": ["SME Floor Worker", "SME Supervisor", "Maintenance User", "Maintenance Manager"],
	}
]

doc_events = {
	# An email about a manual, sent from a machine's page, marks the manual as "Asked supplier".
	"Communication": {"after_insert": "sme_equipment.api.on_communication"},
}

scheduler_events = {
	"daily": ["sme_equipment.api.daily"],
}

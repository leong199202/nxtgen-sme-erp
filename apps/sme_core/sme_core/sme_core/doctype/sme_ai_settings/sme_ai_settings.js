frappe.ui.form.on("SME AI Settings", {
	refresh(frm) {
		if (frm.doc.provider && frm.doc.provider !== "Off") {
			frm.add_custom_button(__("Test the AI"), async () => {
				if (frm.is_dirty()) await frm.save();
				const r = await frappe.call({ method: "sme_core.ai.test_connection", freeze: true, freeze_message: __("Asking the AI...") });
				const m = r.message || {};
				frappe.msgprint({
					title: m.ok ? __("The AI answered") : __("The AI did not answer"),
					indicator: m.ok ? "green" : "red",
					message: m.ok ? __("It works. Answer: {0}", [frappe.utils.escape_html(m.message)]) : frappe.utils.escape_html(m.message),
				});
			});
		}
	},
});

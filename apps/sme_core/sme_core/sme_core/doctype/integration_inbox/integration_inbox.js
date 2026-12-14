// A failed request can be tried again once its cause is fixed (for example a missing item added).
frappe.ui.form.on("Integration Inbox", {
	refresh(frm) {
		if (!["Failed", "Gave up"].includes(frm.doc.status) || !frappe.user.has_role("System Manager")) return;
		frm.add_custom_button("Try again now", () =>
			frappe.call({
				method: "sme_core.sme_core.doctype.integration_inbox.integration_inbox.retry_now",
				args: { name: frm.doc.name },
				freeze: true,
				callback: ({ message }) => {
					frappe.show_alert({
						message: message.status === "Done" ? "Worked this time." : "Still failing. Read 'Last error'.",
						indicator: message.status === "Done" ? "green" : "red",
					});
					frm.reload_doc();
				},
			})
		);
	},
});

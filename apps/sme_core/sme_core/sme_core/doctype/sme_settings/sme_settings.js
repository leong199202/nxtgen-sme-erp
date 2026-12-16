// Buttons on the SME Settings page, so an owner never needs the command line.

const METHOD = "sme_core.sme_core.doctype.sme_settings.sme_settings.";

function list(title, rows) {
	if (!rows || !rows.length) return "";
	const shown = rows.slice(0, 40).map((r) => `<li>${frappe.utils.escape_html(r)}</li>`).join("");
	const more = rows.length > 40 ? `<li>... and ${rows.length - 40} more</li>` : "";
	return `<p><b>${title}: ${rows.length}</b></p><ul>${shown}${more}</ul>`;
}

function showReport(title, report, dryRun) {
	let html = dryRun
		? `<p><b>Nothing has been saved yet.</b> This is what will happen.</p>`
		: `<p><b>Done.</b></p>`;
	if (report.created) {
		html += list(dryRun ? "Will create" : "Created", report.created);
		html += list("Already there", report.existing);
	} else {
		for (const [part, r] of Object.entries(report)) {
			html += `<h4>${part === "customers" ? "Customers" : "Items"}</h4>`;
			html += list(dryRun ? "Will add" : "Added", r.create);
			html += list(dryRun ? "Will update" : "Updated", r.update);
			html += list("Skipped", r.skipped);
			html += list("Problems", r.errors);
		}
	}
	frappe.msgprint({ title, message: html, wide: true });
}

frappe.ui.form.on("SME Settings", {
	refresh(frm) {
		frm.add_custom_button("Setup guide", () => window.open("/start", "_self"));
		frm.add_custom_button("Pick a template", () => pickTemplate(frm), "Industry");
		if (frm.doc.industry_template) {
			frm.add_custom_button("Remove template", () => removeTemplate(frm), "Industry");
		}
		if (!frm.doc.setup_done) {
			frm.dashboard.set_headline(
				'New here? <a href="/start">Open the setup guide</a>: your business name, colour and what to switch on.'
			);
		}
		frm.add_custom_button("Check rack list", () => run(frm, "create_racks", 1, "Rack check"), "Racks");
		frm.add_custom_button("Create racks", () => run(frm, "create_racks", 0, "Racks"), "Racks");
		frm.add_custom_button("Check files", () => run(frm, "import_autocount", 1, "AutoCount check"), "AutoCount");
		frm.add_custom_button("Import now", () => {
			frappe.confirm("Bring in the customers and items from the attached AutoCount files now?", () =>
				run(frm, "import_autocount", 0, "AutoCount import")
			);
		}, "AutoCount");
		frm.add_custom_button("Check system health", () => showHealth(), "Help");
		frm.add_custom_button("Copy problem report for AI", () => copyReport(), "Help");
	},
});

const SUPPORT = "sme_core.support.";

function showHealth() {
	frappe.call({
		method: SUPPORT + "get_health",
		freeze: true,
		freeze_message: "Checking...",
		callback: ({ message: checks }) => {
			const rows = checks
				.map((c) => {
					const colour = c.ok ? "green" : "red";
					const word = c.ok ? "OK" : "Needs attention";
					const fix = c.fix ? `<div class="text-muted">What to do: ${frappe.utils.escape_html(c.fix)}</div>` : "";
					const detail = c.detail ? ` <span class="text-muted">(${frappe.utils.escape_html(c.detail)})</span>` : "";
					return `<div style="margin-bottom:10px"><span class="indicator-pill ${colour}">${word}</span>
						<b>${frappe.utils.escape_html(c.title)}</b>${detail}${fix}</div>`;
				})
				.join("");
			const bad = checks.filter((c) => !c.ok).length;
			frappe.msgprint({
				title: bad ? `${bad} thing(s) need attention` : "Everything looks fine",
				message: rows,
				wide: true,
			});
		},
	});
}

function copyReport() {
	frappe.call({
		method: SUPPORT + "get_problem_report",
		freeze: true,
		freeze_message: "Collecting...",
		callback: ({ message: text }) => {
			const d = new frappe.ui.Dialog({
				title: "Problem report for your AI assistant",
				size: "extra-large",
				fields: [
					{
						fieldtype: "HTML",
						options: `<p>1. Press <b>Copy</b>. 2. Open your AI assistant (Claude, ChatGPT, Gemini...).
							3. Paste, then write what you were doing when it went wrong.
							Passwords, keys, emails and phone numbers are already removed.</p>`,
					},
					{ fieldname: "report", fieldtype: "Code", options: "Markdown", read_only: 1, default: text },
				],
				primary_action_label: "Copy",
				primary_action() {
					frappe.utils.copy_to_clipboard(text);
				},
			});
			d.show();
		},
	});
}

function run(frm, method, dryRun, title) {
	const go = () =>
		frappe.call({
			method: METHOD + method,
			args: { dry_run: dryRun },
			freeze: true,
			freeze_message: dryRun ? "Checking..." : "Working...",
			callback: (r) => r.message && showReport(title, r.message, dryRun),
		});
	if (frm.is_dirty()) frm.save().then(go);
	else go();
}

// ---- Industry templates: pick, see what will happen, then set it up.

function templateReport(r) {
	let html = "";
	html += list(r.dry_run ? "Will add" : "Added", r.created);
	html += list("Already there, left as it is", r.existing);
	html += list("Skipped", r.skipped);
	return html || "<p>Everything in this template is already set up.</p>";
}

function pickTemplate(frm) {
	if (!frm.doc.company) {
		frappe.msgprint("Pick the Company first, then save.");
		return;
	}
	frappe.call({ method: METHOD + "industry_templates" }).then((r) => {
		const templates = r.message || [];
		const d = new frappe.ui.Dialog({
			title: "Pick your industry",
			fields: [
				{
					fieldname: "template",
					fieldtype: "Select",
					label: "Industry",
					reqd: 1,
					options: templates.map((t) => ({ value: t.key, label: t.title })),
					default: frm.doc.industry_template || (templates[0] && templates[0].key),
					onchange: () => showSummary(),
				},
				{ fieldname: "summary", fieldtype: "HTML" },
			],
			primary_action_label: "See what it adds",
			primary_action(values) {
				d.hide();
				checkTemplate(frm, values.template);
			},
		});
		function showSummary() {
			const t = templates.find((x) => x.key === d.get_value("template"));
			d.fields_dict.summary.$wrapper.html(t ? `<p>${frappe.utils.escape_html(t.summary)}</p>` : "");
		}
		d.show();
		showSummary();
	});
}

function checkTemplate(frm, template) {
	const go = () =>
		frappe.call({
			method: METHOD + "apply_industry_template",
			args: { template, dry_run: 1 },
			freeze: true,
			freeze_message: "Checking...",
		}).then((r) => {
			const rep = r.message;
			const d = new frappe.ui.Dialog({
				title: rep.template,
				size: "large",
				fields: [{ fieldname: "report", fieldtype: "HTML" }],
				primary_action_label: "Set it up",
				primary_action() {
					d.hide();
					frappe.call({
						method: METHOD + "apply_industry_template",
						args: { template, dry_run: 0 },
						freeze: true,
						freeze_message: "Setting up...",
					}).then((r2) => {
						frappe.msgprint({
							title: `${r2.message.template}: done`,
							message:
								templateReport(r2.message) +
								"<p>Next: open <b>Note</b> for the Malaysian rules checklist, and change the sample items and recipe (BOM) to your own.</p>",
							wide: true,
						});
						frm.reload_doc();
					});
				},
			});
			d.fields_dict.report.$wrapper.html(
				"<p><b>Nothing has been saved yet.</b> This is what will happen.</p>" + templateReport(rep)
			);
			d.show();
		});
	if (frm.is_dirty()) frm.save().then(go);
	else go();
}

function removeTemplate(frm) {
	frappe.confirm(
		"Remove what the template added? Anything you have already used (stock, orders, edited recipes) stays.",
		() =>
			frappe.call({ method: METHOD + "remove_industry_template", freeze: true, freeze_message: "Removing..." }).then((r) => {
				frappe.msgprint({
					title: "Template removed",
					message: list("Removed", r.message.removed) + list("Kept because it is in use", r.message.kept),
					wide: true,
				});
				frm.reload_doc();
			})
	);
}

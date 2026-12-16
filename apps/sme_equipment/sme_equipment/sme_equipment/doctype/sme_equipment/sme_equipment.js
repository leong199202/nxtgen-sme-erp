// Office buttons on a machine's page. Every button works without AI; AI only
// fills drafts that a person checks. Nothing is ever emailed without pressing Send.

const M = "sme_equipment.api.";
const esc = (s) => frappe.utils.escape_html(s == null ? "" : String(s));

frappe.ui.form.on("SME Equipment", {
	async refresh(frm) {
		frm.set_intro("");
		if (frm.is_new()) return;
		if (!frm.doc.details_checked) {
			frm.set_intro(__("Added from a phone. Check the details, then tick <b>Details checked by the office</b>."), "orange");
		}
		const opts = (await frappe.call({ method: M + "options", args: { name: frm.doc.name }, type: "GET" })).message || {};
		frm._sme = opts;
		const ai = opts.ai || {};

		const LABEL = __("Label photo");
		if (ai.enabled && (frm.doc.nameplate_photo || frm.doc.photo)) {
			frm.add_custom_button(__("Read the label with AI"), () => readLabel(frm), LABEL);
		}

		const MANUAL = __("Manual");
		if (frm.doc.manual_file || frm.doc.manual_url) {
			frm.add_custom_button(__("Open the manual"), () => window.open(frm.doc.manual_file || frm.doc.manual_url, "_blank", "noopener"), MANUAL);
		}
		if (ai.web) frm.add_custom_button(__("Find the manual with AI"), () => findManual(frm), MANUAL);
		(opts.search_links || []).forEach((l) => frm.add_custom_button(l.label, () => window.open(l.url, "_blank", "noopener"), MANUAL));
		if (frm.doc.manual_url && !frm.doc.manual_file) {
			frm.add_custom_button(__("Save a copy of the manual"), () => saveCopy(frm), MANUAL);
		}
		frm.add_custom_button(__("Ask the supplier for the manual"), () => askSupplier(frm), MANUAL);

		const CARE = __("Care plan");
		frm.add_custom_button(__("Suggest care jobs"), () => suggestTasks(frm), CARE);
		frm.add_custom_button(__("Record a job or repair"), () => {
			frappe.new_doc("SME Maintenance Log", { equipment: frm.doc.name });
		}, CARE);
		frm.add_custom_button(__("Maintenance history"), () => {
			frappe.set_route("List", "SME Maintenance Log", { equipment: frm.doc.name });
		}, CARE);

		if (!frm.doc.manual_file && !frm.doc.manual_url && frm.doc.manual_status !== "Asked supplier") {
			frm.dashboard.set_headline_alert(
				`<div class="row"><div class="col-xs-12">${esc(__("No instruction manual yet."))} ${
					ai.web ? esc(__("Try Manual > Find the manual with AI, or ask the supplier.")) : esc(__("Search the web from the Manual menu, or ask the supplier."))
				}</div></div>`,
				"yellow"
			);
		}
	},
});

async function readLabel(frm) {
	const r = (await frappe.call({ method: M + "read_label", args: { name: frm.doc.name }, freeze: true, freeze_message: __("Reading the label...") })).message;
	if (!r.ok) return frappe.msgprint({ title: __("Could not read the label"), message: esc(r.message), indicator: "orange" });
	await frm.reload_doc();
	frappe.show_alert({ message: r.filled.length ? __("Filled in: {0}. Please check them.", [r.filled.join(", ")]) : __("Nothing new could be read."), indicator: "green" }, 7);
}

async function findManual(frm) {
	const r = (await frappe.call({ method: M + "find_manual", args: { name: frm.doc.name }, freeze: true, freeze_message: __("Searching the web for the manual (up to a minute)...") })).message;
	if (!r.ok) {
		return frappe.msgprint({ title: __("No search"), message: esc(r.message), indicator: "orange" });
	}
	const manuals = r.manuals || [];
	const contact = r.contact || {};
	let html = `<p>${esc(r.note || "")}</p>`;
	if (manuals.length) {
		html += `<p><b>${esc(__("Manuals found. Open one to check it is the right machine, then press Use."))}</b></p><table class="table table-bordered"><tbody>`;
		manuals.forEach((m, i) => {
			html += `<tr><td>${esc(m.title || m.url)}${m.from_maker ? ` <span class="indicator-pill green">${esc(__("Maker's site"))}</span>` : ""}<br><a href="${esc(m.url)}" target="_blank" rel="noopener noreferrer">${esc(m.url)}</a></td>
				<td style="width:90px"><button class="btn btn-xs btn-primary" data-use="${i}">${esc(__("Use"))}</button></td></tr>`;
		});
		html += `</tbody></table>`;
	} else {
		html += `<p><b>${esc(__("No manual found online."))}</b> ${esc(__("You can ask the supplier for it."))}</p>`;
	}
	if (contact.email || contact.url || contact.phone) {
		html += `<p>${esc(__("Contact for manuals"))}: ${esc([contact.name, contact.email, contact.phone, contact.url].filter(Boolean).join(" · "))}</p>`;
	}
	const d = new frappe.ui.Dialog({
		title: __("Manual search"),
		fields: [{ fieldtype: "HTML", fieldname: "out", options: html }],
		primary_action_label: manuals.length ? __("Close") : __("Ask the supplier"),
		primary_action: () => {
			d.hide();
			if (!manuals.length) askSupplier(frm, contact.email);
		},
	});
	d.show();
	d.$wrapper.find("[data-use]").on("click", async (e) => {
		const m = manuals[+e.currentTarget.dataset.use];
		await frappe.call({ method: M + "use_manual_link", args: { name: frm.doc.name, url: m.url, title: m.title || "" } });
		d.hide();
		await frm.reload_doc();
		frappe.confirm(__("Keep a copy of this manual in the system, in case the link stops working?"), () => saveCopy(frm));
	});
	if ((r.maintenance || []).length) {
		frappe.show_alert({ message: __("The maker's page also lists care jobs. Use Care plan > Suggest care jobs after saving the manual."), indicator: "blue" }, 8);
	}
}

async function saveCopy(frm) {
	const r = (await frappe.call({ method: M + "save_manual_copy", args: { name: frm.doc.name }, freeze: true, freeze_message: __("Downloading the manual...") })).message;
	if (!r.ok) return frappe.msgprint({ message: esc(r.message), indicator: "orange" });
	await frm.reload_doc();
	frappe.show_alert({ message: __("Manual saved."), indicator: "green" });
}

function askSupplier(frm, suggestedEmail) {
	const d = new frappe.ui.Dialog({
		title: __("Ask the supplier for the manual"),
		fields: [
			{ fieldtype: "HTML", options: `<p class="text-muted">${esc(__("We write the email for you. You read it, change anything you like, and press Send yourself. Nothing is sent until you do."))}</p>` },
			{ fieldtype: "Select", fieldname: "language", label: __("Write it in"), options: [
				{ value: "en", label: "English" }, { value: "ms", label: "Bahasa Melayu" }, { value: "zh", label: "中文" },
			], default: "en" },
		],
		primary_action_label: __("Write the email"),
		primary_action: async ({ language }) => {
			d.hide();
			const draft = (await frappe.call({ method: M + "draft_manual_request", args: { name: frm.doc.name, language }, type: "GET" })).message;
			if (!draft.recipients && suggestedEmail) draft.recipients = suggestedEmail;
			showDraft(frm, draft);
		},
	});
	d.show();
}

function showDraft(frm, draft) {
	const hasEmailAccount = frappe.boot.email_accounts && frappe.boot.email_accounts.length;
	const d = new frappe.ui.Dialog({
		title: __("Email to the supplier"),
		size: "large",
		fields: [
			{ fieldtype: "Data", fieldname: "to", label: __("To"), options: "Email", default: draft.recipients || "",
			  description: draft.recipients ? "" : __("No supplier email yet. Type it here, or fill Supplier email on the machine.") },
			{ fieldtype: "Data", fieldname: "subject", label: __("Subject"), default: draft.subject },
			{ fieldtype: "Small Text", fieldname: "message", label: __("Message"), default: draft.message },
			{ fieldtype: "HTML", options: draft.label_photo ? `<p class="text-muted">${esc(__("Tip: attach the label photo so the supplier knows the exact model."))}</p>` : "" },
		],
		primary_action_label: hasEmailAccount ? __("Review and send from the system") : __("Open in my email app"),
		primary_action: (v) => {
			d.hide();
			if (hasEmailAccount) {
				// ERPNext's own email window: the person presses Send there.
				new frappe.views.CommunicationComposer({
					doc: frm.doc,
					frm,
					recipients: v.to,
					subject: v.subject,
					message: frappe.utils.escape_html(v.message).replace(/\n/g, "<br>"),
					attachments: draft.label_photo ? [draft.label_photo] : [],
				});
			} else {
				window.location.href = `mailto:${encodeURIComponent(v.to || "")}?subject=${encodeURIComponent(v.subject)}&body=${encodeURIComponent(v.message)}`;
				frappe.confirm(__("Did you send the email?"), async () => {
					await frappe.call({ method: M + "mark_asked", args: { name: frm.doc.name } });
					frm.reload_doc();
				});
			}
		},
		secondary_action_label: __("Copy text"),
		secondary_action: () => {
			const v = d.get_values(true);
			frappe.utils.copy_to_clipboard(`${v.subject}\n\n${v.message}`);
		},
	});
	d.show();
}

async function suggestTasks(frm) {
	if (frm.is_dirty()) await frm.save();
	const r = (await frappe.call({ method: M + "suggest_tasks", args: { name: frm.doc.name }, freeze: true, freeze_message: __("Finding care jobs...") })).message;
	const tasks = r.tasks || [];
	const have = new Set((frm.doc.tasks || []).map((t) => (t.task || "").trim().toLowerCase()));
	const rows = tasks
		.map((t, i) => {
			const dup = have.has(t.task.trim().toLowerCase());
			return `<tr${dup ? ' class="text-muted"' : ""}>
				<td><input type="checkbox" data-i="${i}" ${dup ? "disabled" : "checked"}></td>
				<td>${esc(t.task)}${t.legal ? ` <span class="indicator-pill red">${esc(__("Law"))}</span>` : ""}${t.how ? `<br><small class="text-muted">${esc(t.how)}</small>` : ""}</td>
				<td style="white-space:nowrap">${esc(__("Every {0} {1}", [t.every, __(t.unit)]))}</td>
				<td><small>${esc(__(t.source))}</small></td></tr>`;
		})
		.join("");
	const d = new frappe.ui.Dialog({
		title: __("Suggested care jobs"),
		size: "large",
		fields: [{ fieldtype: "HTML", fieldname: "out", options: `<p>${esc(r.message || "")}</p>
			<table class="table table-bordered"><tbody>${rows}</tbody></table>
			<p class="text-muted">${esc(__("Tick the ones to add. You can change how often in the table afterwards."))}</p>` }],
		primary_action_label: __("Add ticked jobs"),
		primary_action: async () => {
			const picked = [...d.$wrapper.find("input[data-i]:checked")].map((el) => tasks[+el.dataset.i]);
			d.hide();
			if (!picked.length) return;
			const res = (await frappe.call({ method: M + "add_tasks", args: { name: frm.doc.name, tasks: JSON.stringify(picked) } })).message;
			await frm.reload_doc();
			frappe.show_alert({ message: __("{0} care jobs added.", [res.added]), indicator: "green" });
		},
	});
	d.show();
}

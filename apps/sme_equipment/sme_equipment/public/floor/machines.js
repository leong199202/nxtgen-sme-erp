// Machines screens for the floor app. Loaded by app.js through the sme_floor_modules hook.
// Picture first: a grid of machine photos, a detail page with big "Done" buttons,
// and adding a machine by taking two photos. No typing anywhere.

const M = "sme_equipment.floor.";
const MAX_SIDE = 1280;

export function register(floor) {
  const { t, esc, icon, api, screen, go, toast, vibrate, empty, showError, fmt, state, SignedOut } = floor;

  if (!document.querySelector("link[data-machines]")) {
    const css = document.createElement("link");
    css.rel = "stylesheet";
    css.href = "/assets/sme_equipment/floor/machines.css";
    css.dataset.machines = "1";
    document.head.append(css);
  }

  floor.tile({
    route: "machines",
    icon: "tool",
    label: "mc_title",
    kind: "produce",
    badge: async () => (await api(M + "summary")).attention,
  });
  floor.route("machines", showMachines);
  floor.route("machine", showMachine);
  floor.route("machine-add", showAdd);

  // ---------- helpers ----------

  const statusKey = (s) => ({ Working: "ok", "Needs attention": "warn", "Not working": "bad" })[s] || "ok";

  function chips(m) {
    const out = [];
    if (m.status === "Not working") out.push(`<span class="mc-chip mc-chip--bad">${icon("alert-triangle")}${esc(t("mc_stopped"))}</span>`);
    else if (m.status === "Needs attention") out.push(`<span class="mc-chip mc-chip--warn">${icon("alert-triangle")}${esc(t("mc_attention"))}</span>`);
    if (m.care === "Overdue") out.push(`<span class="mc-chip mc-chip--bad">${icon("clock")}${esc(t("mc_overdue"))}</span>`);
    else if (m.care === "Due soon") out.push(`<span class="mc-chip mc-chip--warn">${icon("calendar-due")}${esc(t("mc_soon"))}</span>`);
    if (!out.length) out.push(`<span class="mc-chip mc-chip--ok">${icon("circle-check")}${esc(t("mc_ok"))}</span>`);
    return out.join("");
  }

  function dueText(due) {
    if (due.days == null) return "";
    if (due.days < 0) return t("mc_days_late", { n: fmt(-due.days) });
    if (due.days === 0) return t("mc_today");
    return t("mc_in_days", { n: fmt(due.days) });
  }

  // Phone photos are 3-12 MB: shrink to 1280 px JPEG before sending (works on weak Wi-Fi).
  function shrink(file) {
    return new Promise((resolve, reject) => {
      const url = URL.createObjectURL(file);
      const img = new Image();
      img.onload = () => {
        const k = Math.min(1, MAX_SIDE / Math.max(img.width, img.height));
        const c = document.createElement("canvas");
        c.width = Math.round(img.width * k);
        c.height = Math.round(img.height * k);
        c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
        URL.revokeObjectURL(url);
        resolve(c.toDataURL("image/jpeg", 0.82));
      };
      img.onerror = () => { URL.revokeObjectURL(url); reject(new Error("photo")); };
      img.src = url;
    });
  }

  // A big picture button that opens the camera. Calls onPhoto(dataUrl).
  function cameraInput(onPhoto) {
    const input = document.createElement("input");
    input.type = "file";
    input.accept = "image/*";
    input.setAttribute("capture", "environment");
    input.hidden = true;
    input.addEventListener("change", async () => {
      const file = input.files?.[0];
      if (!file) return;
      try { onPhoto(await shrink(file)); } catch { toast(t("mc_photo_failed"), "problem"); }
      input.value = "";
    });
    document.body.append(input);
    return { open: () => input.click(), remove: () => input.remove() };
  }

  // ---------- grid ----------

  async function showMachines() {
    screen(`<div class="mc-grid">${'<div class="skeleton skeleton--tile"></div>'.repeat(4)}</div>`, {
      title: t("mc_title"),
      back: "home",
      footer: `<button class="btn btn--produce" data-go="machine-add">${icon("camera")}<span>${esc(t("mc_add"))}</span></button>`,
    });
    floor.say("mc_title");
    let r;
    try { r = await api(M + "machines"); } catch (e) { return e instanceof SignedOut ? go("who") : showError("machines"); }
    const body = document.querySelector(".body");
    if (!r.machines.length) { body.innerHTML = empty("tool", t("mc_none")); return; }
    // Machines that need someone come first.
    const rank = (m) => (m.status === "Not working" ? 0 : m.care === "Overdue" || m.status === "Needs attention" ? 1 : m.care === "Due soon" ? 2 : 3);
    const list = [...r.machines].sort((a, b) => rank(a) - rank(b));
    body.innerHTML = `<div class="mc-grid">${list
      .map(
        (m) => `<button class="mc-card mc-card--${statusKey(m.status)}" data-go="machine/${encodeURIComponent(m.id)}">
          ${m.photo ? `<img class="mc-card__photo" src="${esc(m.photo)}" alt="" loading="lazy">` : `<div class="mc-card__photo mc-card__photo--none">${icon("tool")}</div>`}
          <span class="mc-card__name">${esc(m.name)}</span>
          <span class="mc-chips">${chips(m)}</span>
        </button>`
      )
      .join("")}</div>`;
  }

  // ---------- one machine ----------

  async function showMachine(id) {
    screen(`<div class="skeleton skeleton--row"></div><div class="skeleton skeleton--row"></div>`, { title: t("mc_title"), back: "machines" });
    let m;
    try { m = await api(M + "machine", { id }); } catch (e) { return e instanceof SignedOut ? go("who") : showError(`machine/${id}`); }
    screen(
      `<div class="mc-hero">
        ${m.photo ? `<img class="mc-hero__photo" src="${esc(m.photo)}" alt="">` : `<div class="mc-hero__photo mc-card__photo--none">${icon("tool")}</div>`}
        <div>
          <div class="mc-hero__name">${esc(m.name)}</div>
          ${m.location ? `<div class="mc-hero__where">${icon("map-pin")}${esc(m.location)}</div>` : ""}
          <div class="mc-chips">${chips({ status: m.status, care: m.tasks.some((x) => x.due.state === "overdue") ? "Overdue" : "OK" })}</div>
        </div>
      </div>
      ${m.manual ? `<a class="mc-manual" href="${esc(m.manual)}" target="_blank" rel="noopener">${icon("book")}<span>${esc(t("mc_manual"))}</span></a>` : ""}
      <h2 class="room">${esc(t("mc_jobs"))}</h2>
      ${m.tasks.length ? `<ul class="mc-jobs">${m.tasks.map(jobRow).join("")}</ul>` : `<p class="mc-hint">${esc(t("mc_no_jobs"))}</p>`}
      ${m.history.length ? `<h2 class="room">${esc(t("mc_history"))}</h2><ul class="mc-history">${m.history
        .map((h) => `<li><b>${esc(h.date)}</b> ${esc(h.task || t("mc_kind_" + h.kind.replace(/ /g, "_")))} <span class="mc-out mc-out--${h.outcome === "OK" ? "ok" : "bad"}">${esc(t("mc_out_" + h.outcome.replace(/ /g, "_")))}</span><br><small>${esc(h.by)}</small></li>`)
        .join("")}</ul>` : ""}`,
      {
        title: m.name,
        back: "machines",
        footer: `<button class="btn btn--problem" data-act="problem">${icon("alert-triangle")}<span>${esc(t("mc_report"))}</span></button>`,
      }
    );
    const root = document.getElementById("app");
    root.querySelectorAll("[data-done]").forEach((b) => b.addEventListener("click", () => markDone(m, b.dataset.done, b)));
    root.querySelector("[data-act=problem]").addEventListener("click", () => reportSheet(m));
  }

  function jobRow(j) {
    return `<li class="mc-job mc-job--${j.due.state}">
      <div class="mc-job__text">
        <div class="mc-job__name">${esc(j.task)}${j.legal ? ` <span class="mc-law">${esc(t("mc_law"))}</span>` : ""}</div>
        <div class="mc-job__due">${esc(dueText(j.due))}</div>
      </div>
      <button class="mc-done" data-done="${esc(j.task)}" aria-label="${esc(t("mc_done"))}">${icon("check")}<span>${esc(t("mc_done"))}</span></button>
    </li>`;
  }

  async function markDone(m, task, btn) {
    btn.disabled = true;
    try {
      await api(M + "log_job", { id: m.id, kind: "Care job", task, outcome: "OK" }, { post: true, retries: 1 });
      vibrate(40);
      floor.say("mc_saved");
      toast(t("mc_saved"));
      showMachine(m.id);
    } catch {
      btn.disabled = false;
      toast(t("offline"), "problem");
    }
  }

  // Something is wrong: two big choices, optional photo, one send button.
  function reportSheet(m) {
    let outcome = null;
    let photo = null;
    const cam = cameraInput((url) => { photo = url; paint(); });
    const sheet = document.createElement("div");
    sheet.className = "mc-sheet";
    sheet.setAttribute("role", "dialog");
    document.body.append(sheet);
    const close = () => { cam.remove(); sheet.remove(); };
    function paint() {
      let panel = sheet.firstElementChild; // the panel slides in once; later taps only change its content
      if (!panel) { panel = document.createElement("div"); panel.className = "mc-sheet__panel"; sheet.append(panel); }
      panel.innerHTML = `<h2>${esc(t("mc_report"))}</h2>
        <div class="mc-choice">
          <button class="mc-pick mc-pick--warn" aria-pressed="${outcome === "Problem found"}" data-o="Problem found">${icon("alert-triangle")}<span>${esc(t("mc_problem_still_runs"))}</span></button>
          <button class="mc-pick mc-pick--bad" aria-pressed="${outcome === "Machine stopped"}" data-o="Machine stopped">${icon("x")}<span>${esc(t("mc_problem_stopped"))}</span></button>
        </div>
        <button class="btn btn--quiet" data-cam>${photo ? `<img class="mc-thumb" src="${photo}" alt="">` : icon("camera")}<span>${esc(t("mc_add_photo"))}</span></button>
        <div class="mc-sheet__row">
          <button class="btn btn--quiet" data-close>${icon("x")}<span>${esc(t("back"))}</span></button>
          <button class="btn btn--problem" data-send ${outcome ? "" : "disabled"}>${icon("check")}<span>${esc(t("mc_send"))}</span></button>
        </div>`;
      sheet.querySelectorAll("[data-o]").forEach((b) => b.addEventListener("click", () => { outcome = b.dataset.o; paint(); }));
      sheet.querySelector("[data-cam]").addEventListener("click", cam.open);
      sheet.querySelector("[data-close]").addEventListener("click", close);
      sheet.querySelector("[data-send]").addEventListener("click", async (e) => {
        e.currentTarget.disabled = true;
        try {
          await api(M + "log_job", { id: m.id, kind: "Breakdown", outcome, photo }, { post: true, retries: 1 });
          close();
          vibrate(40);
          toast(t("mc_reported"));
          showMachine(m.id);
        } catch {
          e.currentTarget.disabled = false;
          toast(t("offline"), "problem");
        }
      });
    }
    paint();
  }

  // ---------- add a machine: two photos ----------

  function showAdd() {
    const shots = { photo: null, label: null };
    let busy = false;
    const camMachine = cameraInput((u) => { shots.photo = u; paint(); });
    const camLabel = cameraInput((u) => { shots.label = u; paint(); });
    const cleanup = () => { camMachine.remove(); camLabel.remove(); window.removeEventListener("hashchange", cleanup); };
    window.addEventListener("hashchange", cleanup);

    function paint() {
      const slot = (key, ic, label, hint) => `<button class="mc-shot ${shots[key] ? "mc-shot--done" : ""}" data-shot="${key}">
          ${shots[key] ? `<img src="${shots[key]}" alt="">` : `<span class="mc-shot__icon">${icon(ic)}</span>`}
          <span class="mc-shot__label">${esc(label)}</span>
          <span class="mc-shot__hint">${esc(hint)}</span>
        </button>`;
      screen(
        `<div class="mc-shots">
          ${slot("photo", "camera", t("mc_shot_machine"), t("mc_shot_machine_hint"))}
          ${slot("label", "scan", t("mc_shot_label"), t("mc_shot_label_hint"))}
        </div>`,
        {
          title: t("mc_add"),
          back: "machines",
          footer: `<button class="btn btn--take-in" data-save ${shots.photo && !busy ? "" : "disabled"}>${icon("check")}<span>${esc(t("mc_save"))}</span></button>`,
        }
      );
      const root = document.getElementById("app");
      root.querySelector('[data-shot="photo"]').addEventListener("click", camMachine.open);
      root.querySelector('[data-shot="label"]').addEventListener("click", camLabel.open);
      root.querySelector("[data-save]").addEventListener("click", async () => {
        busy = true; paint();
        try {
          const r = await api(M + "add_machine", { photo: shots.photo, label_photo: shots.label }, { post: true, retries: 1 });
          cleanup();
          vibrate(40);
          toast(t(r.reading ? "mc_added_reading" : "mc_added"));
          go("machines");
        } catch {
          busy = false; paint();
          toast(t("offline"), "problem");
        }
      });
    }
    paint();
  }
}

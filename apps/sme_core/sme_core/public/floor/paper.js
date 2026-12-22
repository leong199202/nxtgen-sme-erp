// "Read a paper": take a photo of a supplier delivery order, check what was read, correct it,
// and make a DRAFT stock-in. Loaded by app.js through the sme_floor_modules hook.
// Picture first: item photos to tap, big plus and minus, doubtful numbers in red.
// Every correction teaches the reader (sme_core.ocr.teach), so it improves as it is used.

const OCR = "sme_core.ocr.";
const PAPER = "sme_core.paper.";
const MAX_SIDE = 1600;
const COLUMNS = ["item", "qty"];
const FIELDS = ["Supplier", "Document number"];

export function register(floor) {
  const { t, esc, icon, api, screen, go, toast, vibrate, empty, showError, state, SignedOut } = floor;

  if (!document.querySelector("link[data-paper]")) {
    const css = document.createElement("link");
    css.rel = "stylesheet";
    css.href = "/assets/sme_core/floor/paper.css";
    css.dataset.paper = "1";
    document.head.append(css);
  }

  floor.tile({ route: "paper", icon: "photo", label: "pp_title", kind: "take-in" });
  floor.route("paper", showStart);
  floor.route("paper-check", showCheck);
  floor.route("paper-item", showItemPicker);
  floor.route("paper-supplier", showSupplierPicker);
  floor.route("paper-done", showDone);
  floor.route("paper-teach", showTeach);

  // What the person is checking. Lives only until the draft is saved.
  let draft = null;
  let pickLine = -1;
  let thumb = ""; // the photo being checked, shown above the lines so handwriting can be compared

  const num = (v) => Number.parseFloat(String(v).replace(/,/g, ""));

  // Phone photos are 3-12 MB: shrink to a JPEG that still shows handwriting.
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
        c.toBlob((b) => (b ? resolve(b) : reject(new Error("photo"))), "image/jpeg", 0.88);
      };
      img.onerror = () => { URL.revokeObjectURL(url); reject(new Error("photo")); };
      img.src = url;
    });
  }

  async function upload(blob) {
    const form = new FormData();
    form.append("file", blob, "paper.jpg");
    form.append("fields", JSON.stringify(FIELDS));
    form.append("columns", JSON.stringify(COLUMNS));
    const res = await fetch("/api/method/" + OCR + "read_photo", {
      method: "POST",
      credentials: "same-origin",
      headers: { Accept: "application/json", "X-Frappe-CSRF-Token": state.csrf || "" },
      body: form,
    });
    if (res.status === 401 || res.status === 403) throw new SignedOut();
    const body = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(body.exception || `HTTP ${res.status}`);
    return body.message;
  }

  // ---------- start: one big camera button ----------

  async function showStart() {
    draft = null;
    screen(
      `<div class="pp-start">
         <div class="pp-start__art">${icon("photo")}</div>
         <p class="pp-start__text">${esc(t("pp_intro"))}</p>
       </div>`,
      {
        title: t("pp_title"),
        back: "home",
        footer: `<button class="btn btn--take-in" data-action="take">${icon("camera")}<span>${esc(t("pp_take"))}</span></button>
          <button class="btn btn--quiet" data-action="gallery">${icon("photo")}<span>${esc(t("pp_gallery"))}</span></button>
          <button class="btn btn--quiet" data-go="paper-teach">${icon("book")}<span>${esc(t("pp_teach"))}</span></button>`,
      }
    );
    floor.say?.("pp_take");
    let ready = true;
    try {
      ready = (await api(OCR + "status")).available;
    } catch (e) {
      if (e instanceof SignedOut) return go("who");
    }
    if (!ready) {
      document.querySelector(".pp-start__text").textContent = t("pp_unavailable");
      document.querySelector("[data-action=take]").disabled = true;
      document.querySelector("[data-action=gallery]").disabled = true;
      return;
    }
    // Two hidden pickers: the camera (opens it straight away) and the phone's photo gallery.
    const picker = (button, camera) => {
      const input = document.createElement("input");
      input.type = "file";
      input.accept = "image/*";
      if (camera) input.setAttribute("capture", "environment");
      input.hidden = true;
      input.addEventListener("change", () => input.files?.[0] && read(input.files[0]));
      document.querySelector(".footer").append(input);
      document.querySelector(`[data-action=${button}]`).addEventListener("click", () => input.click());
    };
    picker("take", true);
    picker("gallery", false);
  }

  async function read(file) {
    screen(`<div class="pp-reading"><div class="skeleton skeleton--tile"></div><p>${esc(t("pp_reading"))}</p></div>`, {
      title: t("pp_title"),
    });
    let result;
    try {
      const blob = await shrink(file);
      if (thumb) URL.revokeObjectURL(thumb);
      thumb = URL.createObjectURL(blob);
      const out = await upload(blob);
      if (!out.ok) throw new Error(out.message || "no reader");
      result = out.result;
    } catch (e) {
      if (e instanceof SignedOut) return go("who");
      toast(t("pp_failed"), "problem");
      return go("paper");
    }
    if (!result.text && !result.lines.length) {
      toast(t("pp_none"), "problem");
      return go("paper");
    }
    draft = {
      reader: result.reader,
      notes: result.notes || [],
      needsCheck: result.needs_check,
      docNo: result.fields["Document number"] || "",
      supplier: null,
      supplierText: result.fields.Supplier || "",
      lines: result.lines.map((l) => ({
        written: l.item,
        item: null,
        photo: "",
        name: "",
        qty: l.qty,
        readQty: l.qty,
        doubt: l.doubt,
      })),
    };
    await Promise.all([
      matchSupplier(),
      ...draft.lines.map(async (l) => {
        const found = await api(PAPER + "find_items", { text: l.written }).catch(() => []);
        const exact = found.find((i) => (i.item_name || "").toLowerCase() === l.written.toLowerCase());
        if (exact) Object.assign(l, { item: exact.name, name: exact.item_name || exact.name, photo: exact.image || "" });
      }),
    ]);
    go("paper-check");
  }

  async function matchSupplier() {
    if (!draft.supplierText) return;
    const found = await api(PAPER + "find_suppliers", { text: draft.supplierText }).catch(() => []);
    if (found.length === 1) draft.supplier = found[0];
  }

  // ---------- check: the person looks at every line ----------

  function lineHtml(l, i) {
    const photo = l.photo
      ? `<img class="pp-line__photo" src="${esc(l.photo)}" alt="">`
      : `<div class="pp-line__photo pp-line__photo--none">${icon("box")}</div>`;
    const bad = l.doubt || !(num(l.qty) > 0);
    return `<div class="pp-line ${l.item ? "" : "pp-line--open"}">
      <p class="pp-line__written" dir="auto">${esc(l.written)}</p>
      <button class="pp-line__item" data-pick="${i}">
        ${photo}
        <span class="pp-line__name">${esc(l.item ? l.name : t("pp_pick_item"))}</span>
      </button>
      <div class="pp-qty ${bad ? "pp-qty--doubt" : ""}">
        <button class="pp-qty__btn" data-step="-1" data-i="${i}" aria-label="-">${esc("−")}</button>
        <input class="pp-qty__n" inputmode="decimal" data-qty="${i}" value="${esc(l.qty)}" aria-label="${esc(t("pp_items"))}">
        <button class="pp-qty__btn" data-step="1" data-i="${i}" aria-label="+">${icon("plus")}</button>
      </div>
    </div>`;
  }

  function showCheck() {
    if (!draft) return go("paper");
    const ready = draft.supplier && draft.lines.length && draft.lines.every((l) => l.item && num(l.qty) > 0);
    const banner = draft.needsCheck
      ? `<div class="pp-banner">${icon("alert-triangle")}<span>${esc(t("pp_unclear"))}</span></div>`
      : "";
    screen(
      `${banner}
       ${thumb ? `<img class="pp-photo" src="${esc(thumb)}" alt="">` : ""}
       <button class="pp-supplier ${draft.supplier ? "" : "pp-supplier--open"}" data-go="paper-supplier">
         <span class="pp-label">${esc(t("pp_supplier"))}</span>
         <span class="pp-supplier__name">${esc(draft.supplier ? draft.supplier.supplier_name : t("pp_pick_supplier"))}</span>
       </button>
       <label class="pp-docno"><span class="pp-label">${esc(t("pp_number"))}</span>
         <input data-docno value="${esc(draft.docNo)}" dir="auto"></label>
       <div class="pp-lines">${draft.lines.map(lineHtml).join("")}</div>
       <button class="btn btn--quiet pp-again" data-go="paper">${icon("camera")}<span>${esc(t("pp_again"))}</span></button>`,
      {
        title: t("pp_checking"),
        back: "paper",
        footer: `<button class="btn btn--take-in" data-action="make" title="${esc(t("pp_choose_all"))}" ${ready ? "" : "disabled"}>${icon("check")}<span>${esc(t("pp_make"))}</span></button>`,
      }
    );
    const body = document.querySelector(".body");
    const footer = document.querySelector(".footer");
    const refresh = () => {
      const ok = draft.supplier && draft.lines.length && draft.lines.every((l) => l.item && num(l.qty) > 0);
      footer.querySelector("[data-action=make]").disabled = !ok;
    };
    body.addEventListener("click", (e) => {
      const pick = e.target.closest("[data-pick]");
      if (pick) { pickLine = Number(pick.dataset.pick); return go("paper-item"); }
      const step = e.target.closest("[data-step]");
      if (step) {
        const l = draft.lines[Number(step.dataset.i)];
        l.qty = String(Math.max(0, (num(l.qty) || 0) + Number(step.dataset.step)));
        l.doubt = false;
        vibrate?.();
        body.querySelector(`[data-qty="${step.dataset.i}"]`).value = l.qty;
        step.closest(".pp-qty").classList.remove("pp-qty--doubt");
        refresh();
      }
    });
    body.addEventListener("input", (e) => {
      if (e.target.matches("[data-qty]")) {
        const l = draft.lines[Number(e.target.dataset.qty)];
        l.qty = e.target.value;
        l.doubt = false;
        e.target.closest(".pp-qty").classList.remove("pp-qty--doubt");
        refresh();
      } else if (e.target.matches("[data-docno]")) draft.docNo = e.target.value;
    });
    footer.querySelector("[data-action=make]").addEventListener("click", make);
  }

  // ---------- pick an item or a supplier ----------

  async function showItemPicker() {
    if (!draft || pickLine < 0) return go("paper");
    const line = draft.lines[pickLine];
    screen(`<div class="pp-grid">${'<div class="skeleton skeleton--tile"></div>'.repeat(4)}</div>`, {
      title: t("pp_pick_item"),
      back: "paper-check",
    });
    let found = [];
    // Try the whole written name, then its first word: handwriting is often only close.
    for (const q of [line.written, line.written.split(/\s+/)[0]]) {
      found = await api(PAPER + "find_items", { text: q }).catch(() => []);
      if (found.length) break;
    }
    const body = document.querySelector(".body");
    if (!found.length) { body.innerHTML = empty("box", t("pp_none")); return; }
    body.innerHTML = `<div class="pp-grid">${found
      .map(
        (i, k) => `<button class="pp-card" data-k="${k}">
          ${i.image ? `<img class="pp-card__photo" src="${esc(i.image)}" alt="" loading="lazy">` : `<div class="pp-card__photo pp-card__photo--none">${icon("box")}</div>`}
          <span class="pp-card__name">${esc(i.item_name || i.name)}</span></button>`
      )
      .join("")}</div>`;
    body.addEventListener("click", (e) => {
      const b = e.target.closest("[data-k]");
      if (!b) return;
      const i = found[Number(b.dataset.k)];
      Object.assign(line, { item: i.name, name: i.item_name || i.name, photo: i.image || "" });
      go("paper-check");
    });
  }

  async function showSupplierPicker() {
    if (!draft) return go("paper");
    screen(`<div class="skeleton skeleton--tile"></div>`, { title: t("pp_pick_supplier"), back: "paper-check" });
    const found = await api(PAPER + "find_suppliers", { text: draft.supplierText }).catch(() => []);
    const list = found.length ? found : await api(PAPER + "find_suppliers", { text: "" }).catch(() => []);
    const body = document.querySelector(".body");
    if (!list.length) { body.innerHTML = empty("box", t("pp_unavailable")); return; }
    body.innerHTML = `<div class="pp-list">${list
      .map((s, k) => `<button class="pp-pick" data-k="${k}">${esc(s.supplier_name)}</button>`)
      .join("")}</div>`;
    body.addEventListener("click", (e) => {
      const b = e.target.closest("[data-k]");
      if (!b) return;
      draft.supplier = list[Number(b.dataset.k)];
      go("paper-check");
    });
  }

  // ---------- save ----------

  async function make() {
    const btn = document.querySelector("[data-action=make]");
    btn.disabled = true;
    try {
      // Teach first: every word or number the person fixed makes the next reading better.
      for (const l of draft.lines) {
        if (l.written && l.name && l.written.toLowerCase() !== l.name.toLowerCase()) {
          await api(OCR + "teach", { read_as: l.written, correct_as: l.name, kind: "Name" }, { post: true, retries: 0 }).catch(() => {});
        }
        if (l.readQty && String(l.readQty) !== String(l.qty) && num(l.qty) > 0) {
          await api(OCR + "teach", { read_as: String(l.readQty), correct_as: String(l.qty), kind: "Number" }, { post: true, retries: 0 }).catch(() => {});
        }
      }
      await api(
        PAPER + "make_receipt_draft",
        {
          supplier: draft.supplier.name,
          bill_no: draft.docNo,
          lines: JSON.stringify(draft.lines.map((l) => ({ item: l.item, qty: num(l.qty), written: l.written }))),
        },
        { post: true, retries: 0 }
      );
    } catch (e) {
      btn.disabled = false;
      return e instanceof SignedOut ? go("who") : (toast(t("pp_failed"), "problem"), undefined);
    }
    draft = null;
    go("paper-done");
  }

  // Teach the reader at any time: "it saw X, it really says Y". Saved at once, used on the next photo.
  function showTeach() {
    screen(
      `<label class="pp-docno"><span class="pp-label">${esc(t("pp_saw"))}</span><input data-saw dir="auto" autocomplete="off"></label>
       <label class="pp-docno"><span class="pp-label">${esc(t("pp_really"))}</span><input data-really dir="auto" autocomplete="off"></label>`,
      {
        title: t("pp_teach"),
        back: "paper",
        footer: `<button class="btn btn--take-in" data-action="save-lesson">${icon("check")}<span>${esc(t("pp_save"))}</span></button>`,
      }
    );
    document.querySelector("[data-action=save-lesson]").addEventListener("click", async () => {
      const saw = document.querySelector("[data-saw]").value.trim();
      const really = document.querySelector("[data-really]").value.trim();
      if (!saw || !really || saw === really) return;
      try {
        await api(OCR + "teach", { read_as: saw, correct_as: really, kind: /^[\d.,]+$/.test(really) ? "Number" : "Word" }, { post: true, retries: 0 });
      } catch (e) {
        return e instanceof SignedOut ? go("who") : toast(t("pp_failed"), "problem");
      }
      toast(t("pp_taught"));
      go("paper");
    });
  }

  function showDone() {
    screen(`<div class="pp-start"><div class="pp-start__art pp-start__art--ok">${icon("circle-check")}</div><p class="pp-start__text">${esc(t("pp_saved"))}</p></div>`, {
      title: t("pp_done"),
      footer: `<button class="btn btn--take-in" data-go="home">${icon("home")}<span>${esc(t("pp_done"))}</span></button>`,
    });
    vibrate?.();
  }
}

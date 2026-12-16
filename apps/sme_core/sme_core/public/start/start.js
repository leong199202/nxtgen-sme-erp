// The owner's first-run setup guide at /start. Plain JavaScript, no build step.
// One question per screen; the big button is at the bottom.

const ASSETS = "/assets/sme_core/start";
const API = "/api/method/sme_core.start.api.";
const app = document.getElementById("app");
const csrf = document.querySelector('meta[name="csrf-token"]').content;
// No green, blue, orange or red here: those colours already mean something on the floor (DESIGN.md).
const COLORS = ["#14212b", "#7a2e6e", "#157480", "#4a4a4a", "#5b3a1e", "#3b3b98", "#6b2d3c", "#0f5c63"];
const STEPS = ["name", "colour", "lang", "industry", "modules"];

const state = { step: 0, data: null, words: {}, saving: false, error: "" };

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const t = (key, vars = {}) =>
  (state.words[key] ?? state.fallback[key] ?? key).replace(/\{(\w+)\}/g, (_, k) => vars[k] ?? "");

async function call(name, args = {}, post = false) {
  const url = API + name + (post ? "" : "?" + new URLSearchParams(args));
  const r = await fetch(url, {
    method: post ? "POST" : "GET",
    headers: post ? { "Content-Type": "application/json", "X-Frappe-CSRF-Token": csrf } : {},
    body: post ? JSON.stringify(args) : undefined,
    credentials: "same-origin",
  });
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(serverMessage(body) || "failed");
  return body.message;
}

function serverMessage(body) {
  try {
    return JSON.parse(body._server_messages)
      .map((m) => JSON.parse(m).message)
      .join(" ")
      .replace(/<[^>]*>/g, "");
  } catch {
    return "";
  }
}

async function loadWords(code) {
  const get = (c) => fetch(`${ASSETS}/i18n/${c}.json`).then((r) => (r.ok ? r.json() : {})).catch(() => ({}));
  state.fallback = await get("en");
  state.words = code === "en" ? state.fallback : await get(code);
  document.documentElement.lang = code;
}

function paint() {
  const d = state.data;
  document.documentElement.style.setProperty("--brand", d.brand_color);
  document.title = d.business_name || t("name_title");
  if (state.step >= STEPS.length) return paintDone();
  const name = STEPS[state.step];
  const last = state.step === STEPS.length - 1;
  const body = { name: bodyName, colour: bodyColour, lang: bodyLang, industry: bodyIndustry, modules: bodyModules }[name]();
  app.innerHTML = `
    <header class="topbar"><h1>${esc(t("step", { n: state.step + 1, total: STEPS.length }))}</h1></header>
    <section class="body screen-enter"><div class="step">${body}
      ${state.error ? `<div class="notice notice--problem"><span>${esc(state.error)}</span></div>` : ""}
    </div></section>
    <footer class="footer footer--row">
      ${state.step ? `<button class="btn btn--quiet" data-act="back">${esc(t("back"))}</button>` : ""}
      <button class="btn" data-act="next" ${state.saving ? "disabled" : ""}>${esc(state.saving ? t("saving") : t(last ? "finish" : "next"))}</button>
    </footer>`;
  wire(name);
}

const heading = (title, help) => `<h2>${esc(t(title))}</h2><p>${esc(t(help))}</p>`;

function bodyName() {
  const d = state.data;
  return `${heading("name_title", "name_help")}
    <div class="field"><label for="biz">${esc(t("name_label"))}</label>
      <input id="biz" type="text" maxlength="60" autocomplete="organization" value="${esc(d.business_name)}"></div>
    <div class="field"><label>${esc(t("logo_label"))}</label>
      <div class="logo-pick">${d.logo ? `<img src="${esc(d.logo)}" alt="">` : ""}
        <button class="btn btn--quiet" data-act="logo" type="button">${esc(t("logo_pick"))}</button>
        <input id="logofile" type="file" accept="image/png,image/jpeg,image/svg+xml,image/webp" hidden></div></div>`;
}

function bodyColour() {
  const d = state.data;
  return `${heading("colour_title", "colour_help")}
    <div class="swatches">${COLORS.map(
      (c) => `<button class="swatch" data-colour="${c}" aria-pressed="${c === d.brand_color}" aria-label="${c}"></button>`
    ).join("")}</div>
    <div class="preview">${d.logo ? `<img src="${esc(d.logo)}" alt="">` : ""}<b>${esc(d.business_name)}</b></div>`;
}

function bodyLang() {
  const d = state.data;
  return `${heading("lang_title", "lang_help")}
    <div class="lang-grid">${d.languages
      .map(
        (l) => `<button class="lang" data-lang="${l.code}" aria-pressed="${l.code === d.language}" lang="${l.code}">
          <span class="lang__native">${esc(l.name)}</span></button>`
      )
      .join("")}</div>`;
}

function bodyIndustry() {
  const d = state.data;
  const list = d.industries || [];
  if (d.industry_done) return `${heading("industry_title", "industry_help")}<p>${esc(t("industry_already"))}</p>`;
  return `${heading("industry_title", "industry_help")}
    ${d.company ? "" : `<div class="notice"><span>${esc(t("industry_no_company"))}</span></div>`}
    <div class="mods">${list
      .map(
        (i) => `<button class="mod" data-industry="${esc(i.key)}" aria-pressed="${i.key === d.industry}">
          <b>${esc(i.title)}</b><small>${esc(i.summary)}</small>
          <span class="mod__state">${esc(t(i.key === d.industry ? "picked" : "pick"))}</span></button>`
      )
      .join("")}</div>
    <p class="hint">${esc(t("industry_skip"))}</p>`;
}

function bodyModules() {
  const mods = state.data.modules;
  return `${heading("modules_title", "modules_help")}
    ${
      mods.length
        ? `<div class="mods">${mods
            .map(
              (m) => `<button class="mod" data-mod="${esc(m.key)}" aria-pressed="${!!m.enabled}">
                <b>${esc(m.title)}</b><small>${esc(m.description)}</small>
                <span class="mod__state">${esc(t(m.enabled ? "on" : "off"))}</span></button>`
            )
            .join("")}</div>`
        : `<p>${esc(t("modules_none"))}</p>`
    }`;
}

function paintDone() {
  app.innerHTML = `
    <header class="topbar"><h1>${esc(state.data.business_name)}</h1></header>
    <section class="body screen-enter"><div class="done">
      <svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M5 12l5 5L20 7"/></svg>
      <h2>${esc(t("done_title"))}</h2><p>${esc(t("done_help"))}</p></div></section>
    <footer class="footer"><a class="btn" href="/app/sme-settings">${esc(t("open_settings"))}</a></footer>`;
}

function wire(name) {
  const d = state.data;
  app.querySelector('[data-act="back"]')?.addEventListener("click", () => { state.error = ""; state.step--; paint(); });
  app.querySelector('[data-act="next"]').addEventListener("click", next);
  if (name === "name") {
    app.querySelector("#biz").addEventListener("input", (e) => (d.business_name = e.target.value));
    const file = app.querySelector("#logofile");
    app.querySelector('[data-act="logo"]').addEventListener("click", () => file.click());
    file.addEventListener("change", () => file.files[0] && uploadLogo(file.files[0]));
  }
  // Colours are set from code: the page's security rules forbid style="..." in the markup.
  app.querySelectorAll("[data-colour]").forEach((b) => {
    b.style.background = b.dataset.colour;
    b.addEventListener("click", () => { d.brand_color = b.dataset.colour; paint(); });
  });
  app.querySelectorAll("[data-lang]").forEach((b) =>
    b.addEventListener("click", async () => { d.language = b.dataset.lang; await loadWords(d.language); paint(); })
  );
  app.querySelectorAll("[data-industry]").forEach((b) =>
    b.addEventListener("click", () => {
      d.industry = d.industry === b.dataset.industry ? "" : b.dataset.industry;
      paint();
    })
  );
  app.querySelectorAll("[data-mod]").forEach((b) =>
    b.addEventListener("click", () => {
      const m = d.modules.find((x) => x.key === b.dataset.mod);
      m.enabled = m.enabled ? 0 : 1;
      paint();
    })
  );
}

async function uploadLogo(file) {
  const form = new FormData();
  form.append("file", file, file.name);
  form.append("doctype", "SME Settings");
  form.append("docname", "SME Settings");
  form.append("fieldname", "logo");
  form.append("is_private", "0");
  try {
    const r = await fetch("/api/method/upload_file", { method: "POST", headers: { "X-Frappe-CSRF-Token": csrf }, body: form, credentials: "same-origin" });
    const body = await r.json();
    if (!r.ok) throw new Error();
    state.data.logo = body.message.file_url;
    state.error = "";
  } catch {
    state.error = t("failed");
  }
  paint();
}

async function next() {
  const d = state.data;
  state.error = "";
  if (STEPS[state.step] === "name" && !d.business_name.trim()) {
    state.error = t("need_name");
    return paint();
  }
  if (state.step < STEPS.length - 1) { state.step++; return paint(); }
  state.saving = true;
  paint();
  try {
    const modules = Object.fromEntries(d.modules.map((m) => [m.key, m.enabled ? 1 : 0]));
    await call("save", { business_name: d.business_name, brand_color: d.brand_color, language: d.language, modules: JSON.stringify(modules), industry: d.company ? d.industry || "" : "" }, true);
    state.step = STEPS.length;
  } catch (e) {
    state.error = e.message && e.message !== "failed" ? e.message : t("failed");
  }
  state.saving = false;
  paint();
}

async function boot() {
  try {
    state.data = await call("status");
  } catch {
    app.innerHTML = '<p class="body">Please sign in as the owner to set up.</p>';
    return;
  }
  await loadWords(state.data.language || "en");
  paint();
}

boot();

// Owner planning screen. Plain ES module, no build step, so an owner's AI agent can change it directly.
// Tabs: To order, Can make, Materials. Every visible word comes from i18n/<lang>.json.

const ASSETS = "/assets/sme_planning/plan";
const API = "/api/method/sme_planning.api.";
const LANGS = [
  ["en", "EN"], ["ms", "BM"], ["zh", "中文"], ["my", "မြန်"], ["ne", "नेपा"], ["bn", "বাং"],
];

const state = { lang: localStorage.getItem("sme.floor.lang") || "en", words: {}, fallback: {}, data: null, tab: "order", csrf: null, sheet: null };
const app = document.getElementById("app");

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const icon = (name) => `<svg class="icon" aria-hidden="true"><use href="#i-${name}"></use></svg>`;
const locale = () => ({ my: "my-MM", ne: "ne-NP", bn: "bn-BD", ms: "ms-MY", zh: "zh-CN" })[state.lang] || "en-MY";
const fmt = (n, max = 1) => new Intl.NumberFormat(locale(), { maximumFractionDigits: max }).format(n);
const fmtDate = (iso) => new Intl.DateTimeFormat(locale(), { weekday: "short", day: "numeric", month: "short" }).format(new Date(iso + "T00:00:00"));

function t(key, vars = {}) {
  const text = state.words[key] ?? state.fallback[key] ?? key;
  return text.replace(/\{(\w+)\}/g, (_, k) => vars[k] ?? "");
}

async function loadWords() {
  const get = (l) => fetch(`${ASSETS}/i18n/${l}.json`).then((r) => r.json()).catch(() => ({}));
  state.fallback = await get("en");
  state.words = state.lang === "en" ? state.fallback : await get(state.lang);
  document.documentElement.lang = state.lang;
}

async function call(method, body) {
  const opts = body
    ? { method: "POST", headers: { "Content-Type": "application/json", "X-Frappe-CSRF-Token": state.csrf || "" }, body: JSON.stringify(body) }
    : { headers: { Accept: "application/json" } };
  const res = await fetch(API + method, opts);
  if (res.status === 401 || res.status === 403) {
    if (res.status === 401) location.href = "/login?redirect-to=/plan";
  }
  if (!res.ok) throw new Error(String(res.status));
  return (await res.json()).message;
}

let toastTimer;
function toast(html, bad = false) {
  document.querySelector(".toast")?.remove();
  const el = document.createElement("div");
  el.className = "toast" + (bad ? " bad" : "");
  el.setAttribute("role", "status");
  el.innerHTML = html;
  document.body.append(el);
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.remove(), 7000);
}

// ---------- small pieces ----------

function photo(src, name) {
  return src ? `<img class="photo" src="${esc(src)}" alt="" loading="lazy">` : `<div class="photo" aria-hidden="true">${esc((name || "?").charAt(0).toUpperCase())}</div>`;
}

function bar(days, max, status) {
  const w = max ? Math.max(Math.min(days / max, 1), 0.02) * 100 : 0;
  return `<svg class="bar" viewBox="0 0 100 14" preserveAspectRatio="none" role="img" aria-label="${esc(fmt(days))} ${esc(t("days_unit"))}">
    <rect class="track" width="100" height="14" rx="7"/><rect class="fill ${status}" width="${w.toFixed(1)}" height="14" rx="7"/></svg>`;
}

function orderBadge(m) {
  const d = m.days_to_order;
  if (m.status === "today") return `<span class="badge today">${icon("alert-triangle")}${esc(t("order_today"))}</span>`;
  if (m.status === "late") return `<span class="badge late">${icon("alert-triangle")}${esc(d === -1 ? t("order_late_1") : t("order_late", { n: Math.abs(d) }))}</span>`;
  if (m.status === "soon") return `<span class="badge soon">${icon("refresh")}${esc(t("order_soon", { date: fmtDate(m.order_by) }))}</span>`;
  if (m.status === "unused") return `<span class="badge unused">${esc(t("mat_status_unused"))}</span>`;
  return `<span class="badge ok">${icon("circle-check")}${esc(t("order_ok"))}</span>`;
}

// ---------- tabs ----------

function orderTab() {
  const list = state.data.to_order;
  if (!list.length) {
    return `<div class="empty">${icon("circle-check")}<p class="lead ok">${esc(t("order_none"))}</p></div>`;
  }
  const worst = list.some((m) => m.status === "late" || m.status === "today");
  const tiles = list.map((m) => `
    <button class="tile ${m.status}" data-material="${esc(m.item_code)}">
      <div class="row">${photo(m.image, m.name)}
        <div class="grow"><div class="name">${esc(m.name)}</div>${orderBadge(m)}</div></div>
      <div class="big num">${esc(t("order_qty"))} ${fmt(m.order_qty, 2)}<span class="unit">${esc(m.uom)}</span></div>
      ${bar(m.days_left, m.lead_time_days + 10, m.status)}
      <dl class="facts">
        <div><dt>${esc(t("days_left"))}</dt><dd class="num">${fmt(m.days_left)} ${esc(t("days_unit"))}</dd></div>
        <div><dt>${esc(t("supplier_needs"))}</dt><dd class="num">${fmt(m.lead_time_days, 0)} ${esc(t("days_short"))}</dd></div>
      </dl>
    </button>`).join("");
  return `<p class="lead ${worst ? "bad" : ""}">${esc(t("order_some", { n: list.length }))}</p><div class="stack">${tiles}</div>
    <div class="cta"><button class="btn primary" data-act="ask-list">${icon("package")}${esc(t("make_list"))}</button></div>`;
}

function makeTab() {
  const ps = state.data.products;
  if (!ps.length) return `<div class="empty">${icon("box")}<p>${esc(t("no_products"))}</p></div>`;
  return `<div class="stack">${ps.map((p) => `
    <button class="tile" data-product="${esc(p.item_code)}">
      <div class="row">${photo(p.image, p.name)}<div class="grow"><div class="name">${esc(p.name)}</div>
        <div class="sub">${p.has_recipe ? esc(t("limited_by", { name: p.limit_name || "" })) : esc(t("no_recipe"))}</div></div></div>
      <div><span class="sub">${esc(t("can_make"))}</span>
        <div class="big num">${fmt(p.can_make, 0)}<span class="unit">${esc(p.uom || t("units"))}</span></div>
        ${p.days_of_work != null ? `<div class="sub">${esc(t("work_days", { n: fmt(p.days_of_work) }))}</div>` : ""}</div>
    </button>`).join("")}</div>`;
}

function stockTab() {
  const ms = state.data.materials;
  return `<div class="stack">${ms.map((m) => `
    <button class="tile ${m.status}" data-material="${esc(m.item_code)}">
      <div class="row">${photo(m.image, m.name)}<div class="grow"><div class="name">${esc(m.name)}</div>${orderBadge(m)}</div></div>
      ${m.days_left != null ? bar(m.days_left, Math.max(m.lead_time_days + 10, m.days_left), m.status) : ""}
      <dl class="facts">
        <div><dt>${esc(t("stock_now"))}</dt><dd class="num">${fmt(m.stock, 2)} ${esc(m.uom)}</dd></div>
        <div><dt>${esc(t("days_left"))}</dt><dd class="num">${m.days_left != null ? `${fmt(m.days_left)} ${esc(t("days_unit"))}` : "-"}</dd></div>
      </dl>
    </button>`).join("")}</div>`;
}

// ---------- sheets ----------

function chart(history, perDay) {
  const max = Math.max(perDay, ...history.map((h) => h.made), 1);
  const w = 100 / history.length;
  const y = (v) => 100 - (v / max) * 96;
  const bars = history.map((h, i) => {
    const hh = (h.made / max) * 96;
    return `<rect class="made" x="${(i * w + w * 0.15).toFixed(2)}" y="${(100 - hh).toFixed(2)}" width="${(w * 0.7).toFixed(2)}" height="${hh.toFixed(2)}" rx="1"/>`;
  }).join("");
  const line = `<line class="axis" x1="0" x2="100" y1="${y(perDay).toFixed(2)}" y2="${y(perDay).toFixed(2)}" stroke-dasharray="3 2"/>`;
  return `<svg class="chart" viewBox="0 0 100 100" preserveAspectRatio="none" role="img" aria-label="${esc(t("planned_vs_made"))}">${bars}${line}</svg>`;
}

function openSheet(html) {
  closeSheet();
  const back = document.createElement("div");
  back.className = "sheet-back";
  back.innerHTML = `<div class="sheet" role="dialog" aria-modal="true">${html}</div>`;
  back.addEventListener("click", (e) => { if (e.target === back) closeSheet(); });
  document.body.append(back);
  state.sheet = back;
  back.querySelector("button, input")?.focus();
  return back.firstElementChild;
}
function closeSheet() { state.sheet?.remove(); state.sheet = null; }

function productSheet(code) {
  const p = state.data.products.find((x) => x.item_code === code);
  let units = p.units_per_day;
  const step = Math.max(1, Math.round(p.units_per_day / 20)) || 1;
  const sheet = openSheet(`
    <div class="row">${photo(p.image, p.name)}<div class="grow"><h2>${esc(p.name)}</h2>
      <div class="sub">${esc(t("expect_day"))}: <b class="num">${fmt(p.expected_per_day, 0)}</b> ${esc(p.uom || "")}</div></div></div>
    <div><div class="sub">${esc(t("daily_plan"))}</div>
      <div class="stepper"><button data-step="-1" aria-label="-">-</button><output class="num" id="units">${fmt(units, 0)}</output><button data-step="1" aria-label="+">+</button></div></div>
    <div><div class="sub">${esc(t("planned_vs_made"))}</div>${chart(p.history, p.units_per_day)}
      <div class="legend"><span><i class="l-plan"></i>${esc(t("legend_plan"))}</span><span><i class="l-made"></i>${esc(t("legend_made"))}</span></div>
      <div class="sub num">${esc(t("made_total", { made: fmt(p.made_14, 0), plan: fmt(p.planned_14, 0) }))}</div></div>
    ${p.learn_note ? `<div class="note"><b>${esc(t("learned"))}</b><br>${esc(p.learn_note)}</div>` : ""}
    ${p.materials.length ? `<div><div class="sub">${esc(t("materials_used"))}</div><ul class="mats">${p.materials.map((m) =>
      `<li><span>${esc(m.name)}</span><b class="num">${fmt(m.per_unit * m.usage_factor, 3)}</b></li>`).join("")}</ul></div>` : ""}
    <button class="btn primary" data-act="save">${esc(t("save"))}</button>
    <button class="btn quiet" data-act="close">${esc(t("close"))}</button>`);
  sheet.addEventListener("click", async (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    if (b.dataset.step) {
      units = Math.max(0, units + Number(b.dataset.step) * step);
      sheet.querySelector("#units").textContent = fmt(units, 0);
    } else if (b.dataset.act === "close") closeSheet();
    else if (b.dataset.act === "save") {
      b.disabled = true;
      try { await call("set_units_per_day", { item_code: code, units }); closeSheet(); toast(esc(t("saved"))); await refresh(); }
      catch { b.disabled = false; toast(esc(t("load_failed")), true); }
    }
  });
}

function materialSheet(code) {
  const m = state.data.materials.find((x) => x.item_code === code);
  let days = Math.round(m.lead_time_days);
  const sheet = openSheet(`
    <div class="row">${photo(m.image, m.name)}<div class="grow"><h2>${esc(m.name)}</h2>${orderBadge(m)}</div></div>
    <dl class="facts">
      <div><dt>${esc(t("stock_now"))}</dt><dd class="num">${fmt(m.stock, 2)} ${esc(m.uom)}</dd></div>
      <div><dt>${esc(t("on_order"))}</dt><dd class="num">${fmt(m.incoming, 2)} ${esc(m.uom)}</dd></div>
      <div><dt>${esc(t("use_day"))}</dt><dd class="num">${fmt(m.use_per_day, 2)} ${esc(m.uom)}</dd></div>
      <div><dt>${esc(t("run_out"))}</dt><dd>${m.runs_out_on ? esc(fmtDate(m.runs_out_on)) : "-"}</dd></div>
    </dl>
    <div><div class="sub">${esc(t("set_supplier"))}</div>
      <div class="stepper"><button data-step="-1" aria-label="-">-</button><output class="num" id="days">${fmt(days, 0)}</output><button data-step="1" aria-label="+">+</button></div>
      ${m.lead_time_set ? "" : `<div class="sub">${esc(t("supplier_unset", { n: fmt(m.lead_time_days, 0) }))}</div>`}</div>
    <button class="btn primary" data-act="save">${esc(t("save"))}</button>
    <button class="btn quiet" data-act="close">${esc(t("close"))}</button>`);
  sheet.addEventListener("click", async (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    if (b.dataset.step) { days = Math.min(365, Math.max(0, days + Number(b.dataset.step))); sheet.querySelector("#days").textContent = fmt(days, 0); }
    else if (b.dataset.act === "close") closeSheet();
    else if (b.dataset.act === "save") {
      b.disabled = true;
      try { await call("set_lead_time", { item_code: code, days }); closeSheet(); toast(esc(t("saved"))); await refresh(); }
      catch { b.disabled = false; toast(esc(t("load_failed")), true); }
    }
  });
}

function askListSheet() {
  const sheet = openSheet(`<h2>${esc(t("make_list_ask"))}</h2><p>${esc(t("make_list_help"))}</p>
    <ul class="mats">${state.data.to_order.filter((m) => m.order_qty > 0).map((m) =>
      `<li><span>${esc(m.name)}</span><b class="num">${fmt(m.order_qty, 2)} ${esc(m.uom)}</b></li>`).join("")}</ul>
    <button class="btn primary" data-act="yes">${esc(t("make_list_yes"))}</button>
    <button class="btn quiet" data-act="close">${esc(t("cancel"))}</button>`);
  sheet.addEventListener("click", async (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    if (b.dataset.act === "close") closeSheet();
    else if (b.dataset.act === "yes") {
      b.disabled = true;
      try {
        const r = await call("make_purchase_list", {});
        closeSheet();
        if (r.ok) toast(`${esc(t("list_done"))}: <a href="${esc(r.url)}">${esc(t("open"))}</a>`);
        else toast(esc(t("list_none")));
        await refresh();
      } catch { b.disabled = false; toast(esc(t("load_failed")), true); }
    }
  });
}

// ---------- page ----------

function render() {
  const d = state.data;
  const tabs = [["order", "package", "tab_order", d.to_order.length], ["make", "box", "tab_make", 0], ["stock", "stack-2", "tab_stock", 0]];
  const body = state.tab === "order" ? orderTab() : state.tab === "make" ? makeTab() : stockTab();
  app.innerHTML = `<main>
    <header class="top"><div><h1>${esc(t("title"))}</h1><div class="when">${esc(fmtDate(d.date))}</div></div>
      <div class="langs" role="group" aria-label="${esc(t("lang"))}">${LANGS.map(([c, l]) => `<button data-lang="${c}" aria-pressed="${c === state.lang}">${l}</button>`).join("")}</div></header>
    ${body}</main>
    <nav class="tabs">${tabs.map(([k, i, label, n]) => `<button data-tab="${k}" ${state.tab === k ? 'aria-current="page"' : ""}>${icon(i)}<span>${esc(t(label))}</span>${n ? `<span class="count">${n}</span>` : ""}</button>`).join("")}</nav>`;
}

app.addEventListener("click", async (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.tab) { state.tab = b.dataset.tab; render(); window.scrollTo(0, 0); }
  else if (b.dataset.lang) { state.lang = b.dataset.lang; localStorage.setItem("sme.floor.lang", state.lang); await loadWords(); render(); }
  else if (b.dataset.product) productSheet(b.dataset.product);
  else if (b.dataset.material) materialSheet(b.dataset.material);
  else if (b.dataset.act === "ask-list") askListSheet();
  else if (b.dataset.act === "retry") start();
});

async function refresh() {
  state.data = await call("plan");
  state.csrf = state.data.csrf_token;
  render();
}

async function start() {
  app.innerHTML = `<main><div class="stack"><div class="skeleton"></div><div class="skeleton"></div><div class="skeleton"></div></div></main>`;
  try {
    const sprite = await fetch("/assets/sme_core/floor/icons.svg").then((r) => r.text()).catch(() => "");
    document.getElementById("icons").innerHTML = sprite;
    await loadWords();
    await refresh();
  } catch {
    app.innerHTML = `<main><div class="errorbox">${icon("wifi-off")}<p>${esc(t("load_failed"))}</p><button class="btn primary" data-act="retry">${esc(t("retry"))}</button></div></main>`;
  }
}

start();

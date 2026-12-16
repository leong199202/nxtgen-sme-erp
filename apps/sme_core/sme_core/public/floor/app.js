// Floor app: picture-first screens for factory and store workers.
// Plain ES module, no build step, so an owner's AI agent can change it directly.
// Screens: language -> who are you -> PIN -> home -> find stock -> rack.
// Every visible word comes from i18n/<lang>.json; voice lines from voice/<lang>/<key>.mp3.
// Other apps add screens with the sme_floor_modules hook: see "modules" near the end.

const ASSETS = "/assets/sme_core/floor";
const API = "/api/method/sme_core.floor.api.";
const LANGS = [
  { code: "my", native: "မြန်မာ", latin: "Burmese" },
  { code: "ne", native: "नेपाली", latin: "Nepali" },
  { code: "bn", native: "বাংলা", latin: "Bengali" },
  { code: "ms", native: "Bahasa Melayu", latin: "Malay" },
  { code: "en", native: "English", latin: "English" },
  { code: "zh", native: "中文", latin: "Chinese" },
];
const STORAGE_ICON = { Frozen: "snowflake", Chilled: "temperature", Dry: "package" };

const state = {
  lang: localStorage.getItem("sme.floor.lang"),
  words: {},
  fallback: {},
  voices: null,
  csrf: null,
  me: null,
  workers: null,
  modules: [], // {key, script, i18n} from the server; loaded after sign-in
};

// Screens and home tiles that modules register (see registerModules).
const moduleRoutes = {};
const homeTiles = [];
const moduleWords = new Map(); // i18n folder -> loaded?

const app = document.getElementById("app");

// ---------- small helpers ----------

const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

const icon = (name, label) =>
  `<svg class="icon" ${label ? `role="img" aria-label="${esc(label)}"` : 'aria-hidden="true"'}><use href="#i-${name}"></use></svg>`;

function t(key, vars = {}) {
  const text = state.words[key] ?? state.fallback[key] ?? key;
  return text.replace(/\{(\w+)\}/g, (_, k) => vars[k] ?? "");
}

function initial(name) {
  return esc((name || "?").trim().charAt(0).toUpperCase());
}

function avatar(photo, name, cls = "avatar") {
  return photo
    ? `<img class="${cls}" src="${esc(photo)}" alt="" loading="lazy">`
    : `<div class="${cls} avatar--initial" aria-hidden="true">${initial(name)}</div>`;
}

function fmt(n) {
  return new Intl.NumberFormat(state.lang === "my" ? "my-MM" : state.lang || "en", { maximumFractionDigits: 2 }).format(n);
}

let toastTimer;
function toast(message, kind = "") {
  document.querySelector(".toast")?.remove();
  const el = document.createElement("div");
  el.className = `toast ${kind}`;
  el.setAttribute("role", "status");
  el.innerHTML = `${icon(kind === "problem" ? "alert-triangle" : "wifi-off")}<span>${esc(message)}</span>`;
  document.body.append(el);
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.remove(), 4000);
}

// Recorded voice lines, one short mp3 per key and language. Missing files are fine.
async function say(key) {
  try {
    if (!state.voices) {
      const r = await fetch(`${ASSETS}/voice/index.json`, { cache: "no-cache" });
      state.voices = r.ok ? await r.json() : {};
    }
    if (!state.voices[state.lang]?.includes(key)) return;
    const audio = new Audio(`${ASSETS}/voice/${state.lang}/${key}.mp3`);
    await audio.play();
  } catch {
    /* sound is a helper, never a blocker */
  }
}

function vibrate(pattern) {
  try { navigator.vibrate?.(pattern); } catch { /* not supported */ }
}

// ---------- server ----------

class SignedOut extends Error {}

async function api(method, params = {}, { post = false, retries = 2 } = {}) {
  const headers = { Accept: "application/json" };
  // Bare names are floor methods; dotted names ("my_app.floor.x") belong to a module.
  let url = method.includes(".") ? `/api/method/${method}` : API + method;
  const init = { method: post ? "POST" : "GET", headers, credentials: "same-origin" };
  if (post) {
    headers["Content-Type"] = "application/json";
    if (state.csrf) headers["X-Frappe-CSRF-Token"] = state.csrf;
    init.body = JSON.stringify(params);
  } else if (Object.keys(params).length) {
    url += "?" + new URLSearchParams(params);
  }
  for (let attempt = 0; ; attempt++) {
    let res;
    try {
      res = await fetch(url, init);
    } catch (err) {
      if (attempt < retries) {
        if (attempt === 0) toast(t("offline"));
        await new Promise((r) => setTimeout(r, 1500 * (attempt + 1)));
        continue;
      }
      throw err;
    }
    if (res.status === 401 || res.status === 403) throw new SignedOut();
    const body = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(body.exception || `HTTP ${res.status}`);
    return body.message;
  }
}

async function loadLanguage(code) {
  const get = async (c) => {
    const r = await fetch(`${ASSETS}/i18n/${c}.json`);
    return r.ok ? r.json() : {};
  };
  if (!Object.keys(state.fallback).length) state.fallback = await get("en");
  state.words = code === "en" ? state.fallback : await get(code);
  document.documentElement.lang = code;
  await loadModuleWords(code);
}

// Each module keeps its words in <its i18n folder>/<lang>.json; they join ours.
async function loadModuleWords(code) {
  for (const m of state.modules) {
    if (!m.i18n) continue;
    const get = async (c) => {
      const r = await fetch(`${m.i18n}/${c}.json`).catch(() => null);
      return r?.ok ? r.json() : {};
    };
    if (!moduleWords.has(m.i18n)) {
      Object.assign(state.fallback, await get("en"));
      moduleWords.set(m.i18n, true);
    }
    if (code !== "en") Object.assign(state.words, await get(code));
  }
}

async function setLanguage(code) {
  state.lang = code;
  localStorage.setItem("sme.floor.lang", code);
  await loadLanguage(code);
}

// ---------- screens ----------

function screen(html, { title = "", back = null, actions = "", footer = "" } = {}) {
  app.innerHTML = `
    <header class="topbar">
      ${back ? `<button class="icon-btn" data-go="${esc(back)}">${icon("arrow-left", t("back"))}</button>` : ""}
      <h1>${esc(title)}</h1>
      ${actions}
    </header>
    <section class="body screen-enter">${html}</section>
    <footer class="footer" ${footer ? "" : "hidden"}>${footer}</footer>`;
}

function showLanguage() {
  const html = `<div class="lang-grid">
    ${LANGS.map(
      (l) => `<button class="lang" data-lang="${l.code}" aria-pressed="${l.code === state.lang}" lang="${l.code}">
        <span class="lang__native">${esc(l.native)}</span>
        ${l.native !== l.latin ? `<span class="lang__latin" lang="en">${esc(l.latin)}</span>` : ""}
      </button>`
    ).join("")}
  </div>`;
  screen(html, {
    title: state.lang ? t("choose_language") : "Language / Bahasa / 语言",
    back: state.lang ? (state.me ? "home" : "who") : null,
  });
  app.querySelectorAll("[data-lang]").forEach((b) =>
    b.addEventListener("click", async () => {
      await setLanguage(b.dataset.lang);
      go(state.me ? "home" : "who");
    })
  );
}

async function showWho() {
  screen(`<div class="people">${'<div class="skeleton skeleton--tile"></div>'.repeat(4)}</div>`, {
    title: t("who_are_you"),
    actions: `<button class="icon-btn" data-go="lang">${icon("language", t("change_language"))}</button>`,
  });
  say("who_are_you");
  try {
    state.workers = await api("workers");
  } catch {
    return showError("who");
  }
  const body = app.querySelector(".body");
  if (!state.workers.length) {
    body.innerHTML = empty("user", t("no_workers"));
    return;
  }
  body.innerHTML = `<div class="people">
    ${state.workers
      .map(
        (w) => `<button class="person" data-worker="${esc(w.id)}">
          ${avatar(w.photo, w.name, "person__photo")}
          <span class="person__name">${esc(w.name)}</span>
        </button>`
      )
      .join("")}
  </div>`;
  body.querySelectorAll("[data-worker]").forEach((b) => b.addEventListener("click", () => go(`pin/${b.dataset.worker}`)));
}

function showPin(workerId) {
  const worker = state.workers?.find((w) => w.id === workerId);
  if (!worker) return go("who");
  let pin = "";
  let busy = false;
  const keys = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "", "0", "del"];
  screen(
    `<div class="pin-head">
      ${avatar(worker.photo, worker.name)}
      <div class="person__name">${esc(worker.name)}</div>
    </div>
    <div class="pin-dots" aria-label="${esc(t("enter_pin"))}">${"<span></span>".repeat(4)}</div>
    <div class="pin-msg" aria-live="assertive"></div>`,
    {
      title: t("enter_pin"),
      back: "who",
      footer: `<div class="keypad">
        ${keys
          .map((k) =>
            k === "del"
              ? `<button class="key key--icon" data-key="del">${icon("backspace", t("back"))}</button>`
              : k
                ? `<button class="key" data-key="${k}">${k}</button>`
                : `<span class="key key--blank"></span>`
          )
          .join("")}
      </div>`,
    }
  );
  say("enter_pin");
  const dots = app.querySelector(".pin-dots");
  const msg = app.querySelector(".pin-msg");
  const paint = () => dots.querySelectorAll("span").forEach((d, i) => d.classList.toggle("on", i < pin.length));

  async function submit() {
    busy = true;
    try {
      const r = await api("sign_in", { worker: workerId, pin }, { post: true, retries: 0 });
      if (r.ok) {
        if (r.language && !localStorage.getItem("sme.floor.lang")) await setLanguage(r.language);
        await loadMe();
        vibrate(40);
        return go("home");
      }
      vibrate([80, 60, 80]);
      dots.classList.remove("bad");
      void dots.offsetWidth;
      dots.classList.add("bad");
      const text =
        r.reason === "wrong_pin"
          ? `${t("wrong_pin")}. ${t("tries_left", { n: r.left })}`
          : r.reason === "locked"
            ? t("locked")
            : t("not_allowed");
      msg.innerHTML = `<div class="notice notice--problem">${icon("alert-triangle")}<span>${esc(text)}</span></div>`;
      say(r.reason === "wrong_pin" ? "wrong_pin" : r.reason === "locked" ? "locked" : "not_allowed");
    } catch {
      toast(t("offline"), "problem");
    } finally {
      pin = "";
      busy = false;
      paint();
    }
  }

  app.querySelectorAll("[data-key]").forEach((b) =>
    b.addEventListener("click", () => {
      if (busy) return;
      const k = b.dataset.key;
      if (k === "del") pin = pin.slice(0, -1);
      else if (pin.length < 4) pin += k;
      msg.innerHTML = "";
      paint();
      if (pin.length === 4) submit();
    })
  );
}

function showHome() {
  const me = state.me;
  screen(
    `${brandBlock()}<div class="hello">
      ${avatar(me.photo, me.name)}
      <div><div class="lang__latin">${esc(t("hello"))}</div><div class="hello__name">${esc(me.name)}</div></div>
    </div>
    <div class="jobs">
      <button class="job job--move" data-go="find">
        <span class="job__icon">${icon("search")}</span>
        <span class="job__label">${esc(t("find_stock"))}</span>
      </button>
      ${homeTiles
        .map(
          (tile) => `<button class="job job--${esc(tile.kind || "move")}" data-go="${esc(tile.route)}" data-tile="${esc(tile.route)}">
          <span class="job__icon">${icon(tile.icon)}</span>
          <span class="job__label">${esc(t(tile.label))}</span>
          <span class="job__badge" hidden></span>
        </button>`
        )
        .join("")}
    </div>`,
    {
      title: "",
      actions: `<button class="icon-btn" data-go="lang">${icon("language", t("change_language"))}</button>
        <button class="icon-btn" data-action="signout">${icon("logout", t("sign_out"))}</button>`,
    }
  );
  // Badges (for example "3 machines need care") fill in after the screen shows.
  homeTiles.forEach(async (tile) => {
    if (!tile.badge) return;
    try {
      const n = await tile.badge();
      const el = app.querySelector(`[data-tile="${CSS.escape(tile.route)}"] .job__badge`);
      if (el && n) {
        el.textContent = fmt(n);
        el.hidden = false;
      }
    } catch {
      /* a badge is a helper, never a blocker */
    }
  });
}

async function showFind() {
  const canScan = !!navigator.mediaDevices?.getUserMedia;
  screen(`<div class="rack-grid">${'<div class="skeleton skeleton--plate"></div>'.repeat(8)}</div>`, {
    title: t("find_stock"),
    back: "home",
    footer: canScan ? `<button class="btn" data-action="scan">${icon("qrcode")}<span>${esc(t("scan_rack"))}</span></button>` : "",
  });
  say("find_stock");
  let racks;
  try {
    racks = await api("racks");
  } catch (e) {
    return e instanceof SignedOut ? go("who") : showError("find");
  }
  const body = app.querySelector(".body");
  if (!racks.length) {
    body.innerHTML = empty("building-warehouse", t("no_racks"));
    return;
  }
  const rooms = new Map();
  racks.forEach((r) => {
    const key = r.room || "";
    if (!rooms.has(key)) rooms.set(key, []);
    rooms.get(key).push(r);
  });
  body.innerHTML = `<p class="room">${esc(t("pick_rack"))}</p>
    ${[...rooms.entries()]
      .map(
        ([room, list]) => `<h2 class="room">${esc(room)}</h2>
        <div class="rack-grid">
          ${list.map((r) => `<button class="plate" data-go="rack/${encodeURIComponent(r.code)}">${esc(r.code)}</button>`).join("")}
        </div>`
      )
      .join("")}`;
}

async function showRack(code) {
  screen(`<div class="stock">${'<div class="skeleton skeleton--row"></div>'.repeat(3)}</div>`, {
    title: t("find_stock"),
    back: "find",
    footer: navigator.mediaDevices?.getUserMedia
      ? `<button class="btn" data-action="scan">${icon("qrcode")}<span>${esc(t("scan_again"))}</span></button>`
      : "",
  });
  let r;
  try {
    r = await api("rack_stock", { code });
  } catch (e) {
    return e instanceof SignedOut ? go("who") : showError(`rack/${code}`);
  }
  const body = app.querySelector(".body");
  if (!r.found) {
    vibrate([80, 60, 80]);
    say("rack_not_found");
    body.innerHTML = `<div class="notice notice--problem">${icon("alert-triangle")}<span>${esc(t("rack_not_found"))}: ${esc(r.code)}</span></div>`;
    return;
  }
  vibrate(40);
  const head = `<div class="rack-head">
      <div class="plate" aria-hidden="true">${esc(r.code)}</div>
      <div>
        <div class="rack-head__room">${esc(r.room)}</div>
        <div class="rack-head__count">${esc(r.items.length ? t("items_here", { n: r.items.length }) : "")}</div>
      </div>
    </div>`;
  if (!r.items.length) {
    say("rack_empty");
    body.innerHTML = head + empty("box", t("rack_empty"));
    return;
  }
  body.innerHTML =
    head +
    `<ul class="stock">
      ${r.items.map(stockItem).join("")}
    </ul>`;
}

function stockItem(it) {
  const photo = it.image
    ? `<img class="stock-item__photo" src="${esc(it.image)}" alt="" loading="lazy">`
    : `<div class="stock-item__photo stock-item__photo--none">${icon(STORAGE_ICON[it.storage] || "package")}</div>`;
  const qty =
    it.cartons !== null && it.cartons !== undefined
      ? `${it.cartons ? `<span class="qty__n">${fmt(it.cartons)}</span><span class="qty__u">${esc(t("cartons"))}</span>` : ""}
         ${it.loose || !it.cartons ? `<span class="qty__n">${fmt(it.loose)}</span><span class="qty__u">${esc(t("packets"))}</span>` : ""}`
      : `<span class="qty__n">${fmt(it.qty)}</span><span class="qty__u">${esc(it.uom)}</span>`;
  const storage = it.storage
    ? `<span class="storage storage--${esc(it.storage)}">${icon(STORAGE_ICON[it.storage] || "package")}${esc(t(`storage_${it.storage}`))}</span>`
    : "";
  return `<li class="stock-item">
    ${photo}
    <div>
      <div class="stock-item__name">${esc(it.name)}</div>
      <div class="stock-item__code">${esc(it.item_code)}</div>
      <div class="qty">${qty}</div>
      ${storage}
    </div>
  </li>`;
}

function empty(iconName, text) {
  return `<div class="empty">${icon(iconName)}<p>${esc(text)}</p></div>`;
}

function showError(retryRoute) {
  const body = app.querySelector(".body");
  body.innerHTML = `${empty("wifi-off", t("offline"))}
    <button class="btn btn--quiet" data-go="${esc(retryRoute)}">${icon("refresh")}<span>${esc(t("try_again"))}</span></button>`;
}

// ---------- QR scanner ----------

let jsqrLoading;
function loadJsQR() {
  if (window.jsQR) return Promise.resolve(window.jsQR);
  jsqrLoading ??= new Promise((resolve, reject) => {
    const s = document.createElement("script");
    s.src = `${ASSETS}/vendor/jsQR.js`;
    s.onload = () => resolve(window.jsQR);
    s.onerror = reject;
    document.head.append(s);
  });
  return jsqrLoading;
}

async function scan() {
  const overlay = document.createElement("div");
  overlay.className = "scanner";
  overlay.innerHTML = `<video playsinline muted></video>
    <div class="scanner__frame" aria-hidden="true"></div>
    <div class="scanner__bar">
      <div class="notice">${icon("qrcode")}<span>${esc(t("point_camera"))}</span></div>
      <button class="btn btn--quiet" data-close>${icon("x")}<span>${esc(t("back"))}</span></button>
    </div>`;
  document.body.append(overlay);
  say("point_camera");
  const video = overlay.querySelector("video");
  let stream;
  let stopped = false;
  const stop = () => {
    stopped = true;
    stream?.getTracks().forEach((tr) => tr.stop());
    overlay.remove();
  };
  overlay.querySelector("[data-close]").addEventListener("click", stop);

  try {
    stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" }, audio: false });
  } catch {
    stop();
    toast(t("camera_blocked"), "problem");
    return;
  }
  video.srcObject = stream;
  await video.play().catch(() => {});

  let detect;
  if ("BarcodeDetector" in window) {
    const detector = new window.BarcodeDetector({ formats: ["qr_code"] });
    detect = async () => (await detector.detect(video))[0]?.rawValue;
  } else {
    const jsQR = await loadJsQR();
    const canvas = document.createElement("canvas");
    const ctx = canvas.getContext("2d", { willReadFrequently: true });
    detect = async () => {
      const w = video.videoWidth, h = video.videoHeight;
      if (!w) return null;
      const scale = Math.min(1, 640 / w);
      canvas.width = w * scale; canvas.height = h * scale;
      ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
      const img = ctx.getImageData(0, 0, canvas.width, canvas.height);
      return jsQR(img.data, img.width, img.height, { inversionAttempts: "dontInvert" })?.data;
    };
  }

  while (!stopped) {
    let value = null;
    try { value = await detect(); } catch { /* frame not ready */ }
    if (value) {
      stop();
      go(`rack/${encodeURIComponent(value.trim())}`);
      return;
    }
    await new Promise((r) => setTimeout(r, 200));
  }
}

// ---------- routing ----------

function go(route) {
  if (location.hash === `#/${route}`) render();
  else location.hash = `#/${route}`;
}

// Name, colour and logo of this business, and which modules are switched on.
// If the call fails the app still works with plain defaults.
async function loadBrand() {
  try {
    const c = await api("app_config", {}, { retries: 1 });
    state.brand = c;
    document.documentElement.style.setProperty("--brand", c.color);
    document.title = c.name;
  } catch {
    state.brand = null;
  }
}

// Screens from other modules call this so a switched-off module shows no tile.
export function moduleOn(key) {
  return !state.brand || !state.brand.modules || state.brand.modules.includes(key);
}

function brandBlock() {
  const b = state.brand;
  if (!b) return "";
  const logo = b.logo ? `<img class="brand__logo" src="${esc(b.logo)}" alt="">` : "";
  return `<div class="brand">${logo}<span class="brand__name">${esc(b.name)}</span></div>`;
}

async function loadMe() {
  try {
    const me = await api("me", {}, { retries: 0 });
    state.me = me;
    state.csrf = me.csrf_token;
    await registerModules(me.modules || []);
    return me;
  } catch {
    state.me = null;
    return null;
  }
}

async function render() {
  const route = location.hash.replace(/^#\/?/, "") || "home";
  const [name, arg] = [route.split("/")[0], decodeURIComponent(route.split("/").slice(1).join("/"))];
  if (!state.lang && name !== "lang") return go("lang");
  const open = ["lang", "who", "pin"];
  if (!open.includes(name) && !state.me) return go("who");
  if (name === "who" && state.me) return go("home");
  switch (name) {
    case "lang": return showLanguage();
    case "who": return showWho();
    case "pin": return showPin(arg);
    case "find": return showFind();
    case "rack": return showRack(arg);
    default:
      if (moduleRoutes[name]) return moduleRoutes[name](arg);
      return showHome();
  }
}

app.addEventListener("click", async (e) => {
  const target = e.target.closest("[data-go], [data-action]");
  if (!target) return;
  if (target.dataset.go) return go(target.dataset.go);
  if (target.dataset.action === "scan") return scan();
  if (target.dataset.action === "signout") {
    try { await api("sign_out", {}, { post: true, retries: 0 }); } catch { /* signed out anyway */ }
    state.me = null;
    state.csrf = null;
    go("who");
  }
});

// ---------- modules ----------
// A module is an ES module file that exports register(floor). With `floor` it can add
// routes (floor.route("machines", fn)) and a home tile (floor.tile({...})), and use the
// same helpers as these screens so it looks and behaves the same.

const floor = {
  t, esc, icon, api, screen, go, say, toast, vibrate, empty, showError, avatar, fmt, state,
  SignedOut,
  route(name, fn) { moduleRoutes[name] = fn; },
  tile({ route, icon: iconName, label, kind = "move", badge = null }) {
    if (!homeTiles.some((x) => x.route === route)) homeTiles.push({ route, icon: iconName, label, kind, badge });
  },
};

async function registerModules(list) {
  const fresh = list.filter((m) => !state.modules.some((x) => x.script === m.script));
  if (!fresh.length) return;
  state.modules.push(...fresh);
  await loadModuleWords(state.lang || "en");
  for (const m of fresh) {
    try {
      const mod = await import(m.script);
      await mod.register?.(floor);
    } catch (err) {
      console.error("Floor module failed to load", m.key, err);
    }
  }
}

async function boot() {
  const sprite = await fetch(`${ASSETS}/icons.svg`).then((r) => r.text()).catch(() => "");
  document.getElementById("icons").innerHTML = sprite;
  await loadLanguage(state.lang || "en");
  await Promise.all([loadMe(), loadBrand()]);
  window.addEventListener("hashchange", render);
  render();
  if ("serviceWorker" in navigator) navigator.serviceWorker.register("/floor/sw.js", { scope: "/floor" }).catch(() => {});
}

boot();

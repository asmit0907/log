// Shell: sign-in, hash routing and live refresh.
import { h, loading, toast } from "./dom.js";
import { api, session, isAdmin } from "./api.js";
import { onReview } from "./drawer.js";
import { toggleTheme, updateToggleButton } from "./theme.js";
import { startMatrixRain, runBootSequence, shakeForm, initCapsLockWarning } from "./login-fx.js";
import { initCollapsibleSidebar, initKeyboardShortcuts, initSoundToggle, sfx } from "./shell-fx.js";
import * as overview from "./views/overview.js";
import * as activity from "./views/activity.js";
import * as demo from "./views/demo.js";
import * as rules from "./views/rules.js";

const $ = (id) => document.getElementById(id);
const VIEWS = {
  overview: { label: "Overview", view: overview, live: true },
  activity: { label: "Activity", view: activity, live: true },
  demo:     { label: "Demo lab", view: demo, live: false },
  rules:    { label: "How scoring works", view: rules, live: false },
};
const REFRESH_MS = 3000;
let route      = "overview";
let lastJson   = "";
let newestId   = null;
let paused     = false;
let sequence   = 0;
let body       = null;
let stopRain   = null;  // cleanup fn for matrix canvas

// ── Idea 10: countdown progress bar ──────────────────────────────────────────
let countdownRaf = null;
let countdownStart = null;

function startCountdown() {
  const bar = $("refresh-bar");
  if (!bar || paused) return;
  cancelAnimationFrame(countdownRaf);
  countdownStart = performance.now();
  const tick = () => {
    const pct = Math.min(100, ((performance.now() - countdownStart) / REFRESH_MS) * 100);
    bar.style.setProperty("--pct", `${pct}%`);
    if (pct < 100) countdownRaf = requestAnimationFrame(tick);
    else bar.style.setProperty("--pct", "0%");
  };
  countdownRaf = requestAnimationFrame(tick);
}

// ── Idea 9: high-alert banner ─────────────────────────────────────────────────
let alertTimer = null;

function flashHighAlert(username, score) {
  sfx.alert();
  let alertBanner = $("high-alert");
  if (!alertBanner) {
    alertBanner = document.createElement("div");
    alertBanner.id = "high-alert";
    alertBanner.className = "high-alert";
    alertBanner.setAttribute("role", "alert");
    alertBanner.setAttribute("aria-live", "assertive");
    document.querySelector(".content")?.prepend(alertBanner);
  }
  alertBanner.textContent = `⚡ HIGH RISK EVENT — ${username}  score ${score}`;
  alertBanner.classList.remove("high-alert--hide");
  alertBanner.hidden = false;
  clearTimeout(alertTimer);
  alertTimer = setTimeout(() => {
    alertBanner.classList.add("high-alert--hide");
    setTimeout(() => { alertBanner.hidden = true; }, 400);
  }, 5000);
}

// ── Idea 5: nav badge helper ──────────────────────────────────────────────────
let lastHighCount = null;

function updateNavBadges(openHigh) {
  if (openHigh === lastHighCount) return;
  lastHighCount = openHigh;
  document.querySelectorAll("#nav a").forEach((a) => {
    if (!a.href.includes("overview")) return;
    let badge = a.querySelector(".nav-badge");
    if (openHigh > 0) {
      if (!badge) { badge = document.createElement("span"); badge.className = "nav-badge"; a.append(badge); }
      badge.textContent = openHigh > 99 ? "99+" : String(openHigh);
    } else {
      badge?.remove();
    }
  });
}

// ─────────────────────────────────────────────────────────────────────────────

function showLogin() {
  session.me = null;
  if ($("drawer").open) $("drawer").close();
  $("shell").hidden = true;
  $("login").hidden = false;
}
session.onExpired = showLogin;

async function refresh(force = false) {
  if (!session.me) return;
  const mine = ++sequence;
  const current = VIEWS[route];
  try {
    const data = await current.view.load();
    if (mine !== sequence || !session.me) return;
    $("banner").hidden = true;
    $("live-state").textContent = !current.live ? "" : paused ? "Updates paused" : "Updating every 3 seconds";

    // idea 5 — update nav badge from overview summary
    if (data.summary?.open_high !== undefined) updateNavBadges(data.summary.open_high);

    const json = JSON.stringify(data);
    if (!force && json === lastJson) return;
    lastJson = json;
    const items = [data.items, data.latest?.items, data.queue?.items].flat().filter(Boolean);
    const fresh = new Set(newestId === null ? [] : items.filter((i) => i.id > newestId).map((i) => i.id));

    // idea 9 — flash alert for genuinely new High events
    if (newestId !== null) {
      const newHighs = items.filter((i) => i.id > newestId && i.level === "High");
      if (newHighs.length) flashHighAlert(newHighs[0].username, newHighs[0].score);
    }

    if (items.length) newestId = Math.max(newestId ?? 0, ...items.map((i) => i.id));
    else newestId ??= 0;

    const focused = document.activeElement?.dataset?.id;
    body.replaceChildren(...current.view.render(data, { fresh, refresh: (f) => refresh(f) }).flat());
    if (focused) body.querySelector(`[data-id="${CSS.escape(focused)}"]`)?.focus();

    // restart countdown after a successful refresh
    startCountdown();
  } catch (error) {
    if (mine !== sequence || !session.me) return;
    $("banner").textContent = error.message;
    $("banner").hidden = false;
    $("live-state").textContent = "Not updating";
    lastJson = "";
  }
}

// Tab icons for mobile bottom nav (idea 15)
const TAB_ICONS = { overview: "⊕", activity: "☰", demo: "⚗", rules: "⁇" };

function navigate() {
  if (!session.me) return;
  const wanted  = location.hash.replace("#/", "");
  const allowed = Object.keys(VIEWS).filter((key) => key !== "demo" || session.me.demo_enabled);
  route = allowed.includes(wanted) ? wanted : "overview";
  lastJson = "";
  const navLinks = allowed.map((key) => h("a", { href: `#/${key}`, "aria-current": key === route && "page" },
    key === "activity" && !isAdmin() ? "My activity" : VIEWS[key].label));
  $("nav").replaceChildren(...navLinks);
  $("title").textContent = $("nav").querySelector("[aria-current]").textContent;
  document.title = `${$("title").textContent} | LoginGuardian`;
  $("pause").hidden = !VIEWS[route].live;
  body = h("div", { id: "view-body" }, loading());
  const controls = VIEWS[route].view.controls?.(() => refresh(true));
  $("main").replaceChildren(...[controls, body].filter(Boolean));

  // ── Idea 15: sync / create mobile bottom nav ─────────────────────────────
  let bottomNav = $("bottom-nav");
  if (!bottomNav) {
    bottomNav = document.createElement("nav");
    bottomNav.id = "bottom-nav";
    bottomNav.setAttribute("aria-label", "Mobile navigation");
    document.body.append(bottomNav);
  }
  bottomNav.replaceChildren(...allowed.map((key) => {
    const label = key === "activity" && !isAdmin() ? "Activity" : VIEWS[key].label;
    const a = document.createElement("a");
    a.href = `#/${key}`;
    if (key === route) a.setAttribute("aria-current", "page");
    const icon = document.createElement("span");
    icon.className = "tab-icon";
    icon.setAttribute("aria-hidden", "true");
    icon.textContent = TAB_ICONS[key] ?? "·";
    const text = document.createElement("span");
    text.textContent = label.split(" ")[0]; // keep short
    a.append(icon, text);
    return a;
  }));

  refresh(true);
}

async function start() {
  try {
    session.me = await api("/api/me");
  } catch {
    showLogin();
    return;
  }
  newestId = null;
  $("login").hidden = true;
  $("shell").hidden = false;
  $("who").textContent = `${session.me.username} (${session.me.role})`;

  // stop matrix rain if still running
  stopRain?.();
  stopRain = null;

  // init shell UX extras once shell is visible
  initCollapsibleSidebar();
  initSoundToggle();
  initKeyboardShortcuts(
    () => refresh(true),
    () => {
      paused = !paused;
      $("pause").setAttribute("aria-pressed", String(paused));
      $("pause").textContent = paused ? "Resume updates" : "Pause updates";
      refresh();
    }
  );

  navigate();
}

// ── Login form ────────────────────────────────────────────────────────────────
const loginPage = $("login");
const loginForm = $("login-form");

// Start matrix rain when login page shown
function showLoginWithRain() {
  if (!stopRain) stopRain = startMatrixRain(loginPage);
}

// Caps lock warning on password field
initCapsLockWarning(loginForm.querySelector("[name='password']"));

// Boot sequence: show login AFTER typing completes
runBootSequence(loginPage, () => {
  loginForm.hidden = false;
  showLoginWithRain();
});
// hide the form initially so boot sequence plays first
loginForm.hidden = true;

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const form   = event.target;
  const button = form.querySelector("button");
  button.disabled = true;
  try {
    await api("/api/login", { method: "POST", body: { username: form.username.value, password: form.password.value } });
    form.reset();
    $("login-error").textContent = "";
    sfx.action();
    await start();
  } catch (error) {
    $("login-error").textContent = error.message;
    shakeForm(loginForm);
    sfx.error();
  }
  button.disabled = false;
});

$("logout").addEventListener("click", async () => {
  try {
    await api("/api/logout", { method: "POST" });
    location.hash = "";
    showLogin();
    showLoginWithRain();
  } catch (error) {
    toast(error.message, "error");
  }
});

$("pause").addEventListener("click", () => {
  paused = !paused;
  $("pause").setAttribute("aria-pressed", String(paused));
  $("pause").textContent = paused ? "Resume updates" : "Pause updates";
  if (paused) cancelAnimationFrame(countdownRaf);
  else startCountdown();
  refresh();
});

$("theme-toggle").addEventListener("click", () => {
  const next = toggleTheme();
  updateToggleButton(next);
  sfx.action();
});

// Sync the button label with whatever theme was restored from localStorage.
updateToggleButton(document.documentElement.getAttribute("data-theme") || "dark");

window.addEventListener("hashchange", navigate);
onReview(() => refresh(true));
setInterval(() => { if (!paused && VIEWS[route].live && !$("drawer").open && !document.hidden) refresh(); }, REFRESH_MS);
start();

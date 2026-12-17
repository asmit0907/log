// Shell UX extras: collapsible sidebar, keyboard shortcut overlay, sound toggle.

// ── 7. COLLAPSIBLE SIDEBAR ────────────────────────────────────────────────────
export function initCollapsibleSidebar() {
  if (document.getElementById("sidebar-toggle")) return; // guard: only once
  const side  = document.querySelector(".side");
  const btn   = document.createElement("button");
  btn.id      = "sidebar-toggle";
  btn.setAttribute("aria-label", "Collapse sidebar");
  btn.setAttribute("title", "Toggle sidebar");
  btn.textContent = "◀";
  side.prepend(btn);

  const STORAGE_KEY = "lg-sidebar-collapsed";
  const apply = (collapsed) => {
    document.documentElement.classList.toggle("sidebar-collapsed", collapsed);
    btn.textContent = collapsed ? "▶" : "◀";
    btn.setAttribute("aria-label", collapsed ? "Expand sidebar" : "Collapse sidebar");
    try { localStorage.setItem(STORAGE_KEY, collapsed ? "1" : "0"); } catch {}
  };

  btn.addEventListener("click", () =>
    apply(!document.documentElement.classList.contains("sidebar-collapsed")));

  // restore persisted state
  try { if (localStorage.getItem(STORAGE_KEY) === "1") apply(true); } catch {}
}

// ── 8. KEYBOARD SHORTCUT OVERLAY (press ?) ───────────────────────────────────
const SHORTCUTS = [
  ["?",       "Open / close this help panel"],
  ["j / ↓",   "Move focus to next event row"],
  ["k / ↑",   "Move focus to previous event row"],
  ["Enter",   "Open selected event details"],
  ["Escape",  "Close details drawer / this panel"],
  ["r",       "Force refresh current view"],
  ["p",       "Pause / resume live updates"],
  ["1–4",     "Jump to Overview / Activity / Demo / Rules"],
];

export function initKeyboardShortcuts(navigate, togglePause) {
  if (document.getElementById("shortcuts-dlg")) return; // guard: only once
  // Create overlay dialog
  const dlg = document.createElement("dialog");
  dlg.id = "shortcuts-dlg";
  dlg.setAttribute("aria-label", "Keyboard shortcuts");

  const header = document.createElement("div");
  header.className = "shortcuts-header";
  const title = document.createElement("h2");
  title.textContent = "// KEYBOARD SHORTCUTS";
  const close = document.createElement("button");
  close.textContent = "✕";
  close.setAttribute("aria-label", "Close");
  close.addEventListener("click", () => dlg.close());
  header.append(title, close);

  const table = document.createElement("table");
  const tbody = document.createElement("tbody");
  for (const [key, desc] of SHORTCUTS) {
    const tr = document.createElement("tr");
    const kd = document.createElement("td");
    kd.className = "shortcuts-key";
    kd.textContent = key;
    const dd = document.createElement("td");
    dd.textContent = desc;
    tr.append(kd, dd);
    tbody.append(tr);
  }
  table.append(tbody);
  dlg.append(header, table);
  document.body.append(dlg);

  // keyboard handler
  document.addEventListener("keydown", (e) => {
    const tag  = document.activeElement?.tagName;
    const inInput = tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT";

    if (e.key === "?" && !inInput) {
      dlg.open ? dlg.close() : dlg.showModal();
      return;
    }
    if (e.key === "Escape" && dlg.open) { dlg.close(); return; }

    if (inInput || dlg.open) return;

    // row navigation
    if (e.key === "j" || e.key === "ArrowDown") {
      e.preventDefault();
      moveFocus(1); return;
    }
    if (e.key === "k" || e.key === "ArrowUp") {
      e.preventDefault();
      moveFocus(-1); return;
    }
    if (e.key === "r") { navigate?.(); return; }
    if (e.key === "p") { togglePause?.(); return; }
    if (e.key === "1") { location.hash = "#/overview"; return; }
    if (e.key === "2") { location.hash = "#/activity"; return; }
    if (e.key === "3") { location.hash = "#/demo";     return; }
    if (e.key === "4") { location.hash = "#/rules";    return; }
  });
}

function moveFocus(dir) {
  const rows = Array.from(document.querySelectorAll(".row"));
  if (!rows.length) return;
  const idx = rows.indexOf(document.activeElement);
  const next = idx === -1 ? (dir > 0 ? 0 : rows.length - 1) : Math.max(0, Math.min(rows.length - 1, idx + dir));
  rows[next]?.focus();
}

// ── 11. SOUND EFFECTS TOGGLE ──────────────────────────────────────────────────
const STORAGE_KEY = "lg-sound";

function isSoundOn() {
  try { return localStorage.getItem(STORAGE_KEY) !== "0"; } catch { return false; }
}

// Synthesise a tone with the Web Audio API — no external files needed, CSP-safe
function beep(freq = 880, dur = 0.08, vol = 0.12, type = "square") {
  if (!isSoundOn()) return;
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = type;
    osc.frequency.value = freq;
    gain.gain.setValueAtTime(vol, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + dur);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + dur);
    osc.addEventListener("ended", () => ctx.close());
  } catch {}
}

export const sfx = {
  action : () => beep(660, 0.07, 0.1, "sine"),
  alert  : () => { beep(440, 0.12, 0.15, "square"); setTimeout(() => beep(380, 0.1, 0.1, "square"), 130); },
  error  : () => beep(220, 0.18, 0.1, "sawtooth"),
};

export function initSoundToggle() {
  if (document.getElementById("sound-toggle")) return; // guard: only once
  const btn = document.createElement("button");
  btn.id = "sound-toggle";
  btn.setAttribute("title", "Toggle sound effects");

  const apply = (on) => {
    btn.textContent = on ? "🔊" : "🔇";
    btn.setAttribute("aria-label", on ? "Mute sound effects" : "Unmute sound effects");
    btn.setAttribute("aria-pressed", String(on));
    try { localStorage.setItem(STORAGE_KEY, on ? "1" : "0"); } catch {}
  };

  btn.addEventListener("click", () => {
    const next = !isSoundOn();
    apply(next);
    if (next) sfx.action();
  });

  // sounds off by default (don't surprise users)
  apply(isSoundOn());

  const account = document.querySelector(".account");
  account?.insertBefore(btn, account.firstChild);
}

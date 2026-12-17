// Theme toggle — dark (default) ↔ light. Persisted in localStorage.
// Applied to <html data-theme="dark|light"> before first paint to avoid flash.

const STORAGE_KEY = "lg-theme";
const DARK = "dark";
const LIGHT = "light";

function getStored() {
  try { return localStorage.getItem(STORAGE_KEY); } catch { return null; }
}

function setStored(theme) {
  try { localStorage.setItem(STORAGE_KEY, theme); } catch { /* private browsing */ }
}

export function initTheme() {
  // Apply saved preference immediately (called from <head> inline or early script).
  const saved = getStored();
  const theme = saved === LIGHT ? LIGHT : DARK;
  document.documentElement.setAttribute("data-theme", theme);
  return theme;
}

export function toggleTheme() {
  const current = document.documentElement.getAttribute("data-theme") === LIGHT ? LIGHT : DARK;
  const next = current === DARK ? LIGHT : DARK;
  document.documentElement.setAttribute("data-theme", next);
  setStored(next);
  updateToggleButton(next);
  return next;
}

export function updateToggleButton(theme) {
  const btn = document.getElementById("theme-toggle");
  if (!btn) return;
  if (theme === LIGHT) {
    btn.textContent = "◑ Dark mode";
    btn.setAttribute("aria-label", "Switch to dark mode");
    btn.setAttribute("aria-pressed", "false");
  } else {
    btn.textContent = "☀ Light mode";
    btn.setAttribute("aria-label", "Switch to light mode");
    btn.setAttribute("aria-pressed", "false");
  }
}

// Initialise on import — applies theme before any render.
const currentTheme = initTheme();
// Wire button once DOM is ready.
document.addEventListener("DOMContentLoaded", () => updateToggleButton(currentTheme));

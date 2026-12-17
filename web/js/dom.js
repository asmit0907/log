// DOM helpers. Server data only ever becomes text nodes or attributes, never HTML (CWE-79).
const SVG_NS = "http://www.w3.org/2000/svg";

function build(node, attrs, children) {
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value === false || value === undefined || value === null) continue;
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value === true ? "" : value);
  }
  node.append(...children.flat(Infinity).filter((c) => c !== null && c !== undefined && c !== false));
  return node;
}

export const h = (tag, attrs, ...children) => build(document.createElement(tag), attrs, children);
export const s = (tag, attrs, ...children) => build(document.createElementNS(SVG_NS, tag), attrs, children);

export const panel = (title, ...children) => h("section", { class: "panel" }, title && h("h2", {}, title), ...children);
export const empty = (text, action) => h("div", { class: "empty" }, h("p", {}, text), action);
export const loading = () => h("div", { "aria-label": "Loading" }, [1, 2, 3].map(() => h("div", { class: "skeleton" })));

let toastTimer;
/**
 * Show a toast notification. Built entirely with h() — safe DOM construction only.
 *
 * @param {string} message  — the message text
 * @param {"info"|"ok"|"warn"|"error"} type — controls the accent colour
 */
export function toast(message, type = "info") {
  const icons = { info: "ℹ", ok: "✓", warn: "⚠", error: "✕" };
  const node = document.getElementById("toast");
  node.className = `toast toast--${type}`;
  // replaceChildren keeps things safe — server data only ever becomes text nodes
  node.replaceChildren(
    h("span", { class: "toast-icon", "aria-hidden": "true" }, icons[type] ?? icons.info),
    h("span", {}, message)
  );
  node.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { node.hidden = true; }, 4000);
}

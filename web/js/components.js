// Shared pieces: severity label, signal meter, event rows, sparkline.
import { h, s, empty } from "./dom.js";
import { openDrawer } from "./drawer.js";

export const titleCase = (code) => code.charAt(0) + code.slice(1).toLowerCase().replaceAll("_", " ");
export const when = (iso) => iso.replace("T", " ").replace("Z", "");
export const severity = (level) => h("span", { class: `sev ${level}` }, level);
export const fictionalTag = (item) => item.is_fictional && h("span", { class: "tag" }, "FICTIONAL");

// A 0-100 bar made of one segment per signal; dashed marks show the Medium and High thresholds.
export function meter(item, big = false) {
  let x = 0;
  const segments = item.signals.map((signal) => {
    const width = Math.max(0, Math.min(signal.points, 100 - x));
    const rect = s("rect", { x, y: 0, width: Math.max(0, width - 0.6), height: 10, class: `seg-${signal.code}` },
      s("title", {}, `${titleCase(signal.code)} +${signal.points}`));
    x += width;
    return rect;
  });
  return s("svg", { class: big ? "meter big" : "meter", viewBox: "0 0 100 10", preserveAspectRatio: "none",
    role: "img", "aria-label": `Score ${item.score} of 100` },
    segments, [30, 60].map((m) => s("line", { x1: m, x2: m, y1: 0, y2: 10, class: "mark" })));
}

// ── Idea 6: Mini sparkline ────────────────────────────────────────────────────
// scoreHistory is a cache: username → last 5 scores (oldest first).
const scoreHistory = new Map();

function pushScore(username, score) {
  const hist = scoreHistory.get(username) ?? [];
  hist.push(score);
  if (hist.length > 5) hist.shift();
  scoreHistory.set(username, hist);
  return hist;
}

function sparkline(scores, currentScore) {
  const pts = [...scores];
  if (!pts.length) pts.push(currentScore);
  const W = 36, H = 18;
  const max = Math.max(100, ...pts);       // keep 100 as ceiling for consistency
  const xs = pts.map((_, i) => (i / Math.max(pts.length - 1, 1)) * W);
  const ys = pts.map((v) => H - (v / max) * H);
  const d = xs.map((x, i) => `${i === 0 ? "M" : "L"}${x.toFixed(1)},${ys[i].toFixed(1)}`).join(" ");
  const colorClass = currentScore >= 60 ? "spark-high" : currentScore >= 30 ? "spark-med" : "spark-low";
  return s("svg", { class: `sparkline ${colorClass}`, viewBox: `0 0 ${W} ${H}`,
    "aria-hidden": "true", width: W, height: H },
    s("path", { d, class: "spark-line", "stroke-linecap": "round", fill: "none" }));
}

export function eventList(items, { fresh = new Set(), emptyText, emptyAction } = {}) {
  if (!items.length) return empty(emptyText || "No events yet.", emptyAction);
  return h("ul", { class: "rows" }, items.map((item, i) => {
    const hist = pushScore(item.username, item.score);
    const li = h("li", {},
      h("button", { class: fresh.has(item.id) ? "row fresh" : "row", "data-id": item.id, onclick: () => openDrawer(item.id) },
        severity(item.level),
        h("span", { class: "who" }, h("strong", {}, item.username), " ", fictionalTag(item),
          h("small", { class: "mono" }, `${when(item.occurred_at)}  ${item.outcome}  ${item.ip}`)),
        meter(item),
        h("span", { class: "score-cell" },
          sparkline(hist, item.score),
          h("span", { class: "score" }, String(item.score)))));
    // --i drives the CSS staggered fade-up: animation-delay: calc(var(--i,0)*35ms)
    li.style.setProperty("--i", String(Math.min(i, 12)));
    return li;
  }));
}

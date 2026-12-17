// Overview: what needs review comes first, context second.
import { h, s, panel, empty } from "../dom.js";
import { api, isAdmin, scope } from "../api.js";
import { eventList, titleCase } from "../components.js";

export async function load() {
  const base = `scope=${scope()}`;
  const [summary, queue, latest] = await Promise.all([
    api(`/api/summary?${base}`),
    api(`/api/events?${base}&level=High&review=unreviewed&limit=5`),
    api(`/api/events?${base}&limit=6`)]);
  return { summary, queue, latest };
}

function timeline(days) {
  const max = Math.max(1, ...days.map((d) => d.Low + d.Medium + d.High));
  return h("div", { class: "chart", role: "img", "aria-label": "Attempts per day by risk level" }, days.map((d) => {
    let y = 100;
    const rects = ["Low", "Medium", "High"].map((level) => {
      const height = (d[level] / max) * 100;
      y -= height;
      return s("rect", { x: 0, y, width: 10, height, class: level });
    });
    return h("div", { title: `${d.date}: ${d.High} High, ${d.Medium} Medium, ${d.Low} Low` },
      s("svg", { viewBox: "0 0 10 100", preserveAspectRatio: "none" }, rects), d.date.slice(8));
  }));
}

function signalBars(signals) {
  if (!signals.length) return empty("No signals have fired.");
  const max = signals[0].count;
  return h("div", { class: "bars" }, signals.map((x) => h("div", {},
    h("div", { class: "between" }, h("span", {}, titleCase(x.code)), h("strong", { class: "mono" }, String(x.count))),
    s("svg", { viewBox: "0 0 100 8", preserveAspectRatio: "none" },
      s("rect", { x: 0, y: 0, height: 8, width: (x.count / max) * 100, class: `seg-${x.code}` })))));
}

export function render({ summary, queue, latest }, { fresh }) {
  const heading = isAdmin()
    ? `${summary.open_high} High-risk ${summary.open_high === 1 ? "event" : "events"} waiting for review`
    : `${summary.open_high} High-risk ${summary.open_high === 1 ? "event" : "events"} on your account`;
  const stats = [["attempts", summary.total], ["failed or blocked", summary.failed],
    ["High", summary.levels.High], ["Medium", summary.levels.Medium], ["Low", summary.levels.Low]];
  return [
    panel(heading, eventList(queue.items, { fresh, emptyText: "Nothing is waiting for review.",
      emptyAction: isAdmin() && h("a", { href: "#/demo" }, "Run a fictional scenario") })),
    panel(null, h("dl", { class: "stats" }, stats.map(([label, value]) => h("div", {}, h("dt", {}, label), h("dd", {}, String(value)))))),
    h("div", { class: "two" },
      panel("Last 14 days (UTC)", timeline(summary.timeline)),
      panel("Signals that fired", signalBars(summary.signals))),
    panel("Latest attempts", eventList(latest.items, { fresh })),
  ];
}

// How scoring works: rendered from the engine's own constants via /api/rules.
import { h, s, panel } from "../dom.js";
import { api } from "../api.js";
import { severity } from "../components.js";

export const load = () => api("/api/rules");

export function render({ rules, medium_at: medium, high_at: high, window_minutes: minutes }) {
  return [
    panel("Risk levels",
      h("p", {}, "Points from every matching rule are added, up to 100."),
      h("p", {}, severity("Low"), ` 0 to ${medium - 1}`), h("p", {}, severity("Medium"), ` ${medium} to ${high - 1}`),
      h("p", {}, severity("High"), ` ${high} to 100`),
      h("p", { class: "muted" }, `Failure rules look back ${minutes} minutes.`)),
    panel("Rules", h("div", { class: "table-wrap" }, h("table", {},
      h("thead", {}, h("tr", {}, h("th", {}, "Signal"), h("th", {}, "Points"), h("th", {}, "When it fires"))),
      h("tbody", {}, rules.map((r) => h("tr", {},
        h("td", {}, s("svg", { class: "key", viewBox: "0 0 1 1" }, s("rect", { width: 1, height: 1, class: `seg-${r.code}` })), r.title),
        h("td", { class: "mono" }, r.points.join(" or ")), h("td", {}, r.when))))))),
    panel("What these rules can miss", h("p", {},
      "Slow guessing spread over hours, attacks from many addresses, and a stolen password used from a familiar-looking device can all score Low. "
      + "A flag, or no flag, is never proof.")),
  ];
}

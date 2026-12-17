// Demo lab: trigger and reset clearly labelled fictional scenarios (admin only).
import { h, panel, toast } from "../dom.js";
import { api } from "../api.js";
import { severity } from "../components.js";

const results = new Map(); // scenario id -> top result of the last run in this tab

export const load = () => api("/api/admin/scenarios");

async function run(scenario) {
  const data = await api(`/api/admin/scenarios/${encodeURIComponent(scenario.id)}`, { method: "POST" });
  results.set(scenario.id, data.results.reduce((a, b) => (b.score >= a.score ? b : a)));
}

export function render(scenarios, { refresh }) {
  const act = async (button, work, message) => {
    button.disabled = true;
    try {
      await work();
      toast(message, "ok");
    } catch (error) {
      toast(error.message, "error");
    }
    button.disabled = false;
    refresh(true);
  };
  const card = (scenario) => {
    const top = results.get(scenario.id);
    return h("article", { class: "panel card" },
      h("h2", {}, scenario.title),
      h("p", { class: "muted" }, scenario.description),
      h("p", {}, "Expected ", severity(scenario.expected)),
      top && h("p", {}, "Highest result ", severity(top.level), ` ${top.score}`),
      top && h("a", { href: "#/activity" }, "View in activity"),
      h("button", { "data-scenario": scenario.id,
        onclick: (e) => act(e.target, () => run(scenario), `Ran: ${scenario.title}`) }, "Run scenario"));
  };
  return [
    panel(null, h("p", {}, h("span", { class: "tag" }, "FICTIONAL DATA"),
        " These events use demo.* names and documentation IP ranges. They never affect real account history."),
      h("div", { class: "filters" },
        h("button", { class: "primary", onclick: (e) => act(e.target, async () => {
          for (const scenario of scenarios) await run(scenario);
        }, "All scenarios ran") }, "Run all scenarios"),
        h("button", { onclick: (e) => act(e.target, async () => {
          await api("/api/admin/fictional", { method: "DELETE" });
          results.clear();
        }, "Fictional events removed") }, "Reset demo data"))),
    ["benign", "suspicious", "malicious"].map((category) => h("section", {},
      h("h2", {}, { benign: "Normal behaviour", suspicious: "Grey area", malicious: "Attack patterns" }[category]),
      h("div", { class: "cards" }, scenarios.filter((x) => x.category === category).map(card)))),
  ];
}

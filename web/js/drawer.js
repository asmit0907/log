// Investigation drawer. A native <dialog> gives focus trapping and Escape to close.
import { h, toast, loading } from "./dom.js";
import { api, isAdmin } from "./api.js";
import { meter, severity, fictionalTag, titleCase, when } from "./components.js";

const drawer = () => document.getElementById("drawer");
let onChange = () => {};
export const onReview = (callback) => { onChange = callback; };

export async function openDrawer(id) {
  const node = drawer();
  if (!node.open) node.showModal();
  node.replaceChildren(loading());
  try {
    render(await api(`/api/events/${id}`));
  } catch (error) {
    node.replaceChildren(h("p", { class: "error" }, error.message), h("button", { onclick: () => node.close() }, "Close"));
  }
}

async function review(id, verdict) {
  try {
    await api(`/api/events/${id}/review`, { method: "POST", body: { review: verdict } });
    toast(`Marked ${verdict}`);
    await openDrawer(id);
    onChange();
  } catch (error) {
    toast(error.message);
  }
}

function render({ event: item, related }) {
  const advice = Object.fromEntries(item.guidance.map((g) => [g.code, g.action]));
  const facts = [["Account", item.username], ["Result", item.outcome], ["Time (UTC)", when(item.occurred_at)],
    ["IP address", item.ip], ["Device", item.device], ["Client", item.user_agent || "unknown"], ["Review", item.review]];
  drawer().replaceChildren(
    h("div", { class: "between" },
      h("h2", { id: "drawer-title" }, `Event ${item.id}: score ${item.score} of 100`),
      h("button", { onclick: () => drawer().close() }, "Close")),
    h("p", {}, severity(item.level), " ", fictionalTag(item)),
    meter(item, true),
    h("h3", {}, "Why this score, and what to do"),
    item.signals.length
      ? h("ul", { class: "reasons" }, item.signals.map((signal) => h("li", {},
          h("div", { class: "between" },
            h("span", {}, signal.reason), h("strong", { class: "mono" }, `+${signal.points}`)),
          h("p", {}, advice[signal.code] || ""))))
      : h("p", { class: "muted" }, "No risk signals matched. No action needed."),
    h("dl", { class: "facts mono" }, facts.map(([k, v]) => [h("dt", {}, k), h("dd", {}, v)])),
    isAdmin() && h("div", { class: "filters" },
      ["legitimate", "suspicious", "unreviewed"].map((verdict) => h("button",
        { disabled: item.review === verdict, onclick: () => review(item.id, verdict) },
        verdict === "unreviewed" ? "Reopen" : `Mark ${verdict}`))),
    h("h3", {}, "Same account, previous 24 hours"),
    related.length
      ? h("ul", { class: "reasons" }, related.map((r) => h("li", { class: "between" },
          h("button", { onclick: () => openDrawer(r.id) }, `${when(r.occurred_at).slice(11)} ${r.outcome}`),
          h("span", { class: "muted mono" }, r.signals.map((x) => titleCase(x.code)).join(", ")),
          severity(r.level))))
      : h("p", { class: "muted" }, "No earlier attempts in this period."),
  );
}

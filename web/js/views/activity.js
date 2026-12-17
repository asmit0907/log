// Activity: searchable, filterable, paged event list. Filters persist across refreshes.
import { h, panel, toast } from "../dom.js";
import { api, isAdmin, scope } from "../api.js";
import { eventList } from "../components.js";

const PAGE = 25;
const filters = { q: "", level: "", source: "all", review: "", offset: 0 };

function query() {
  const p = new URLSearchParams({ scope: scope(), source: filters.source });
  for (const key of ["q", "level", "review"]) if (filters[key]) p.set(key, filters[key]);
  return p;
}

export async function load() {
  return api(`/api/events?${query()}&limit=${PAGE}&offset=${filters.offset}`);
}

// Built once so typing is never interrupted by a live refresh.
export function controls(refresh) {
  let timer;
  const set = (key, value) => { filters[key] = value; filters.offset = 0; refresh(); };
  const select = (key, label, options) => h("select", { "aria-label": label, onchange: (e) => set(key, e.target.value) },
    options.map(([value, text]) => h("option", { value, selected: filters[key] === value }, text)));
  return h("div", { class: "filters" },
    h("input", { type: "search", "aria-label": "Search", placeholder: "Search user, IP, signal or result",
      maxlength: 64, value: filters.q,
      oninput: (e) => { clearTimeout(timer); timer = setTimeout(() => set("q", e.target.value.trim()), 250); } }),
    select("level", "Risk level", [["", "All risk levels"], ["High", "High"], ["Medium", "Medium"], ["Low", "Low"]]),
    select("review", "Review state", [["", "Any review state"], ["unreviewed", "Unreviewed"],
      ["legitimate", "Legitimate"], ["suspicious", "Suspicious"]]),
    isAdmin() && select("source", "Data source", [["all", "Real and fictional"], ["real", "Real only"], ["fictional", "Fictional only"]]),
    h("button", { class: "primary", onclick: () => {
      window.location.href = `/api/export.csv?${query()}`;
      toast("CSV export started — check your downloads", "ok");
    } }, "Export CSV"));
}

export function render(data, { fresh, refresh }) {
  const last = Math.min(filters.offset + PAGE, data.total);
  const page = (step) => { filters.offset = Math.max(0, filters.offset + step); refresh(); };
  return [panel(null,
    eventList(data.items, { fresh, emptyText: "No events match these filters." }),
    h("div", { class: "between" },
      h("span", { class: "muted" }, data.total ? `${filters.offset + 1} to ${last} of ${data.total}, newest recorded first` : ""),
      h("span", { class: "filters" },
        h("button", { disabled: filters.offset === 0, onclick: () => page(-PAGE) }, "Newer"),
        h("button", { disabled: last >= data.total, onclick: () => page(PAGE) }, "Older"))))];
}

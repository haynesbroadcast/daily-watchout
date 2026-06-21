import { loadApiModule } from "./modules/apiModule.js";

const moduleStates = {};

export function $(id) { return document.getElementById(id); }

export function setFreshness(id, data) {
  const el = $(id);
  if (!el) return;
  el.textContent = data.label || data.status || "Unknown";
  el.dataset.freshness = data.state || data.status || "mock";
}

export function setModuleState(name, freshness) {
  moduleStates[name] = freshness || { state: "unknown", label: "Unknown" };
  renderModuleStatus();
}

function renderModuleStatus() {
  const el = $("module-status");
  if (!el) return;
  const order = ["Weather", "World Cup", "Golf", "Caltrain", "Markets", "Flights", "Local", "SportsMatrix"];
  el.innerHTML = order.map(name => {
    const s = moduleStates[name] || { state: "unwired", label: "Pending" };
    return `<div class="module-pill"><strong>${name}</strong><span data-state="${s.state}">${s.label}</span></div>`;
  }).join("");
}

function formatTitleDate(date) {
  return date.toLocaleDateString([], { weekday: "long", month: "long", day: "numeric" });
}

function updateClock() {
  $("last-updated").textContent = `Updated ${new Date().toLocaleString([], { hour: "numeric", minute: "2-digit" })}`;
}

async function refreshModules(reason = "manual") {
  updateClock();
  console.log(`Daily Watchout refresh: ${reason}`);

  const modules = [
    "summary",
    "weather",
    "market",
    "caltrain",
    "golf",
    "worldcup",
    "flights",
    "local",
    "watchout",
    "house",
    "spanish",
    "brief",
    "countdowns",
    "history"
  ];

  await Promise.all(modules.map(name => loadApiModule(name)));

  setModuleState("SportsMatrix", { state: "external", label: "External" });
}

$("page-title").textContent = formatTitleDate(new Date());

document.addEventListener("visibilitychange", () => {
  if (!document.hidden) refreshModules("page visible");
});
window.addEventListener("focus", () => refreshModules("window focus"));

refreshModules("initial load");
setInterval(() => refreshModules("interval"), 5 * 60 * 1000);

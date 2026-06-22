import { $, setFreshness, setModuleState } from "../app.js";

const apiPaths = {
  summary: "/api/summary",
  weather: "/api/weather",
  market: "/api/market",
  caltrain: "/api/caltrain",
  golf: "/api/golf",
  worldcup: "/api/worldcup",
  flights: "/api/flights",
  local: "/api/local",
  watchout: "/api/watchout",
  house: "/api/house",
  spanish: "/api/spanish",
  brief: "/api/brief",
  countdowns: "/api/countdowns",
  history: "/api/history"
};

const displayNames = {
  weather: "Weather",
  worldcup: "World Cup",
  golf: "Golf",
  caltrain: "Caltrain",
  market: "Markets",
  flights: "Flights",
  local: "Local",
  summary: "Summary",
  watchout: "Watchout",
  house: "House Watch",
  spanish: "Spanish",
  brief: "World Brief",
  countdowns: "Countdowns",
  history: "On This Day"
};

export async function loadApiModule(name) {
  try {
    const response = await fetch(`${apiPaths[name]}?t=${Date.now()}`);
    if (!response.ok) throw new Error(`${apiPaths[name]} ${response.status}`);
    const data = await response.json();
    renderModule(name, data);
    setModuleState(displayNames[name] || name, data.freshness || { state: "fresh", label: "Live" });
  } catch (err) {
    console.warn(`API module failed: ${name}`, err);
    markError(name);
    setModuleState(displayNames[name] || name, { state: "error", label: "Error" });
  }
}

function markError(name) {
  const statusId = {
    weather: "weather-status",
    worldcup: "worldcup-status",
    market: "market-status",
    caltrain: "caltrain-status",
    flights: "flights-status",
    local: "local-status",
    summary: "summary-status",
    watchout: "watchout-status"
  }[name];
  if (statusId) setFreshness(statusId, { state: "error", label: "Error" });
}

function renderModule(name, data) {
  if (name === "summary") renderSummary(data);
  if (name === "weather") renderWeather(data);
  if (name === "market") renderMarket(data);
  if (name === "caltrain") renderCaltrain(data);
  if (name === "golf") renderGolf(data);
  if (name === "worldcup") renderWorldCup(data);
  if (name === "flights") renderFlights(data);
  if (name === "local") renderLocal(data);
  if (name === "watchout") renderWatchout(data);
  if (name === "house") renderHouse(data);
  if (name === "spanish") renderSpanish(data);
  if (name === "brief") renderBrief(data);
  if (name === "countdowns") renderCountdowns(data);
  if (name === "history") renderHistory(data);
}

function renderSummary(data) {
  setFreshness("summary-status", data.freshness);
  $("summary-copy").textContent = data.copy;
  $("summary-tags").innerHTML = (data.tags || []).map(t => `<span>${t}</span>`).join("");
}

function renderWeather(data) {
  setFreshness("weather-status", data.freshness);
  $("weather-location").textContent = data.location;
  $("weather-temp").textContent = data.temperature;
  $("weather-icon").textContent = data.icon;
  $("weather-note").textContent = data.note;
  const timeline = $("weather-timeline");
  if (timeline) {
    timeline.innerHTML = (data.timeline || []).map(p => `
      <div class="weather-point">
        <strong>${p.temp}</strong>
        <span>${p.time}</span>
        <span>${p.icon || ""}</span>
      </div>
    `).join("");
  }
  $("weather-detail").textContent = data.detail;
}

function renderMarket(data) {
  setFreshness("market-status", data.freshness);
  $("market-name").textContent = data.name || "Farmers Markets";
  $("market-list").innerHTML = (data.markets || []).map(m => `
    <div class="market-row ${m.state || ""}">
      <span><strong>${m.name}</strong><em>${m.hours || ""}</em></span>
      <b>${m.label || ""}</b>
    </div>
  `).join("");
  $("market-detail").textContent = data.detail || "";
}

function renderCaltrain(data) {
  setFreshness("caltrain-status", data.freshness);
  $("caltrain-route").textContent = data.route || "Redwood City";
  $("caltrain-northbound").innerHTML = (data.northbound || []).map(d => `<span>${d}</span>`).join("");
  $("caltrain-southbound").innerHTML = (data.southbound || []).map(d => `<span>${d}</span>`).join("");
  $("caltrain-detail").textContent = data.detail || "";
  $("caltrain-alert").textContent = data.alert || "";
}

function renderGolf(data) {
  const card = $("golf-card");
  if (card) card.classList.toggle("card-major", !!data.isMajor);
  $("golf-title").textContent = data.tournament || "Golf";
  $("golf-badge").textContent = data.badge || "PGA";
  $("golf-subhead").textContent = data.subhead || "";
  $("golf-broadcast").textContent = data.broadcast || "";
  $("golf-leaderboard").innerHTML = (data.leaders || []).map((p, i) => `
    <div class="leader-row ${i === 0 ? "leader" : ""} ${p.highlight ? "highlight-player" : ""} ${p.dislike ? "thumbs-down" : ""}">
      <span class="pos">${p.position || ""}</span>
      <span class="name">${p.displayName || p.name || ""}<em>${p.statusDetail ? " · " + p.statusDetail : ""}</em></span>
      <span class="score">${p.score || ""}</span>
    </div>
  `).join("");
  $("golf-note").textContent = data.note || "";
}

function renderWorldCup(data) {
  const card = $("worldcup-card");
  if (card) card.hidden = !!data.hidden;
  if (data.hidden) return;

  setFreshness("worldcup-status", data.freshness);
  const matches = data.matches || [];
  const liveCount = matches.filter(m => m.status === "live").length;
  $("worldcup-count").textContent = `${matches.length} match${matches.length === 1 ? "" : "es"} today`;
  $("worldcup-live-count").textContent = liveCount ? `${liveCount} live` : "No live match";
  $("worldcup-matches").innerHTML = matches.map(m => {
    const center = m.status === "live" ? `${m.score || ""}` : m.status === "final" ? `${m.score || ""}` : m.time;
    const label = m.status === "live" ? (m.clock || "LIVE") : m.status === "final" ? "FT" : "KICK";
    return `
      <div class="match ${m.status}">
        <span class="team">${m.homeFlag} ${m.home}</span>
        <strong><span>${center}</span><em>${label}</em></strong>
        <span class="team right">${m.awayFlag} ${m.away}</span>
      </div>
    `;
  }).join("");
  $("worldcup-note").textContent = data.note || "";
}

function renderFlights(data) {
  if (data.hidden) { const card = $("flights-card"); if (card) card.hidden = true; return; }

  setFreshness("flights-status", data.freshness);
  $("flight-code").textContent = data.flight || "Flight";
  $("flight-airline").textContent = data.airlineName || "";
  $("airline-mark").textContent = data.airlineCode || (data.airlineName || "✈").slice(0, 2).toUpperCase();
  $("flight-route").textContent = data.route || "";
  $("flight-times").textContent = data.times || "";
  $("flight-detail").textContent = data.detail || "";
  $("aircraft-name").textContent = data.equipmentModelName || "";
  $("flight-dep-code-svg").textContent = data.departureCode || "---";
  $("flight-arr-code-svg").textContent = data.arrivalCode || "---";
}

function renderLocal(data) {
  setFreshness("local-status", data.freshness);
  $("local-title").textContent = data.title;
  $("local-detail").textContent = data.detail;
}

function renderWatchout(data) {
  setFreshness("watchout-status", data.freshness);
  $("watchout-list").innerHTML = data.items.map(i => `<li>${i}</li>`).join("");
}







function renderHouse(data) {
  const card = $("house-card");
  if (card) card.hidden = !!data.hidden;
  if (data.hidden) {
    setFreshness("house-status", { state: "ops", label: "Clear" });
    return;
  }
  setFreshness("house-status", data.freshness || { state: "ops", label: "Personal" });
  $("house-list").innerHTML = (data.items || []).map(i => `<div class="simple-row ${i.kind || ""}"><strong>${i.title}</strong><span>${i.detail || ""}</span></div>`).join("");
  $("house-detail").textContent = data.detail || "";
}

function renderSpanish(data) {
  setFreshness("spanish-status", data.freshness || { state: "ops", label: "Daily" });
  $("spanish-phrase").textContent = data.phrase || "La neta, está bien chido.";
  $("spanish-meaning").textContent = data.meaning || "Honestly, it’s really cool.";
  $("spanish-example").textContent = data.example || "La neta, este lugar está bien chido.";
  $("spanish-note").textContent = data.note || "La neta = honestly / for real.";
}

function renderBrief(data) {
  const card = $("brief-card");
  if (card) card.hidden = !!data.hidden;
  if (data.hidden) {
    setFreshness("brief-status", { state: "stale", label: "Hidden" });
    return;
  }
  setFreshness("brief-status", data.freshness || { state: "fresh", label: "Feeds" });
  $("brief-list").innerHTML = (data.items || []).map(i => {
    const title = i.url ? `<a href="${i.url}" target="_blank" rel="noopener">${i.title}</a>` : i.title;
    return `<div class="simple-row ${i.kind || ""}"><strong>${title}</strong><span>${i.source || ""}</span></div>`;
  }).join("");
  $("brief-detail").textContent = data.detail || "";
}

function renderCountdowns(data) {
  const card = $("countdown-card");
  if (card) card.hidden = !!data.hidden;
  if (data.hidden) {
    setFreshness("countdown-status", { state: "ops", label: "Clear" });
    return;
  }
  setFreshness("countdown-status", data.freshness || { state: "ops", label: "Personal" });
  $("countdown-list").innerHTML = (data.items || []).map(i => `<div class="simple-row"><strong>${i.title}</strong><span>${i.detail || ""}</span></div>`).join("");
  $("countdown-detail").textContent = data.detail || "";
}

function renderHistory(data) {
  setFreshness("history-status", data.freshness || { state: "ops", label: "Daily" });
  $("history-title").textContent = data.title || "";
  $("history-detail").textContent = data.detail || "";
}

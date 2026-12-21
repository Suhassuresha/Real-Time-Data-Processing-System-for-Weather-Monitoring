const $ = (selector) => document.querySelector(selector);
const state = { cities: [], trends: [], summaries: [], thresholds: [], alerts: [], pollMs: 300000, featuredCity: "", searchedCity: null };
const cityRegions = { Delhi: "National Capital Territory", Mumbai: "Maharashtra", Chennai: "Tamil Nadu", Bengaluru: "Karnataka", Bangalore: "Karnataka", Kolkata: "West Bengal", Hyderabad: "Telangana" };
const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char]);
const json = async (response) => {
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body.error || `Request failed (${response.status})`);
  return body;
};
const get = async (path) => json(await fetch(path));
const post = async (path, data) => json(await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data || {}) }));
const prettyTime = (value) => value ? new Date(value).toLocaleString([], { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" }) : "—";
const localDateKey = () => { const now = new Date(); return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`; };
const conditionIcon = (condition = "") => /thunder|storm/i.test(condition) ? "⛈" : /rain|drizzle/i.test(condition) ? "🌧" : /snow/i.test(condition) ? "❄️" : /cloud|mist|fog|haze/i.test(condition) ? "☁️" : /clear|sun/i.test(condition) ? "☀️" : "🌤";
function setNotice(message, isError = true) {
  const node = $("#notice");
  node.textContent = message;
  node.classList.toggle("hidden", !message);
  node.style.background = isError ? "#fff2ed" : "#edf7f3";
  node.style.borderColor = isError ? "#f5d4c8" : "#cbe7d9";
  node.style.color = isError ? "#a44e3d" : "#387961";
}
function renderWeather() {
  const grid = $("#weather-grid");
  $("#city-total").textContent = `${state.cities.length} ${state.cities.length === 1 ? "city" : "cities"}`;
  if (!state.cities.length) {
    grid.innerHTML = '<div class="loading-card">No weather readings are available yet. Use Refresh data after configuring a valid API key.</div>';
    return;
  }
  grid.innerHTML = state.cities.map((item) => `<article class="weather-card"><div class="card-top"><div><div class="city-name">${esc(item.city)}</div><div class="city-region">${esc(cityRegions[item.city] || "India")}</div></div><span class="weather-emoji">${conditionIcon(item.condition)}</span></div><div class="temp-row"><div class="temperature">${Number(item.temperature).toFixed(1)}°</div><div class="condition">${esc(item.condition)}</div></div><div class="metrics"><span>Feels like<b>${Number(item.feels_like).toFixed(0)}°</b></span><span>Humidity<b>${Number(item.humidity)}%</b></span><span>Wind<b>${Number(item.wind_speed).toFixed(1)}</b></span></div></article>`).join("");
}
function fillCitySelects() {
  const cities = state.cities.map((item) => item.city);
  const names = cities.length ? [...cities] : ["Delhi", "Mumbai", "Chennai", "Bengaluru", "Kolkata", "Hyderabad"];
  const featuredNames = [...names];
  if (state.searchedCity && !featuredNames.includes(state.searchedCity.city)) featuredNames.push(state.searchedCity.city);
  const featured = $("#featured-city");
  const featuredPrevious = state.featuredCity || featured.value;
  featured.innerHTML = featuredNames.map((city) => `<option value="${esc(city)}">${esc(city)}</option>`).join("");
  state.featuredCity = featuredNames.includes(featuredPrevious) ? featuredPrevious : featuredNames[0];
  featured.value = state.featuredCity;
  const trend = $("#trend-city");
  const previous = trend.value;
  trend.innerHTML = names.map((city) => `<option value="${esc(city)}">${esc(city)}</option>`).join("");
  if (names.includes(previous)) trend.value = previous;
  const history = $("#history-city");
  const selected = history.value;
  history.innerHTML = '<option value="">All cities</option>' + names.map((city) => `<option value="${esc(city)}">${esc(city)}</option>`).join("");
  if (names.includes(selected)) history.value = selected;
  const rule = $("#rule-city");
  const ruleSelected = rule.value;
  rule.innerHTML = names.map((city) => `<option value="${esc(city)}">${esc(city)}</option>`).join("");
  if (names.includes(ruleSelected)) rule.value = ruleSelected;
  renderFeature();
}
function renderFeature() {
  const hero = $("#city-hero");
  const item = state.searchedCity?.city === state.featuredCity ? state.searchedCity
    : state.cities.find((reading) => reading.city === state.featuredCity) || state.cities[0];
  if (!item) {
    $("#hero-city").textContent = state.featuredCity || "Choose a city";
    $("#hero-region").textContent = "Waiting for the first weather reading";
    $("#hero-temperature").textContent = "--°";
    $("#hero-description").textContent = "No reading available";
    $("#hero-feels-like").textContent = "Feels like —";
    return;
  }
  const temperature = Number(item.temperature);
  const band = temperature >= 35 ? "scorching" : temperature >= 30 ? "warm" : temperature >= 20 ? "mild" : temperature >= 12 ? "cool" : "cold";
  const condition = item.condition || "Unknown";
  const weather = /thunder|storm|rain|drizzle|snow/i.test(condition) ? "wet" : /cloud|mist|fog|haze|smoke/i.test(condition) ? "cloudy" : "clear";
  hero.dataset.tempBand = band;
  hero.dataset.condition = weather;
  $("#hero-city").textContent = item.city;
  let countryName = item.country || "India";
  if (item.country && typeof Intl.DisplayNames === "function") {
    try { countryName = new Intl.DisplayNames(["en"], { type: "region" }).of(item.country) || item.country; } catch {}
  }
  $("#hero-region").textContent = cityRegions[item.city] || countryName;
  $("#hero-temperature").textContent = `${Math.round(temperature)}°`;
  $("#hero-description").textContent = condition;
  $("#hero-icon").textContent = conditionIcon(condition);
  $("#hero-feels-like").textContent = `Feels like ${Number(item.feels_like).toFixed(1)}°C`;
  $("#hero-metric-feels").textContent = `${Number(item.feels_like).toFixed(1)}°C`;
  $("#hero-humidity").textContent = `${Number(item.humidity)}%`;
  $("#hero-wind").textContent = `${Number(item.wind_speed).toFixed(1)} m/s`;
  $("#hero-observed").textContent = prettyTime(item.observed_at);
  const timezoneOffset = Number.isFinite(Number(item.timezone_offset)) ? Number(item.timezone_offset) : 19800;
  $("#hero-local-time").textContent = new Intl.DateTimeFormat("en", { timeZone: "UTC", hour: "numeric", minute: "2-digit", hour12: true }).format(new Date(Date.now() + timezoneOffset * 1000));
  $("#hero-timezone-label").textContent = "Local time";
}
function drawTrend() {
  const canvas = $("#trend-chart"), empty = $("#chart-empty");
  const city = $("#trend-city").value;
  const points = state.trends.find((item) => item.city === city)?.points || [];
  const rect = canvas.getBoundingClientRect(), ratio = window.devicePixelRatio || 1;
  canvas.width = Math.max(1, rect.width * ratio); canvas.height = Math.max(1, rect.height * ratio);
  const ctx = canvas.getContext("2d"); ctx.scale(ratio, ratio);
  const width = rect.width, height = rect.height;
  ctx.clearRect(0, 0, width, height);
  if (!points.length) { empty.style.display = "grid"; return; }
  empty.style.display = "none";
  const pad = { left: 32, right: 10, top: 15, bottom: 26 };
  const values = points.map((p) => p.temperature), low = Math.floor(Math.min(...values) - 2), high = Math.ceil(Math.max(...values) + 2);
  const chartW = width - pad.left - pad.right, chartH = height - pad.top - pad.bottom;
  ctx.font = '9px "DM Sans", sans-serif'; ctx.textAlign = "right"; ctx.fillStyle = "#a0aab2"; ctx.strokeStyle = "#edf0f2"; ctx.lineWidth = 1;
  for (let i = 0; i < 3; i++) { const y = pad.top + chartH * i / 2; const val = high - (high - low) * i / 2; ctx.beginPath(); ctx.moveTo(pad.left, y); ctx.lineTo(width - pad.right, y); ctx.stroke(); ctx.fillText(`${val}°`, pad.left - 8, y + 3); }
  const xy = points.map((point, index) => ({ x: pad.left + (points.length === 1 ? chartW / 2 : chartW * index / (points.length - 1)), y: pad.top + chartH * (high - point.temperature) / Math.max(1, high - low), point }));
  const fill = ctx.createLinearGradient(0, pad.top, 0, height - pad.bottom); fill.addColorStop(0, "#3ca8a0"); fill.addColorStop(1, "#91d2c8");
  ctx.beginPath(); xy.forEach((p, i) => i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y)); ctx.strokeStyle = "#258b8d"; ctx.lineWidth = 2; ctx.stroke();
  xy.forEach((p) => { ctx.beginPath(); ctx.arc(p.x, p.y, 3.5, 0, Math.PI * 2); ctx.fillStyle = "#fff"; ctx.fill(); ctx.strokeStyle = "#258b8d"; ctx.lineWidth = 2; ctx.stroke(); });
  ctx.textAlign = "center"; ctx.fillStyle = "#9aa4ac";
  xy.forEach((p, i) => { if (points.length < 6 || i % Math.ceil(points.length / 5) === 0 || i === points.length - 1) ctx.fillText(new Date(`${p.point.date}T00:00:00`).toLocaleDateString([], { weekday: "short" }), p.x, height - 6); });
}
function renderSnapshot() {
  const rows = state.summaries.filter((item) => item.date === localDateKey());
  $("#snapshot-list").innerHTML = rows.length ? rows.slice(0, 5).map((item) => `<div class="snapshot-row"><span>${esc(item.city)}</span><b>${Number(item.average_temperature).toFixed(1)}°</b><small>${Number(item.observations)} readings</small></div>`).join("") : '<div class="empty-inline">No readings have been collected today.</div>';
}
function renderHistory() {
  const filter = $("#history-city").value;
  const rows = state.summaries.filter((item) => !filter || item.city === filter).slice().reverse();
  $("#summary-count").textContent = `${rows.length} SUMMARIES`;
  $("#summary-table").innerHTML = rows.length ? rows.map((item) => `<tr><td>${new Date(`${item.date}T00:00:00`).toLocaleDateString([], { month: "short", day: "numeric", year: "numeric" })}</td><td>${esc(item.city)}</td><td>${esc(item.dominant_condition)}</td><td>${Number(item.min_temperature).toFixed(1)}°</td><td>${Number(item.average_temperature).toFixed(1)}°</td><td>${Number(item.max_temperature).toFixed(1)}°</td><td>${Number(item.observations)}</td></tr>`).join("") : '<tr><td colspan="7" class="empty-cell">No historical observations for this period yet.</td></tr>';
  const points = state.summaries.filter((item) => !filter || item.city === filter).slice(-35);
  const temps = points.map((item) => item.average_temperature), low = Math.min(...temps), high = Math.max(...temps), span = Math.max(1, high - low);
  $("#history-chart").innerHTML = points.length ? points.map((item) => `<div class="bar-group" title="${esc(item.city)} · ${esc(item.date)} · ${Number(item.average_temperature).toFixed(1)}°"><span class="bar-temp">${Number(item.average_temperature).toFixed(1)}°</span><div class="bar" style="height:${Math.max(9, 25 + 67 * (item.average_temperature - low) / span)}%"></div><span class="bar-date">${new Date(`${item.date}T00:00:00`).toLocaleDateString([], { month: "short", day: "numeric" })}</span></div>`).join("") : '<div class="empty-state"><span>⌁</span><b>History is building</b><p>Once the app has collected readings, daily averages will appear here.</p></div>';
}
function renderRules() {
  $("#rules-list").innerHTML = state.thresholds.map((item) => `<div class="rule-row"><div><b>${esc(item.city)}</b><small>${item.min_temp == null ? "" : `Below ${Number(item.min_temp)}° · `}Above ${Number(item.max_temp)}°${item.condition ? ` · ${esc(item.condition)}` : ""}</small></div><button class="delete-rule" data-city="${esc(item.city)}">Remove</button></div>`).join("");
  $("#alerts-list").innerHTML = state.alerts.length ? state.alerts.slice(0, 20).map((item) => `<article class="alert-item"><span class="alert-symbol">!</span><div><b>${esc(item.city)}</b><p>${esc(item.message)}</p><time>${prettyTime(item.timestamp)}</time></div></article>`).join("") : '<div class="empty-state"><span>◌</span><b>No alerts yet</b><p>When a reading matches one of your rules, it will show up here.</p></div>';
  $("#alert-count").textContent = String(state.alerts.length);
}
async function loadDetails() {
  const days = Number($("#history-days").value || 7);
  const [trendData, dailyData, thresholdData, alertData] = await Promise.all([
    get(`/api/trends?days=${days}`), get(`/api/daily-summary?days=${days}`), get("/api/thresholds"), get("/api/alerts")
  ]);
  state.trends = trendData.trends; state.summaries = dailyData.summaries;
  state.thresholds = thresholdData.thresholds; state.alerts = alertData.alerts;
  renderSnapshot(); renderHistory(); renderRules(); drawTrend();
}
async function loadWeather() {
  const health = await get("/api/health");
  state.pollMs = Math.max(30000, Number(health.fetch_interval || 300) * 1000);
  const dot = $("#source-dot");
  dot.className = `source-dot ${health.provider_configured ? "ok" : "bad"}`;
  $("#source-state").textContent = health.provider || (health.provider_configured ? "Weather live" : "Provider unavailable");
  const data = await get("/api/weather");
  state.cities = data.cities || [];
  renderWeather(); fillCitySelects();
  if (state.cities.length) $("#updated-at").textContent = `Last reading ${prettyTime(state.cities.reduce((latest, item) => !latest || item.observed_at > latest ? item.observed_at : latest, null))}`;
  drawTrend();
}
async function refresh() {
  const button = $("#refresh"); button.disabled = true; button.innerHTML = "<span>↻</span> Updating…";
  try {
    const result = await post("/api/weather/refresh");
    state.cities = result.cities || []; renderWeather(); fillCitySelects();
    if (result.errors?.length) setNotice(result.errors.join(" "));
    else setNotice("Weather readings updated successfully.", false);
    if (state.cities.length) $("#updated-at").textContent = `Last checked ${new Date().toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })}`;
    await loadDetails();
  } catch (error) {
    setNotice(error.message);
  } finally {
    button.disabled = false; button.innerHTML = "<span>↻</span> Refresh data";
  }
}
function showView(name) {
  document.querySelectorAll(".view").forEach((node) => node.classList.toggle("active", node.id === `${name}-view`));
  document.querySelectorAll(".nav-item").forEach((node) => node.classList.toggle("active", node.dataset.view === name));
  const label = { overview: "Overview", history: "Trends & history", alerts: "Alerts & rules" }[name];
  $("#view-name").textContent = label;
  if (name === "history") renderHistory();
}

document.querySelectorAll("[data-view]").forEach((node) => node.addEventListener("click", () => showView(node.dataset.view)));
$("#refresh").addEventListener("click", refresh);
$("#city-search-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const input = $("#city-search-input");
  const button = $("#city-search-submit");
  const query = input.value.trim();
  if (!query) return;
  button.disabled = true;
  button.textContent = "Searching…";
  try {
    const result = await get(`/api/weather/search?q=${encodeURIComponent(query)}`);
    state.searchedCity = result.city;
    state.featuredCity = result.city.city;
    fillCitySelects();
    setNotice(`Showing current weather for ${result.city.city}${result.city.country ? `, ${result.city.country}` : ""}.`, false);
  } catch (error) {
    setNotice(error.message);
  } finally {
    button.disabled = false;
    button.textContent = "Search";
  }
});
$("#trend-city").addEventListener("change", drawTrend);
$("#featured-city").addEventListener("change", (event) => { state.featuredCity = event.target.value; renderFeature(); });
$("#history-city").addEventListener("change", renderHistory);
$("#history-days").addEventListener("change", async () => { try { await loadDetails(); } catch (error) { setNotice(error.message); } });
$("#threshold-form").addEventListener("submit", async (event) => {
  event.preventDefault(); const form = new FormData(event.currentTarget);
  const payload = { city: form.get("city"), max_temp: form.get("max_temp"), min_temp: form.get("min_temp"), condition: form.get("condition") };
  const message = $("#form-message"); message.className = "form-message"; message.textContent = "Saving rule…";
  try { await json(await fetch("/api/thresholds", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) })); message.textContent = "Monitoring rule saved."; await loadDetails(); }
  catch (error) { message.className = "form-message error"; message.textContent = error.message; }
});
$("#rules-list").addEventListener("click", async (event) => {
  const button = event.target.closest("[data-city]"); if (!button) return;
  try { await json(await fetch(`/api/thresholds/${encodeURIComponent(button.dataset.city)}`, { method: "DELETE" })); await loadDetails(); }
  catch (error) { setNotice(error.message); }
});
$("#clear-alerts").addEventListener("click", async () => {
  try { await json(await fetch("/api/alerts", { method: "DELETE" })); state.alerts = []; renderRules(); }
  catch (error) { setNotice(error.message); }
});
window.addEventListener("resize", drawTrend);

(async function init() {
  try { await loadWeather(); await loadDetails(); }
  catch (error) { setNotice(error.message); }
  await refresh();
  window.setInterval(async () => {
    try { await loadWeather(); await loadDetails(); }
    catch (error) { setNotice(error.message); }
  }, state.pollMs);
})();

// SPDX-FileCopyrightText: 2026 Michael Resch
// SPDX-License-Identifier: EUPL-1.2

/* Reads data/snapshot.json and draws the dashboard. */
import { ICONS } from "./icons.js";

const RELOAD_MS = 60_000;
// Older data is not shown, only the warning (ADR 0010).
const OLD_BULLETIN_H = 24;
const OLD_STATION_H = 2;
const OLD_CAM_H = 2;
const OLD_WARNINGS_H = 1;
// A time in the future means a wrong clock, here or at the source: the age is not known, so the
// data counts as old. The bulletin may carry the time of its planned publication.
const AHEAD_H = 0.25;
const AHEAD_BULLETIN_H = 3;
const DEFAULT_STATIONS = ["OTSC1", "MARI1", "WAAW2"]; // one per tile
// Lower limits of the steps of the color scales (ADR 0023); the colors are --t0 to --t8 and --w0 to --w5.
const TEMP_STEPS = [-15, -10, -5, -1, 1, 10, 20, 30]; // °C; step 4, around the freezing point, is gray
const WIND_STEPS = [20, 40, 60, 80, 100]; // km/h
const INTERVALS = [5, 10, 20, 30, 60]; // seconds per webcam
const SCROLL_PX_S = 6; // long bulletin text: slow enough to read along
const CAM_CREDITS = "Gemeindealpe / NÖVOG, Feratel / wetter.com"; // of the webcams that every installation has
const COOKIE_DAYS = 400; // the longest time browsers accept; renewed at every start
const DIRS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"];
const PROBLEM_ICONS = {
  new_snow: "snowflake", wind_slab: "weather-windy", wet_snow: "weather-pouring",
};

const WARNING_ICONS = { // warning types of GeoSphere Austria
  1: "weather-windy", 2: "weather-pouring", 3: "snowflake", 4: "snowflake", 5: "weather-lightning",
  6: "thermometer-high", 7: "thermometer-low",
};

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

/** Settings live in one cookie per key, so that they survive a restart of the browser. */
const store = {
  get(key) {
    const name = `br-dashboard.${key}=`;
    const found = document.cookie.split("; ").find((c) => c.startsWith(name));
    return found ? decodeURIComponent(found.slice(name.length)) : null;
  },
  set(key, value) {
    document.cookie = `br-dashboard.${key}=${encodeURIComponent(value)}; Max-Age=${COOKIE_DAYS * 86400}; Path=/; SameSite=Lax`;
  },
};

/** Kiosk mode (kiosk/): always the wall layout, a sign of life in the title, defaults from the address. */
const params = new URLSearchParams(location.search);
const kiosk = params.has("kiosk");
const setting = (key) => store.get(key) ?? params.get(key);

const savedInterval = Number(setting("interval"));
const state = {
  version: "",
  lang: ["de", "en"].find((l) => l === setting("lang")) ?? (navigator.language.startsWith("de") ? "de" : "en"),
  stations: DEFAULT_STATIONS, // one ID per tile, the same on all screens (ADR 0022)
  interval: INTERVALS.includes(savedInterval) ? savedInterval : 10,
  season: "auto", // last answer of the server
  cam: null, // ID of the webcam on display
  snapshot: null,
  unreachable: false,
  server: null, // answer of api/settings; null: not available
};
let dict = {};

/* ---------------------------------------------------------------- Helpers */

function t(key, values = {}) {
  return (dict[key] ?? key).replace(/\{(\w+)\}/g, (_, name) => values[name] ?? "");
}

function h(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "class") node.className = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (v !== null && v !== undefined && v !== false) node.setAttribute(k, v === true ? "" : v);
  }
  node.append(...children.flat().filter((c) => c !== null && c !== undefined));
  return node;
}

function svg(tag, attrs, ...children) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  node.append(...children);
  return node;
}

function icon(name, cls = "") {
  return svg("svg", { viewBox: "0 0 24 24", class: `icon ${cls}`, "aria-hidden": "true" },
    svg("path", { d: ICONS[name] }));
}

function badge(kind, name, text) {
  return [icon(name, kind), h("span", { class: kind === "warn" || kind === "err" ? `${kind}-text` : "" }, text)];
}

// Always the time of the region: a new Raspberry Pi has the time zone of London.
const date = (options) => (d) => new Intl.DateTimeFormat(state.lang, { timeZone: "Europe/Vienna", ...options }).format(new Date(d));
const clock = (d) => date({ hour: "2-digit", minute: "2-digit", hourCycle: "h23" })(d);
const fmt = {
  number: (v, digits = 0) => new Intl.NumberFormat(state.lang, {
    minimumFractionDigits: digits, maximumFractionDigits: digits, signDisplay: "negative",
  }).format(v).replace("-", "−"),
  hour: (d) => clock(d),
  day: (d) => date({ weekday: "short", day: "numeric" })(d),
  moment: (d) => `${date({ weekday: "short", day: "numeric", month: "numeric" })(d)} ${clock(d)}`,
};
const value = (v, unit = "", digits = 0) => (v === null || v === undefined ? "–" : `${fmt.number(v, digits)}${unit}`);
const dayKey = date({ year: "numeric", month: "numeric", day: "numeric" });
const today = (d) => dayKey(d) === dayKey(Date.now());
const when = (d) => (d ? (today(d) ? clock(d) : fmt.moment(d)) : "–");
/** Class of a value on a color scale, or "" without a value. */
const scale = (name, steps) => (v) => (v === null || v === undefined ? "" : `scale ${name}${steps.filter((s) => v >= s).length}`);
const tempScale = scale("t", TEMP_STEPS);
const windScale = scale("w", WIND_STEPS);
const compass = (deg) => DIRS[Math.round(deg / 45) % 8];

function band({ from, to }) {
  const height = (m) => (Number.isNaN(Number(m)) ? t("treeline") : `${fmt.number(Number(m))} m`);
  if (from && to) return t("between", { a: height(from), b: height(to) });
  if (from) return t("above", { m: height(from) });
  if (to) return t("below", { m: height(to) });
  return t("allElevations");
}

/** Body of a card, emptied; shows a note and returns null when the section has no data. */
function section(card, source) {
  const body = $(".body", card);
  const part = state.snapshot?.[source];
  body.replaceChildren();
  card.classList.remove("old");
  if (!part?.data) {
    const first = state.snapshot && !state.snapshot.generated;
    const note = part?.off ? "sourceOff" : first ? "firstFetch" : state.snapshot || state.unreachable ? "noData" : "loading";
    body.append(h("p", { class: "muted" }, t(note)));
    return null;
  }
  return { body, data: part.data, time: part.time };
}

/** Summer view (ADR 0024): chosen in the settings, or by the fetcher; backend/api.py has the same rule. */
const season = () => {
  const chosen = state.server?.season ?? state.season;
  return chosen === "auto" ? state.snapshot?.season ?? "winter" : chosen;
};
const summer = () => season() === "summer";
/** The sources that the page shows now. */
const sourcesShown = () => [summer() ? "warnings" : "bulletin", "stations", "webcams"];

const stations = () => state.snapshot?.stations?.data ?? [];
/** The station of a tile; if the saved one is gone, the default, then the nearest. */
const tileStation = (i) => stations().find((s) => s.id === state.stations[i])
  ?? stations().find((s) => s.id === DEFAULT_STATIONS[i]) ?? stations()[0];
const hoursOld = (time) => (Date.now() - new Date(time)) / 36e5;
const tooOld = (time, limit, ahead = AHEAD_H) => !(time && hoursOld(time) >= -ahead && hoursOld(time) <= limit);
const oldBulletin = (b) => tooOld(b.published, OLD_BULLETIN_H, AHEAD_BULLETIN_H);
const oldWarnings = (part) => tooOld(part.time, OLD_WARNINGS_H);
const stale = (s) => tooOld(s.time, OLD_STATION_H);

/** An old station stays in the tables with its name and the warning, but without values. */
const withoutValues = (s) => ({ ...s, temp: null, windchill: null, felt: null, precip24: null, wind: null, gust: null, snow: null, new24: null, new72: null });

function age(time) {
  const hours = Math.floor(hoursOld(time));
  if (!time || Number.isNaN(hours)) return t("noTime");
  if (hours < 0) return t("wrongClock");
  return hours < 48 ? t("ageHours", { n: hours }) : t("ageDays", { n: Math.floor(hours / 24) });
}

/** Red banner in place of old data: nobody may take it for current data (ADR 0010). */
function alarm(time) {
  return h("p", { class: "alarm" }, icon("clock-alert-outline"),
    h("strong", {}, t("state.old")), h("span", {}, hoursOld(time) ? `${age(time)} · ${when(time)}` : age(time)));
}
/** Short form for table rows, so that the name stays readable. */
const alarmTag = (s) => {
  const hours = s.time ? Math.floor(hoursOld(s.time)) : NaN;
  const short = !(hours >= 0) ? "?" : hours < 48 ? t("hours", { n: hours }) : t("days", { n: Math.floor(hours / 24) });
  return h("span", { class: "alarm tag", title: `${t("state.old")}: ${age(s.time)}` }, icon("clock-alert-outline"), short);
};

/* ---------------------------------------------------------------- Sections */

function drawState() {
  const box = $("#state");
  const s = state.snapshot;
  if (!s?.generated) {
    box.replaceChildren(...(s || state.unreachable ? badge("err", "database-off-outline", t("state.error")) : []));
    return;
  }
  const parts = sourcesShown().map((k) => s[k]);
  const old = tooOld(s.generated, OLD_STATION_H);
  const time = ` · ${when(s.generated)}`;
  if (old || state.unreachable) box.replaceChildren(old ? alarm(s.generated) : h("span", { class: "badge" }, badge("warn", "clock-alert-outline", t("state.unreachable") + time)));
  else if ((summer() ? s.warnings?.data && oldWarnings(s.warnings) : s.bulletin?.data && oldBulletin(s.bulletin.data.de)) || stations().some(stale)
    || liveCams().some(oldCam)) {
    box.replaceChildren(...badge("warn", "clock-alert-outline", t("state.someOld") + time));
  } else if (parts.some((p) => !p?.ok)) box.replaceChildren(...badge("warn", "alert", t("state.partial") + time));
  else box.replaceChildren(...badge("ok", "check-circle", t("state.ok") + time));
}

function mountain(ratings) {
  // The highest level of the day in each half.
  const highest = (list) => Math.max(0, ...list.map((r) => r.level ?? 0));
  const upper = highest(ratings.filter((r) => r.from || !r.to));
  const lower = highest(ratings.filter((r) => r.to || !r.from));
  return svg("svg", { viewBox: "0 0 100 76", class: "mountain", "aria-hidden": "true" },
    svg("path", { d: "M50 2 73 37H27Z", class: `dl${upper}` }),
    svg("path", { d: "M25.7 39H74.3L98 75H2Z", class: `dl${lower}` }));
}

function rose(aspects) {
  const node = svg("svg", { viewBox: "-13 -13 26 26", class: "rose", role: "img",
    "aria-label": t("aspects", { list: aspects.map((a) => t(`dir.${a}`)).join(", ") }) });
  DIRS.forEach((dir, i) => {
    const point = (deg) => {
      const rad = ((deg - 90) * Math.PI) / 180;
      return `${(12 * Math.cos(rad)).toFixed(2)} ${(12 * Math.sin(rad)).toFixed(2)}`;
    };
    node.append(svg("path", {
      d: `M0 0L${point(i * 45 - 22.5)}A12 12 0 0 1 ${point(i * 45 + 22.5)}Z`,
      class: aspects.includes(dir) ? "on" : "off",
    }));
  });
  return node;
}

function drawBulletin() {
  const s = section($("#bulletin"), "bulletin");
  if (!s) return;
  const b = s.data[state.lang] ?? s.data.de;
  const ratings = [...b.ratings].sort((x, y) => Boolean(y.from) - Boolean(x.from));
  const level = (n) => (n ? t(`level.${n}`) : t("level.none"));
  const trend = { increasing: "trending-up", decreasing: "trending-down", steady: "trending-neutral" }[b.tendency.type];

  const old = oldBulletin(b);
  $("#bulletin").classList.toggle("old", old);
  if (old) {
    s.body.append(alarm(b.published));
    return;
  }
  const rating = (r) => h("li", { class: "rating" },
    h("span", { class: `level dl${r.level ?? 0}`, "aria-label": t("level", { n: r.level ?? "–" }) }, String(r.level ?? "–")),
    h("div", {},
      h("strong", {}, level(r.level)),
      h("div", { class: "muted" }, band(r) + (r.period === "all_day" ? "" : `, ${t(`period.${r.period}`)}`))));
  const problem = (p) => h("li", {},
    p.aspects.length ? rose(p.aspects) : null,
    h("div", {},
      h("strong", { class: "with-icon" }, icon(PROBLEM_ICONS[p.type] ?? "landslide"), t(`problem.${p.type}`)),
      h("div", { class: "muted" }, band(p))));
  s.body.append(
    h("p", { class: "muted" }, `${b.region} · ${t("validTo", { time: when(b.valid_to) })}`),
    h("div", { class: "danger" },
      mountain(ratings),
      h("ul", { class: "plain" }, ratings.map(rating)),
      h("ul", { class: "plain problems" }, b.problems.map(problem))),
    b.highlights ? h("p", {}, b.highlights) : "",
  );
  if (trend) s.body.append(h("p", { class: "with-icon muted" }, icon(trend), t(`tendency.${b.tendency.type}`)));
  s.body.append(h("div", { class: "report" }, h("div", { class: "roll" }, h("div", {},
    ["activity", "snowpack", "weather"].filter((k) => b[k]).map((k) => h("div", {}, h("h3", {}, t(k)), h("p", {}, b[k]))),
    b.tendency.text ? h("div", {}, h("h3", {}, t("outlook")), h("p", {}, b.tendency.text)) : null))));
}

/** Weather warnings that are valid now or later; "no warning" only from a recent answer (ADR 0024). */
function drawWarnings() {
  const card = $("#warnings");
  const s = section(card, "warnings");
  if (!s) return;
  if (oldWarnings(s)) {
    card.classList.add("old");
    s.body.append(alarm(s.time));
    return;
  }
  s.body.append(h("p", { class: "muted" }, `${s.data.place} · ${t("checked", { time: when(s.time) })}`));
  const now = Date.now();
  const active = (w) => new Date(w.start) <= now;
  const list = s.data.list.filter((w) => new Date(w.end) > now)
    .sort((a, b) => active(b) - active(a) || b.level - a.level || new Date(a.start) - new Date(b.start));
  if (!list.length) {
    s.body.append(h("p", { class: "with-icon calm" }, icon("check-circle", "ok"), h("strong", {}, t("noWarning"))));
    return;
  }
  const name = (w) => (WARNING_ICONS[w.type] ? t(`warning.${w.type}`) : t("warning.other"));
  s.body.append(h("ul", { class: "plain" }, list.map((w) => h("li", { class: "rating" },
    h("span", { class: `level wl${w.level}` }, icon(WARNING_ICONS[w.type] ?? "alert")),
    h("div", {},
      h("strong", {}, `${name(w)}: ${t(`warnLevel.${w.level}`)}`),
      h("div", { class: "muted" }, active(w) ? t("activeUntil", { time: when(w.end) })
        : t("fromTo", { a: when(w.start), b: when(w.end) })))))));
  const points = (title, lines) => (lines.length
    ? [h("h3", {}, title), h("ul", { class: "points" }, lines.map((line) => h("li", {}, line)))] : []);
  const texts = list.map((w) => [w, w[state.lang]]).filter(([, x]) => x);
  s.body.append(h("div", { class: "report" }, h("div", { class: "roll" }, h("div", {}, texts.map(([w, x]) => h("div", {},
    x.text ? [h("h3", {}, name(w)), h("p", {}, x.text)] : null,
    points(t("effects", { name: name(w) }), x.effects),
    points(t("advice", { name: name(w) }), x.advice)))))));
}

let scrolling;
/**
 * Nobody scrolls on a wall display: text that does not fit moves up all the time and starts again
 * without a gap (ADR 0016). Copies of the text follow each other; after the height of one copy the picture is the
 * same as at the start. Smaller windows show the whole text and do not move it.
 */
function scrollReport() {
  const before = scrolling && { at: scrolling.currentTime, duration: scrolling.effect.getTiming().duration };
  scrolling?.cancel();
  scrolling = undefined;
  const roll = $(".report .roll");
  if (!roll) return;
  const copy = roll.firstElementChild;
  roll.replaceChildren(copy);
  const page = roll.parentElement.clientHeight;
  copy.style.height = "";
  roll.classList.remove("endless");
  if (!document.documentElement.dataset.wall || !page || copy.offsetHeight <= page) return;
  roll.classList.add("endless");
  const way = copy.offsetHeight + 1;
  copy.style.height = `${way}px`; // whole pixels: otherwise the text jumps a little at the start
  const copies = 1 + Math.ceil(page / way);
  for (let i = 1; i < copies; i += 1) {
    const next = copy.cloneNode(true);
    next.setAttribute("aria-hidden", "true");
    roll.append(next);
  }
  const duration = (way / SCROLL_PX_S) * 1000;
  // Reduced motion: a part of a page at a time instead of a movement.
  const easing = matchMedia("(prefers-reduced-motion: reduce)").matches
    ? `steps(${Math.ceil(way / (page * 0.8))})` : "linear";
  scrolling = roll.animate([{ transform: "none" }, { transform: `translateY(${-100 / copies}%)` }],
    { duration, easing, iterations: Infinity });
  // The page is drawn again every minute: the same text continues where it was.
  if (before?.duration === duration) scrolling.currentTime = before.at;
}

function drawTile(card, i) {
  const title = $("h2", card);
  title.textContent = t("current");
  const s = section(card, "stations");
  if (!s) return;
  const st = tileStation(i);
  title.textContent = st.name;
  card.classList.toggle("old", stale(st));
  if (stale(st)) {
    s.body.append(alarm(st.time));
    return;
  }
  // All tiles show the same fields; a value the station does not measure is a dash.
  const figure = (label, v, unit, digits = 0, color = "") => h("div", { class: "figure" },
    h("span", { class: "with-icon muted" }, label),
    v === null || v === undefined ? h("span", { class: "key-value muted" }, "–")
      : h("span", { class: `key-value ${color}` }, fmt.number(v, digits), h("small", {}, ` ${unit}`)));
  let wind = t("wind");
  if (st.direction !== null) {
    const arrow = icon("navigation");
    arrow.style.transform = `rotate(${st.direction + 180}deg)`; // points where the wind blows to
    wind = [t("windFrom", { dir: t(`dir.${compass(st.direction)}`) }), arrow];
  }
  const weather = {
    temp: () => figure(t("temp"), st.temp, "°C", 1, tempScale(st.temp)),
    windchill: () => figure(t("windchill"), st.windchill, "°C", 0, tempScale(st.windchill)),
    felt: () => figure(t("felt"), st.felt, "°C", 0, tempScale(st.felt)),
    wind: () => figure(wind, st.wind, "km/h", 0, windScale(st.wind)),
    gust: () => figure(t("gust"), st.gust, "km/h", 0, windScale(st.gust)),
    humidity: () => figure(t("humidity"), st.humidity, "%"),
    snow: () => figure(t("snow"), st.snow, "cm"),
    new24: () => figure(t("new24"), st.new24, "cm"),
    new72: () => figure(t("new72"), st.new72, "cm"),
    precip24: () => figure(t("precip24"), st.precip24, "mm", 1),
  };
  const fields = summer() ? ["temp", "felt", "humidity", "wind", "gust", "precip24"]
    : ["temp", "windchill", "wind", "gust", "humidity", "snow", "new24", "new72", "precip24"];
  s.body.append(
    h("p", { class: "muted" },
      `${value(st.altitude, " m")} · ${value(st.distance, " km", 1)} · ${t("measured", { time: when(st.time) })}`),
    h("div", { class: "figures" }, fields.map((f) => weather[f]())));
}

function drawTiles() {
  $$(".tile").forEach(drawTile);
}

/** Head of a column: the name and, smaller, the unit. */
const column = (label, unit, cls = "num") => h("th", { class: cls }, label, " ", h("span", { class: "unit" }, unit));

function drawSnow() {
  const s = section($("#snow"), "stations");
  if (!s) return;
  const list = s.data.filter((x) => x.snow !== null).map((x) => (stale(x) ? withoutValues(x) : x))
    .sort((a, b) => (b.snow ?? -1) - (a.snow ?? -1)); // style.css limits the rows
  const max = Math.max(50, ...list.map((x) => x.snow ?? 0));
  s.body.append(h("table", { class: "bars" },
    h("thead", {}, h("tr", {},
      h("th", {}, t("station")), column(t("altitude"), "m"),
      column(t("snow"), "cm", ""), column(t("newSnow"), "24\u00a0h"))),
    h("tbody", {}, list.map((x) => {
      const bar = h("span", { class: "bar" });
      bar.style.width = `${(x.snow / max) * 100}%`;
      return h("tr", { class: stale(x) ? "old" : "", title: `${x.name}: ${value(x.snow, " cm")}, ${t("new72")}: ${value(x.new72, " cm")}` },
        h("td", { class: "name" }, stale(x) ? alarmTag(x) : null, x.name),
        h("td", { class: "num muted" }, value(x.altitude)),
        h("td", { class: "track" }, h("div", {}, h("span", { class: "rail" }, bar), h("span", { class: "num" }, value(x.snow)))),
        h("td", { class: "num" }, value(x.new24)));
    }))));
}

/** In summer in place of the snow heights. */
function drawRain() {
  const s = section($("#snow"), "stations");
  if (!s) return;
  const list = s.data.filter((x) => x.precip24 !== null).map((x) => (stale(x) ? withoutValues(x) : x))
    .sort((a, b) => (b.precip24 ?? -1) - (a.precip24 ?? -1));
  const max = Math.max(10, ...list.map((x) => x.precip24 ?? 0));
  s.body.append(h("table", { class: "bars" },
    h("thead", {}, h("tr", {}, h("th", {}, t("station")), column(t("altitude"), "m"), column(t("precip"), "mm", ""))),
    h("tbody", {}, list.map((x) => {
      const bar = h("span", { class: "bar rain" });
      bar.style.width = `${((x.precip24 ?? 0) / max) * 100}%`;
      return h("tr", { class: stale(x) ? "old" : "" },
        h("td", { class: "name" }, stale(x) ? alarmTag(x) : null, x.name),
        h("td", { class: "num muted" }, value(x.altitude)),
        h("td", { class: "track" }, h("div", {}, h("span", { class: "rail" }, bar), h("span", { class: "num" }, value(x.precip24, "", 1)))));
    }))));
}

const oldCam = (cam) => tooOld(cam.time, OLD_CAM_H);
const camSrc = (cam) => `data/webcams/${cam.id}.jpg?t=${encodeURIComponent(cam.time)}`;
const liveCams = () => (state.snapshot?.webcams?.data ?? []).filter((c) => c.time);

function drawWebcam() {
  const cams = liveCams();
  const cam = cams.find((c) => c.id === state.cam) ?? cams[0];
  const card = $("#webcam");
  card.classList.toggle("old", Boolean(cam && oldCam(cam)));
  if (!cam) {
    const s = section(card, "webcams");
    s?.body.append(h("p", { class: "with-icon muted" }, icon("image-broken-variant"), t("camOffline")));
    return;
  }
  state.cam = cam.id;
  const name = cam.name ?? t(`cam.${cam.id}`);
  if (oldCam(cam)) {
    $(".body", card).replaceChildren(alarm(cam.time), h("p", { class: "muted" }, name));
    return;
  }
  let figure = $(".cam", card);
  if (!figure) {
    // Built once: only the source changes afterwards, so nothing jumps or flickers.
    figure = h("figure", { class: "cam" },
      h("img", { alt: "", width: 640, height: 480 }), h("figcaption", { class: "muted" }));
    $(".body", card).replaceChildren(figure);
  }
  if ($("img", figure).getAttribute("src") !== camSrc(cam)) $("img", figure).src = camSrc(cam);
  $("figcaption", figure).textContent = `${name} · ${when(cam.time)}`;
}

let camTimer;
/** Shows the next webcam after the interval. */
function rotate() {
  clearTimeout(camTimer);
  camTimer = setTimeout(async () => {
    const cams = liveCams();
    if (cams.length > 1) {
      const next = cams[(cams.findIndex((c) => c.id === state.cam) + 1) % cams.length];
      if (!oldCam(next)) {
        const image = new Image();
        image.src = camSrc(next);
        const limit = new Promise((resolve) => { setTimeout(resolve, 15_000); });
        await Promise.race([image.decode().catch(() => {}), limit]); // loaded before it is shown
      }
      state.cam = next.id;
      safely(drawWebcam, "#webcam");
    }
    rotate();
  }, state.interval * 1000);
}

function drawStations() {
  const s = section($("#stations"), "stations");
  if (!s) return;
  const shown = [0, 1, 2].map((i) => tileStation(i).id);
  const num = (...x) => h("td", { class: "num" }, value(...x));
  const colored = (v, color, digits = 0) => h("td", { class: "num" }, h("span", { class: color(v) }, value(v, "", digits)));
  s.body.append(h("table", {},
    h("thead", {}, h("tr", {}, h("th", {}, t("station")),
      column(t("altitude"), "m"), column(t("distance"), "km"), column(t("tempShort"), "°C"),
      column(t("wind"), "km/h"), column(t("gust"), "km/h"),
      summer() ? column(t("precipShort"), "mm") : column(t("snow"), "cm"))),
    h("tbody", {}, s.data.map((x) => (stale(x) ? withoutValues(x) : x)).map((x) => h("tr", { class: stale(x) ? "old" : "", "aria-current": shown.includes(x.id) ? "true" : null },
      h("td", { class: "name" }, stale(x) ? alarmTag(x) : null, x.name),
      num(x.altitude), num(x.distance, "", 1), colored(x.temp, tempScale, 1), colored(x.wind, windScale), colored(x.gust, windScale), summer() ? num(x.precip24, "", 1) : num(x.snow))))));
}

function drawSettings() {
  segment("#theme", ["auto", "light", "dark"].map((v) => [v, t(`theme.${v}`)]), window.brTheme.get(), (v) => {
    window.brTheme.set(v);
    drawSettings();
  });
  segment("#lang", [["de", "Deutsch"], ["en", "English"]], state.lang, async (v) => {
    state.lang = v;
    store.set("lang", v);
    await loadDict();
    draw();
  });
  segment("#interval", INTERVALS.map((v) => [v, `${v} s`]), state.interval, (v) => {
    state.interval = v;
    store.set("interval", v);
    drawSettings();
    rotate();
  });
  segment("#season", ["auto", "winter", "summer"].map((v) => [v, t(`season.${v}`)]), state.server?.season,
    (v) => loadSettings({ season: v }), !state.server);
  drawTileStations();
  drawUpdates();
  $("#sources").replaceChildren(h("ul", { class: "plain" }, ["bulletin", "warnings", "stations", "webcams"].map((k) => {
    const part = state.snapshot?.[k];
    const old = k === "bulletin" ? tooOld(part?.time, OLD_BULLETIN_H, AHEAD_BULLETIN_H)
      : tooOld(part?.time, k === "warnings" ? OLD_WARNINGS_H : OLD_STATION_H);
    const pause = k === "bulletin" && summer() && (old || !part?.ok); // expected, not a failure
    const status = part?.off ? t("off") : pause ? t("summerBreak") : !part?.ok ? badge("err", "alert", t("failed"))
      : old ? badge("warn", "clock-alert-outline", `${t("state.old")} · ${when(part.time)}`)
        : badge("ok", "check-circle", `${t("state.ok")} · ${when(part.time)}`);
    return h("li", { class: "row" }, h("span", {}, k === "webcams" ? t("webcams") : t(`source.${k}`)), h("span", { class: "badge" }, status));
  })));
}

/** One list per tile; the server keeps the selection for all screens (ADR 0022). */
function drawTileStations() {
  const box = $("#tile-stations");
  const options = stations().map((s) => [s.id, s.name]);
  // Rebuild only on a change: this would close a list that is open.
  const key = JSON.stringify([state.lang, options]);
  if (box.dataset.key !== key) {
    box.dataset.key = key;
    box.replaceChildren(...DEFAULT_STATIONS.map((_, i) => h("label", { class: "row" }, t("tile", { n: i + 1 }),
      h("select", { autocomplete: "off", onchange: (e) => loadSettings({ stations: state.stations.with(i, e.target.value) }) },
        options.map(([id, name]) => h("option", { value: id }, name))))));
  }
  $$("select", box).forEach((select, i) => {
    select.disabled = !state.server || !options.length;
    select.value = tileStation(i)?.id ?? "";
  });
  const now = state.server?.season === "auto" ? `${t("season.now", { season: t(`season.${season()}`) })} ` : "";
  $("#shared-state").textContent = !state.server ? t("update.unavailable") : now + (options.length ? "" : t("noData"));
}

/** Automatic updates run on the host (setup.sh autoupdate, ADR 0014 and 0015); the page only sets the switches. */
function drawUpdates() {
  const u = state.server;
  const locked = !u ? t("update.unavailable")
    : !/^\d+\.\d+\.\d+$/.test(state.version) ? t("update.dev")
      : !u.auto_update.host ? t("update.setup") : null;
  drawUpdate("#auto-update", "auto_update", locked, (host, time) => {
    if (host.result === "failed") return badge("warn", "alert", t("update.failed", { v: host.version ?? "" }));
    if (host.result === "no-space") return badge("warn", "alert", t("update.noSpace", time));
    if (host.result === "unknown") return badge("warn", "alert", t("update.noAnswer", time));
    return `${t("update.on")} ${t("update.checked", time)}`;
  }, t("update.off"));
  const unsupported = !locked && [null, "unsupported"].includes(u.os_update.host?.result ?? null);
  drawUpdate("#os-update", "os_update", locked ? "" : unsupported ? t("os.unsupported") : null, (host, time) => {
    if (host.result === "failed") return badge("warn", "alert", t("os.failed", time));
    if (host.reboot) return badge("warn", "alert", t("os.reboot"));
    if (host.result === "no-space") return badge("warn", "alert", t("update.noSpace", time));
    if (host.result === "unknown") return badge("warn", "alert", t("update.noAnswer", time));
    return `${t("os.on")} ${t("update.checked", time)}`;
  }, t("os.off"));
}

/** locked: why the switch has no effect, or null. A locked switch shows "off": nothing happens. */
function drawUpdate(selector, name, locked, status, offText) {
  const part = state.server?.[name];
  const on = locked === null && part.on;
  segment(selector, [[false, t("off")], [true, t("on")]], on, (v) => loadSettings({ [name]: v }), locked !== null);
  const text = locked ?? (on ? status(part.host, { time: when(part.host.time) }) : offText);
  const line = $(`${selector}-state`);
  line.classList.toggle("with-icon", Array.isArray(text));
  line.replaceChildren(...[text].flat());
}

let changes = 0;
/** Read the settings of the server, or change them. An answer from before the last change is dropped. */
async function loadSettings(change) {
  if (change) changes += 1;
  const asked = changes;
  const options = change && { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(change) };
  const found = await getJson("api/settings", options).catch(() => null);
  if (asked !== changes) return;
  state.server = found;
  if (found) { // without an answer the last selection stays
    state.stations = found.stations ?? DEFAULT_STATIONS;
    state.season = found.season ?? "auto";
  }
  if (change || $("#settings").open) draw();
}

function segment(selector, options, current, pick, disabled = false) {
  const box = $(selector);
  const focused = box.contains(document.activeElement);
  box.replaceChildren(...options.map(([v, label]) =>
    h("button", { type: "button", "aria-pressed": String(v === current), disabled, onclick: () => pick(v) }, label)));
  if (focused) $('[aria-pressed="true"]', box)?.focus();
}

/** An error in one card must not stop the others, and must not leave old values (ADR 0010). */
function safely(drawing, selector) {
  try {
    drawing();
  } catch (error) {
    console.error(error);
    for (const body of $$(`${selector} .body`)) body.replaceChildren(h("p", { class: "muted" }, t("noData")));
  }
}

function hideLogo() {
  $("#logo").hidden = true;
  $("#logo").removeAttribute("src");
}

function draw() {
  document.documentElement.lang = state.lang;
  const view = season();
  const changed = document.documentElement.dataset.season !== view;
  document.documentElement.dataset.season = view; // style.css: the layout
  $("#bulletin").hidden = summer();
  $("#warnings").hidden = !summer();
  $("#h-snow").dataset.t = summer() ? "rainfall" : "snowHeights";
  if (changed) $(`${summer() ? "#bulletin" : "#warnings"} .body`).replaceChildren(); // no hidden old data
  for (const node of $$("[data-t]")) node.textContent = t(node.dataset.t);
  for (const node of $$("[data-label]")) {
    node.setAttribute("aria-label", t(node.dataset.label));
    if (node.tagName === "BUTTON") node.title = t(node.dataset.label);
  }
  $("#name").textContent = state.snapshot?.name ?? t("place"); // BRD_NAME (ADR 0020)
  const logo = $("#logo");
  const file = state.snapshot?.logo; // of the operator (ADR 0020)
  if (!file) hideLogo();
  else if (logo.getAttribute("src") !== file) logo.src = file;
  const hosts = [...new Set((state.snapshot?.webcams?.data ?? []).map((c) => c.source).filter(Boolean))];
  $("#credits").textContent = t("credits", { cams: [CAM_CREDITS, ...hosts].join(", ") });
  // Only on the screen of the device: everybody else has the address in the browser (ADR 0017).
  const address = kiosk && params.get("address");
  $("#address").textContent = address ? t("address", { url: address }) : "";
  $("#version").textContent = state.version ? t("version", { v: state.version }) : "";
  safely(drawState, "#state");
  if (summer()) safely(drawWarnings, "#warnings");
  else safely(drawBulletin, "#bulletin");
  safely(drawTiles, ".tile");
  safely(summer() ? drawRain : drawSnow, "#snow");
  safely(drawWebcam, "#webcam");
  safely(drawStations, "#stations");
  safely(drawSettings, "#settings");
  safely(scrollReport, summer() ? "#warnings" : "#bulletin");
}

/* ---------------------------------------------------------------- Loading */

async function getJson(url, options) {
  const r = await fetch(url, { ...options, cache: "no-cache", signal: AbortSignal.timeout(20_000) });
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  return r.json();
}

async function loadDict() {
  dict = await getJson(`i18n/${state.lang}.json`);
}

async function refresh() {
  // A new release is on the server: load the new page.
  const version = await getJson("version.json").then((v) => v.version, () => state.version);
  if (state.version && version !== state.version) {
    location.reload();
    return;
  }
  state.version = version;
  await loadSettings(); // somebody may have selected other stations on another screen
  try {
    state.snapshot = await getJson("data/snapshot.json");
    state.unreachable = false;
  } catch {
    state.unreachable = true;
  }
  // Also without new data: the age of the values has changed.
  draw();
  if (kiosk) document.title = `BR Dashboard · ${clock(Date.now())}`; // kiosk/kiosk.py watches it
}

$("#logo").addEventListener("load", (e) => { e.target.hidden = false; });
$("#logo").addEventListener("error", hideLogo);
for (const node of $$("[data-icon]")) node.append(icon(node.dataset.icon));
$("#open-settings").addEventListener("click", () => {
  $("#settings").showModal();
  loadSettings();
});
for (const node of $$("[data-close]")) node.addEventListener("click", () => node.closest("dialog").close());
for (const node of $$("dialog")) node.addEventListener("click", (e) => e.target === node && node.close());
// Renew the cookies: a browser deletes them COOKIE_DAYS after the last write.
for (const key of ["lang", "interval"]) {
  const saved = store.get(key);
  if (saved !== null) store.set(key, saved);
}

/** The display may start before the server: try again until the texts are there. */
async function start() {
  try {
    await loadDict();
  } catch {
    setTimeout(start, 5000);
    return;
  }
  setInterval(refresh, RELOAD_MS);
  rotate();
  await refresh();
}

/**
 * Wall display: everything on one screen, whatever its shape (ADR 0021). The page gets at least the
 * space of BASE and is scaled so that it fills the window; smaller windows scroll and are not scaled.
 */
const BASE = { landscape: [1920, 1080], portrait: [1080, 1920] };
const WIDE = 2.2; // width : height from which the cards stand in four columns, for example 21:9
const landscape = matchMedia("(min-width: 1500px) and (min-height: 850px) and (orientation: landscape)");
const portrait = matchMedia("(min-width: 850px) and (min-height: 1500px) and (orientation: portrait)");
function fitPage() {
  const root = document.documentElement;
  const upright = kiosk ? innerHeight > innerWidth : portrait.matches;
  const wall = !(kiosk || upright || landscape.matches) ? "" : upright ? "portrait" : "landscape";
  const [width, height] = BASE[wall] ?? [];
  const zoom = wall ? Math.min(innerWidth / width, innerHeight / height) : 1;
  if (wall) root.dataset.wall = wall;
  else delete root.dataset.wall;
  root.toggleAttribute("data-wide", wall === "landscape" && innerWidth / innerHeight >= WIDE);
  Object.assign(document.body.style, wall
    ? { zoom, width: `${innerWidth / zoom}px`, height: `${innerHeight / zoom}px` }
    : { zoom: "", width: "", height: "" });
  scrollReport();
}
window.addEventListener("resize", fitPage);
fitPage();
// Nobody may be there to close the settings.
let idle;
for (const type of ["click", "keydown"]) {
  document.addEventListener(type, () => {
    clearTimeout(idle);
    idle = setTimeout(() => $("#settings").close(), RELOAD_MS);
  });
}
start();

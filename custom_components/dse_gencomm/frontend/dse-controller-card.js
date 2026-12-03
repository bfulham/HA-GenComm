/*
 * DSE controller mimic card for the DSE GenComm integration.
 *
 * A faceplate for a DSE 7410 / 7420 MKII style controller: pageable LCD, status
 * LEDs, mode / start / transfer buttons. It finds the integration's entities
 * itself (no entity list needed).
 *
 *   type: custom:dse-controller-card
 *   # optional
 *   device_id: <device id>      # only needed with several controllers
 *   model: "7420 MKII"
 *   confirm: false              # set true to ask before start / stop / transfer
 *   entities:                   # optional overrides: key -> entity_id
 *     generator_on_load: binary_sensor.my_gen_breaker
 *     mains_on_load: binary_sensor.my_mains_breaker
 */

const PLATFORM = "dse_gencomm";

// Entity keys (suffix of each entity's unique_id) the card uses.
const KEYS = [
  "oil_pressure", "coolant_temperature", "oil_temperature", "fuel_level",
  "battery_voltage", "charge_alternator_voltage", "engine_speed",
  "generator_frequency", "generator_voltage_ln_1", "generator_voltage_ln_2",
  "generator_voltage_ln_3", "generator_voltage_ll_1", "generator_voltage_ll_2",
  "generator_voltage_ll_3", "generator_current_1", "generator_current_2",
  "generator_current_3", "generator_total_watts", "generator_pf",
  "generator_load_percent", "mains_frequency", "mains_voltage_ln_1",
  "mains_voltage_ln_2", "mains_voltage_ln_3", "mains_voltage_ll_1",
  "mains_voltage_ll_2", "mains_voltage_ll_3", "mains_current_1",
  "mains_current_2", "mains_current_3", "mains_total_watts", "engine_run_time",
  "engine_starts", "generator_energy", "fuel_used", "fuel_consumption",
  "time_to_maintenance", "active_alarm_count", "engine_running",
  "shutdown_alarm", "electrical_trip_alarm", "warning_alarm", "control_mode",
  "operating_mode", "button_start_engine", "button_mute_alarm",
  "button_lamp_test", "button_transfer_to_generator", "button_transfer_to_mains",
];

const MODE_NAMES = {
  stop: "Stop", auto: "Auto", manual: "Manual", test_on_load: "Test on load",
  auto_manual_restore: "Auto + manual restore", test_off_load: "Test off load",
  off: "Off", user_configuration: "Configuring",
};

// The faceplate is drawn in the coordinate space of the reference photo
// (bezel x 20..1060, y 135..905) so positions can be read straight off it.
const VB = { x: 20, y: 135, w: 1040, h: 770 };
const pct = (x0, y0, x1, y1) =>
  `left:${(((x0 - VB.x) / VB.w) * 100).toFixed(3)}%;top:${(((y0 - VB.y) / VB.h) * 100).toFixed(3)}%;` +
  `width:${(((x1 - x0) / VB.w) * 100).toFixed(3)}%;height:${(((y1 - y0) / VB.h) * 100).toFixed(3)}%`;

const RED = "#d8332a";
const hand = '<path d="M-5.5 2V-7a1.4 1.4 0 0 1 2.8 0V-1m0-6.5V-9.5a1.4 1.4 0 0 1 2.8 0V-1m0-6.5a1.4 1.4 0 0 1 2.8 0V0m0-4.5a1.4 1.4 0 0 1 2.8 0V3c0 4-2.6 7-6.4 7-2.8 0-4.6-1.2-6-3.4L-9 1.5c-.7-1.2.8-2.3 2-1.3L-5.5 2" fill="#f4f4f4" stroke="#222" stroke-width="1.1" stroke-linejoin="round" stroke-linecap="round" transform="scale(1.35)"/>';
const pylon = (c) => `<g stroke="${c}" stroke-width="1.7" fill="none" stroke-linecap="round" stroke-linejoin="round"><path d="M0-17 -7 15M0-17 7 15M-4-4h8M-6 6h12M-7 15h14M-9-9h18M0-17v-3"/><path d="M-4-4 5 6M4-4-5 6" stroke-width="1.1"/></g>`;
const cross = `<circle r="19.5" fill="none" stroke="${RED}" stroke-width="2.4"/><path d="M-13.8-13.8 13.8 13.8" stroke="${RED}" stroke-width="2.6" stroke-linecap="round"/>`;

// round hardware buttons along the bottom: centre x, then id
const KEYBTN = [
  { id: "stop", x: 183, label: "Stop / Reset" },
  { id: "manual", x: 328, label: "Manual mode" },
  { id: "tomains", x: 473, label: "Transfer to mains" },
  { id: "auto", x: 614, label: "Auto mode" },
  { id: "togen", x: 758, label: "Transfer to generator" },
  { id: "start", x: 905, label: "Start" },
];
const BTN_Y = 780;
const BTN_R = 35;

function keyFace(id) {
  const light = `<circle r="${BTN_R}" fill="url(#gLight)" stroke="#8d8d8d" stroke-width="1.2"/>`;
  switch (id) {
    case "stop":
      return `<circle r="${BTN_R}" fill="url(#gRed)" stroke="#7a1511" stroke-width="1.2"/><circle r="15" fill="none" stroke="#fff" stroke-width="5.5"/>`;
    case "start":
      return `<circle r="${BTN_R}" fill="url(#gGreen)" stroke="#0b4a22" stroke-width="1.2"/><rect x="-3" y="-15" width="6" height="30" rx="1.2" fill="#fff"/>`;
    case "manual":
      return `${light}<g transform="translate(0 -1)">${hand}</g>`;
    case "auto":
      return `${light}<rect x="-26" y="-9" width="52" height="18" rx="5" fill="#fafafa" stroke="#222" stroke-width="1.6"/><text y="4.6" text-anchor="middle" font-size="13" font-weight="800" fill="#222" font-family="Arial,sans-serif">AUTO</text>`;
    case "tomains":
      return `${light}${pylon("#2a2a2a")}${cross}`;
    case "togen":
      return `${light}<path d="M-14-11 0 0-14 11zM14-11 0 0 14 11z" fill="#2a2a2a"/>${cross}`;
    default:
      return "";
  }
}

const STYLE = `
:host { display: block; }
ha-card { background: transparent; box-shadow: none; border: none; }
.wrap { container-type: inline-size; width: 100%; max-width: 720px; margin: 0 auto; }
.panel { position: relative; width: 100%; aspect-ratio: ${VB.w} / ${VB.h}; font-size: calc(100cqw / 52);
  user-select: none; -webkit-user-select: none; color: #ddd; }
svg.face { position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible; }
svg.face [data-act], svg.face [data-nav] { cursor: pointer; }
svg.face .press:active { transform: translateY(1.5px); }
svg.face [data-act].off { opacity: .45; cursor: not-allowed; }
.led { fill: #262626; stroke: #3d3d3d; stroke-width: 1; transition: fill .15s; }
.led.on.g { fill: #35ff6e; filter: drop-shadow(0 0 4px #35ff6e); stroke: #aaffc4; }
.led.on.r { fill: #ff4040; filter: drop-shadow(0 0 4px #ff2020); stroke: #ffb0b0; }
.led.blink.on { animation: blink 1s steps(2, start) infinite; }
@keyframes blink { 50% { opacity: .2; } }
.lcd { position: absolute; overflow: hidden; border-radius: .2em; padding: .35em .5em .3em;
  display: flex; flex-direction: column; box-sizing: border-box; color: #07330f;
  background: radial-gradient(130% 120% at 50% 40%, #19dd48 0%, #0ccb38 55%, #09a82e 100%);
  font-family: "DejaVu Sans Mono", "Lucida Console", "Courier New", monospace;
  box-shadow: inset 0 0 .7em rgba(0,60,10,.55); }
.lcd.dim { filter: brightness(.35) saturate(.6); }
.lcd .title { text-align: center; font-weight: 700; font-size: 1.12em; line-height: 1.2;
  border-bottom: .12em solid #07330f; padding-bottom: .12em; white-space: nowrap; overflow: hidden; }
.lcd .rows { flex: 1; display: grid; grid-template-rows: repeat(3, 1fr); align-items: center; }
.lcd .row { display: flex; align-items: baseline; justify-content: space-between; gap: .4em; white-space: nowrap; }
.lcd .row .l { font-size: 1.05em; }
.lcd .row .v { font-size: 1.75em; font-weight: 800; letter-spacing: -.02em; }
.lcd .row .u { font-size: .9em; margin-left: .15em; font-weight: 600; }
.lcd .row.txt .l { font-size: 1.1em; overflow: hidden; text-overflow: ellipsis; }
.lcd .row.alarm { color: #5a0707; }
.lcd .row.pager { font-size: .8em; }
.lcd .foot { position: absolute; right: .45em; top: .3em; font-size: .7em; opacity: .8; }
`;

class DseControllerCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._page = 0;
    this._scroll = 0;
    this._map = null;
    this._mapAt = 0;
    this._loading = false;
    this._lastAlarms = 0;
    this._flashTimer = null;
  }

  static getStubConfig() { return {}; }
  static getConfigElement() { return document.createElement("dse-controller-card-editor"); }
  getCardSize() { return 8; }

  setConfig(config) {
    this._config = { confirm: false, model: "7420 MKII", entities: {}, ...config };
    this._build();
    this._update();
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._map || (!Object.keys(this._map).length && Date.now() - this._mapAt > 30000)) {
      this._loadMap();
    }
    this._update();
  }

  // ---------------------------------------------------------------- entities
  async _loadMap() {
    if (this._loading || !this._hass) return;
    this._loading = true;
    try {
      const list = await this._hass.callWS({ type: "config/entity_registry/list" });
      let mine = list.filter((e) => e.platform === PLATFORM);
      const dev = this._config && this._config.device_id;
      if (dev) mine = mine.filter((e) => e.device_id === dev);
      else if (mine.length) {
        const first = mine[0].device_id;
        mine = mine.filter((e) => e.device_id === first);
      }
      const map = {};
      for (const e of mine) {
        for (const key of KEYS) {
          if (e.unique_id && e.unique_id.endsWith("_" + key)) map[key] = e.entity_id;
        }
      }
      this._map = map;
    } catch (err) {
      this._map = {};
    }
    this._mapAt = Date.now();
    this._loading = false;
    this._update();
  }

  _id(key) {
    return (this._config.entities && this._config.entities[key]) || (this._map && this._map[key]) || null;
  }
  _st(key) { const id = this._id(key); return id && this._hass ? this._hass.states[id] : undefined; }
  _has(key) { const s = this._st(key); return !!s && s.state !== "unavailable" && s.state !== "unknown"; }
  _num(key) { return this._has(key) ? parseFloat(this._st(key).state) : null; }
  _on(key) { const s = this._st(key); return !!s && s.state === "on"; }
  // row builder: {l: label, v: value, u: unit}
  _r(label, key, digits, unit, scale = 1) {
    const n = this._num(key);
    return { l: label, v: n === null || Number.isNaN(n) ? "---" : (n * scale).toFixed(digits), u: unit };
  }
  _mode() {
    const s = this._st("operating_mode") || this._st("control_mode");
    return s && s.state !== "unavailable" && s.state !== "unknown" ? s.state : null;
  }

  // -------------------------------------------------------------------- pages
  // Each page shows three rows at a time (as the real display does); up / down scrolls.
  _pages() {
    const mode = this._mode();
    const attrs = (this._st("active_alarm_count") || { attributes: {} }).attributes;
    const alarms = attrs.alarms || [];
    const count = this._num("active_alarm_count") || 0;
    const running = this._on("engine_running");
    const P = [];
    P.push({ title: "Status", rows: [
      { l: "Mode", t: mode ? MODE_NAMES[mode] || mode : "---" },
      { l: "Engine", t: this._st("engine_running") ? (running ? "Running" : "Stopped") : "---" },
      { l: "Alarms", t: count ? `${count} active` : "None" },
    ] });
    P.push({ title: "Generator Voltage", rows: [
      this._r("L1-L2", "generator_voltage_ll_1", 0, "V"),
      this._r("L2-L3", "generator_voltage_ll_2", 0, "V"),
      this._r("L3-L1", "generator_voltage_ll_3", 0, "V"),
    ] });
    P.push({ title: "Generator Voltage", rows: [
      this._r("L1-N", "generator_voltage_ln_1", 0, "V"),
      this._r("L2-N", "generator_voltage_ln_2", 0, "V"),
      this._r("L3-N", "generator_voltage_ln_3", 0, "V"),
    ] });
    P.push({ title: "Generator", rows: [
      this._r("Frequency", "generator_frequency", 1, "Hz"),
      this._r("Power", "generator_total_watts", 1, "kW", 0.001),
      this._r("Power factor", "generator_pf", 2, ""),
    ] });
    P.push({ title: "Generator Current", rows: [
      this._r("L1", "generator_current_1", 1, "A"),
      this._r("L2", "generator_current_2", 1, "A"),
      this._r("L3", "generator_current_3", 1, "A"),
    ] });
    P.push({ title: "Engine", rows: [
      this._r("Oil pressure", "oil_pressure", 0, "kPa"),
      this._r("Coolant", "coolant_temperature", 0, "°C"),
      this._r("Speed", "engine_speed", 0, "RPM"),
    ] });
    P.push({ title: "Battery & Fuel", rows: [
      this._r("Battery", "battery_voltage", 1, "V"),
      this._r("Fuel level", "fuel_level", 0, "%"),
      this._r("Load", "generator_load_percent", 1, "%"),
    ] });
    if (this._has("mains_voltage_ll_1") || this._has("mains_frequency")) {
      P.push({ title: "Mains Voltage", rows: [
        this._r("L1-L2", "mains_voltage_ll_1", 0, "V"),
        this._r("L2-L3", "mains_voltage_ll_2", 0, "V"),
        this._r("L3-L1", "mains_voltage_ll_3", 0, "V"),
      ] });
      P.push({ title: "Mains", rows: [
        this._r("Frequency", "mains_frequency", 1, "Hz"),
        this._r("Power", "mains_total_watts", 1, "kW", 0.001),
        this._r("L1-N", "mains_voltage_ln_1", 0, "V"),
      ] });
    }
    P.push({ title: "Maintenance", rows: [
      this._r("Run time", "engine_run_time", 1, "h"),
      this._r("Starts", "engine_starts", 0, ""),
      this._r("Next service", "time_to_maintenance", 0, "h"),
    ] });
    P.push({ title: "Alarms", alarm: true,
      rows: alarms.length ? alarms.map((a) => ({ l: a, t: "", alarm: true })) : [{ l: "No active alarms", t: "" }] });
    return P;
  }

  // ------------------------------------------------------------------- build
  _build() {
    const led = (id, x, y, colour, r = 7) =>
      `<circle class="led ${colour}" id="${id}" cx="${x}" cy="${y}" r="${r}"/>`;
    const dot = (x, y) => `<circle cx="${x}" cy="${y}" r="4.5" fill="#f0f0f0"/>`;
    const nav = (n, x, y, inner) => `
      <g data-nav="${n}" class="press"><title>${n}</title>
        <circle cx="${x}" cy="${y}" r="${n === "tick" ? 23 : 25}" fill="${n === "tick" ? "url(#gLight)" : "url(#gDark)"}" stroke="${n === "tick" ? "#777" : "#050505"}" stroke-width="1.5"/>
        ${inner}</g>`;
    const tri = (d) => `<path d="${d}" fill="#f0f0f0"/>`;
    const keys = KEYBTN.map((k) => `
      <g transform="translate(${k.x} ${BTN_Y})"><g data-act="${k.id}" class="press"><title>${k.label}</title>
        <circle r="${BTN_R + 6}" fill="#0a0a0a"/>${keyFace(k.id)}</g></g>`).join("");
    const soft = (i, label) => {
      const y0 = [342, 378, 421, 465][i];
      const y1 = [374, 418, 461, 505][i];
      return `<g ${label.act ? `data-act="${label.act}" class="press"` : ""}>
        <rect x="752" y="${y0}" width="168" height="${y1 - y0}" fill="#d4d8d2" stroke="#101010" stroke-width="1.5"/>
        <text x="836" y="${(y0 + y1) / 2 + 5}" text-anchor="middle" font-size="15" font-weight="700" fill="#2b2f2b" font-family="Arial,sans-serif" id="soft${i}">${label.t}</text></g>`;
    };
    const model = this._config.model || "7420 MKII";

    this.shadowRoot.innerHTML = `
      <style>${STYLE}</style>
      <ha-card><div class="wrap"><div class="panel">
        <svg class="face" viewBox="${VB.x} ${VB.y} ${VB.w} ${VB.h}" xmlns="http://www.w3.org/2000/svg">
          <defs>
            <linearGradient id="gBez" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2b2b2d"/><stop offset=".5" stop-color="#151516"/><stop offset="1" stop-color="#0c0c0d"/></linearGradient>
            <linearGradient id="gFace" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#202022"/><stop offset="1" stop-color="#161618"/></linearGradient>
            <radialGradient id="gDark" cx=".4" cy=".3" r=".9"><stop offset="0" stop-color="#3c3c3f"/><stop offset="1" stop-color="#121213"/></radialGradient>
            <radialGradient id="gLight" cx=".4" cy=".3" r=".9"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#cfcfcf"/></radialGradient>
            <radialGradient id="gRed" cx=".4" cy=".3" r=".9"><stop offset="0" stop-color="#ff6a5c"/><stop offset="1" stop-color="#c8231b"/></radialGradient>
            <radialGradient id="gGreen" cx=".4" cy=".3" r=".9"><stop offset="0" stop-color="#2fc46a"/><stop offset="1" stop-color="#0b7a38"/></radialGradient>
          </defs>
          <rect x="22" y="137" width="1036" height="766" rx="68" fill="url(#gBez)" stroke="#3a3a3d" stroke-width="2.5"/>
          <rect x="64" y="194" width="962" height="658" rx="22" fill="url(#gFace)" stroke="#2c2c2f" stroke-width="2"/>

          <!-- navigation cluster -->
          ${nav("up", 187, 322, tri("M187 312l9 14h-18z"))}
          ${nav("left", 122, 387, tri("M112 387l14-9v18z"))}
          ${nav("right", 252, 387, tri("M262 387l-14-9v18z"))}
          ${nav("down", 187, 452, tri("M187 462l9-14h-18z"))}
          ${nav("tick", 187, 387, `<path d="M175 388l8 8 14-17" fill="none" stroke="#222" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"/>`)}

          <!-- display housing -->
          <rect x="308" y="240" width="652" height="290" rx="14" fill="#070707" stroke="#303033" stroke-width="2"/>
          <rect x="318" y="250" width="632" height="270" rx="8" fill="#0d0d0e"/>
          <rect x="348" y="266" width="572" height="44" fill="#1a1a1c"/>
          <rect x="388" y="271" width="28" height="22" fill="none" stroke="#bbb" stroke-width="1.5"/>
          <text x="402" y="303" text-anchor="middle" font-size="12" font-weight="800" fill="#ddd" font-family="Arial,sans-serif">DSE</text>
          <text x="555" y="302" text-anchor="middle" font-size="18" font-weight="700" fill="#cfe3c4" font-family="Arial,sans-serif">DEEP SEA ELECTRONICS</text>
          <text x="803" y="302" text-anchor="middle" font-size="18" font-weight="700" fill="#e2e2e2" font-family="Arial,sans-serif">DSE${this._esc(model.replace(/^DSE/i, ""))}</text>
          ${[356, 398, 440, 482].map((y, i) => (i === 3 ? led("led-alarm", 725, y, "r", 6.5) : `<circle class="led" cx="725" cy="${y}" r="6.5"/>`)).join("")}
          ${soft(0, { t: "MUTE", act: "mute" })}${soft(1, { t: "LAMP TEST", act: "lamp" })}${soft(2, { t: "" })}${soft(3, { t: "" })}

          <!-- mimic diagram -->
          <g data-mimic="mains"><circle cx="182" cy="632" r="31" fill="url(#gDark)" stroke="#050505" stroke-width="2"/>
            <g transform="translate(182 632) scale(1.35)">${pylon("#f0f0f0")}</g><circle id="ring-mains" class="ring" cx="182" cy="632" r="31" fill="none" stroke="transparent" stroke-width="3"/></g>
          <g fill="#f4f4f4"><path d="M487 637h112v-8h-112zM502 629v-24h10v24zM520 629v-30h14v30zM540 629v-34h8v34zM552 629v-26h10v26zM572 629v-20h12v20zM522 590q4-7 8 0z"/></g>
          <path d="M543 686V640" stroke="#f0f0f0" stroke-width="2.5"/>
          <g id="gen-icon"><circle cx="905" cy="632" r="31" fill="#101011" stroke="#f0f0f0" stroke-width="2"/>
            <path d="M890 633q7.5-14 15 0t15 0" fill="none" stroke="#f0f0f0" stroke-width="2.4" stroke-linecap="round"/></g>
          <path d="M205 686H342M379 686H706M742 686H886" stroke="#f0f0f0" stroke-width="2.5"/>
          ${[205, 342, 379, 706, 742, 886].map((x) => dot(x, 686)).join("")}
          ${led("led-mload", 360, 686, "g", 7)}${led("led-gload", 725, 686, "g", 7)}${led("led-gen", 906, 686, "g", 7)}

          <!-- mode LEDs above the hardware keys -->
          ${led("led-stop", 215, 735, "r", 7)}${led("led-manual", 358, 740, "g", 7)}${led("led-auto", 648, 742, "g", 7)}

          ${keys}
        </svg>
        <div class="lcd" id="lcd" style="${pct(347, 334, 690, 505)}">
          <div class="title" id="t"></div>
          <div class="rows" id="rows"></div>
          <div class="foot" id="foot"></div>
        </div>
      </div></div></ha-card>`;

    const root = this.shadowRoot;
    root.querySelectorAll("[data-act]").forEach((el) => el.addEventListener("click", () => this._act(el.dataset.act)));
    root.querySelectorAll("[data-nav]").forEach((el) => el.addEventListener("click", () => this._nav(el.dataset.nav)));
  }

  // ------------------------------------------------------------------ update
  _setLed(id, on, blink = false) {
    const el = this.shadowRoot.getElementById(id);
    if (!el) return;
    el.classList.toggle("on", !!on);
    el.classList.toggle("blink", !!on && blink);
  }

  _update() {
    if (!this._config || !this._hass || !this.shadowRoot.getElementById("lcd")) return;
    const root = this.shadowRoot;
    const pages = this._pages();
    const count = this._num("active_alarm_count") || 0;
    if (count > 0 && this._lastAlarms === 0) this._page = pages.findIndex((p) => p.alarm);
    this._lastAlarms = count;
    if (this._page >= pages.length) this._page = 0;
    const page = pages[this._page];

    const maxScroll = Math.max(0, page.rows.length - 3);
    this._scroll = Math.min(this._scroll, maxScroll);
    const rows = page.rows.slice(this._scroll, this._scroll + 3);
    root.getElementById("t").textContent = page.title;
    root.getElementById("rows").innerHTML = rows
      .map((r) => r.t !== undefined
        ? `<div class="row txt ${r.alarm ? "alarm" : ""}"><span class="l">${this._esc(r.l)}</span><span class="v" style="font-size:1.3em">${this._esc(r.t)}</span></div>`
        : `<div class="row"><span class="l">${this._esc(r.l)}</span><span><span class="v">${this._esc(r.v)}</span><span class="u">${this._esc(r.u)}</span></span></div>`)
      .join("");
    const noData = !this._map || !Object.keys(this._map).length;
    root.getElementById("lcd").classList.toggle("dim", noData);
    if (!this._flashTimer) {
      root.getElementById("foot").textContent = noData ? "No DSE data" : `${this._page + 1}/${pages.length}${maxScroll ? " ▲▼" : ""}`;
    }

    const mode = this._mode();
    this._setLed("led-stop", mode === "stop");
    this._setLed("led-manual", mode === "manual" || mode === "test_on_load" || mode === "test_off_load");
    this._setLed("led-auto", mode === "auto" || mode === "auto_manual_restore");

    const trip = this._on("shutdown_alarm") || this._on("electrical_trip_alarm");
    const warn = this._on("warning_alarm");
    this._setLed("led-alarm", trip || warn || count > 0, !trip);
    const soft3 = root.getElementById("soft3");
    if (soft3) soft3.textContent = count > 0 ? `ALARM ${count}` : "";

    const genV = this._num("generator_voltage_ln_1");
    const genF = this._num("generator_frequency");
    this._setLed("led-gen", this._on("engine_running") && genV !== null && genV > 50 && genF !== null && genF > 20);
    this._setLed("led-mload", this._on("mains_on_load"));
    this._setLed("led-gload", this._on("generator_on_load"));
    const mainsV = this._num("mains_voltage_ln_1");
    const ring = root.getElementById("ring-mains");
    if (ring) ring.setAttribute("stroke", mainsV !== null && mainsV > 50 ? "#35ff6e" : "transparent");

    const need = { stop: "operating_mode", manual: "operating_mode", auto: "operating_mode", start: "button_start_engine",
      mute: "button_mute_alarm", lamp: "button_lamp_test", togen: "button_transfer_to_generator", tomains: "button_transfer_to_mains" };
    root.querySelectorAll("[data-act]").forEach((el) => el.classList.toggle("off", !this._id(need[el.dataset.act])));
  }

  _esc(s) { return String(s).replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c])); }

  _flash(msg) {
    const foot = this.shadowRoot.getElementById("foot");
    foot.textContent = msg;
    clearTimeout(this._flashTimer);
    this._flashTimer = setTimeout(() => { this._flashTimer = null; this._update(); }, 3000);
  }

  // ----------------------------------------------------------------- actions
  _nav(dir) {
    const n = this._pages().length;
    if (dir === "left") { this._page = (this._page + n - 1) % n; this._scroll = 0; }
    else if (dir === "right") { this._page = (this._page + 1) % n; this._scroll = 0; }
    else if (dir === "up") this._scroll = Math.max(0, this._scroll - 1);
    else if (dir === "down") this._scroll += 1;
    else if (dir === "tick") { this._page = 0; this._scroll = 0; }
    this._update();
  }

  _act(act) {
    const call = (domain, service, data) => this._hass.callService(domain, service, data);
    const press = (key) => {
      const id = this._id(key);
      if (!id) return this._flash("Enable control entities");
      call("button", "press", { entity_id: id });
    };
    const mode = (option) => {
      const id = this._id("operating_mode");
      if (!id) return this._flash("Enable control entities");
      call("select", "select_option", { entity_id: id, option });
    };
    const guarded = { stop: "stop the generator / select Stop", manual: "select Manual mode", auto: "select Auto mode",
      start: "start the engine", togen: "transfer the load to the generator", tomains: "transfer the load to the mains" };
    const needKey = { start: "button_start_engine", togen: "button_transfer_to_generator", tomains: "button_transfer_to_mains" };
    if (this._config.confirm && guarded[act] && this._id(needKey[act] || "operating_mode")) {
      if (!window.confirm(`Are you sure you want to ${guarded[act]}?`)) return;
    }
    switch (act) {
      case "stop": return mode("stop");
      case "manual": return mode("manual");
      case "auto": return mode("auto");
      case "start": return press("button_start_engine");
      case "mute": return press("button_mute_alarm");
      case "lamp": return press("button_lamp_test");
      case "togen": return press("button_transfer_to_generator");
      case "tomains": return press("button_transfer_to_mains");
      default: return undefined;
    }
  }
}

class DseControllerCardEditor extends HTMLElement {
  setConfig(config) { this._config = config; this._render(); }
  set hass(hass) { this._hass = hass; this._render(); }
  _render() {
    if (!this._hass || !this._config) return;
    if (!this._form) {
      this._form = document.createElement("ha-form");
      this._form.computeLabel = (s) => ({ device_id: "Controller (optional, if you have several)", model: "Model label", confirm: "Ask before start / stop / transfer" }[s.name] || s.name);
      this._form.addEventListener("value-changed", (ev) =>
        this.dispatchEvent(new CustomEvent("config-changed", { detail: { config: { ...this._config, ...ev.detail.value } }, bubbles: true, composed: true })));
      this.appendChild(this._form);
    }
    this._form.hass = this._hass;
    this._form.data = { model: "7420 MKII", confirm: false, ...this._config };
    this._form.schema = [
      { name: "device_id", selector: { device: { integration: PLATFORM } } },
      { name: "model", selector: { text: {} } },
      { name: "confirm", selector: { boolean: {} } },
    ];
  }
}

customElements.define("dse-controller-card", DseControllerCard);
customElements.define("dse-controller-card-editor", DseControllerCardEditor);
window.customCards = window.customCards || [];
window.customCards.push({
  type: "dse-controller-card",
  name: "DSE controller mimic",
  description: "Front-panel mimic of a DSE 7410 / 7420 MKII controller for the DSE GenComm integration.",
});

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
 *   confirm: true               # ask before start / stop / transfer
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

const ICONS = {
  stop: '<rect x="7" y="7" width="10" height="10" rx="1" fill="currentColor"/>',
  manual:
    '<path d="M8 12V6.5a1.2 1.2 0 0 1 2.4 0V11m0-5.5V4.7a1.2 1.2 0 0 1 2.4 0V11m0-5a1.2 1.2 0 0 1 2.4 0v5.5m0-3.7a1.2 1.2 0 0 1 2.4 0V14c0 3.3-2.2 5.5-5.2 5.5-2.2 0-3.6-1-4.8-2.8L6 13.5c-.6-1 .6-2 1.6-1.2L8 13" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/>',
  auto:
    '<path d="M18.5 12a6.5 6.5 0 1 1-2-4.7M18.5 5v3.8h-3.8" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/><text x="12" y="15.2" text-anchor="middle" font-size="8.5" font-weight="700" fill="currentColor">A</text>',
  start:
    '<path d="M12 4.5v7" stroke="currentColor" stroke-width="2" stroke-linecap="round"/><path d="M7.3 7.6a6.6 6.6 0 1 0 9.4 0" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>',
  mute:
    '<path d="M4.5 9.5h3l4-3.3v11.6l-4-3.3h-3z" fill="currentColor"/><path d="M15 9.2a4 4 0 0 1 0 5.6M17.4 7a7 7 0 0 1 0 10" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/><path d="M4 4l16 16" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>',
  lamp:
    '<path d="M12 4.2a5.2 5.2 0 0 0-3 9.5c.6.5.9 1.1.9 1.8h4.2c0-.7.3-1.3.9-1.8A5.2 5.2 0 0 0 12 4.2z" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/><path d="M9.8 17.8h4.4M10.6 20h2.8" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>',
  togen:
    '<circle cx="12" cy="9.5" r="5" fill="none" stroke="currentColor" stroke-width="1.5"/><text x="12" y="12" text-anchor="middle" font-size="7" font-weight="700" fill="currentColor">G</text><path d="M12 14.5v3m-3.5 0h7m-5 0 2.5 3 2.5-3" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/>',
  tomains:
    '<path d="M12 3.5v4m-4.5 0h9m-8 0L12 13l4.5-5.5M10 13h4m-2 0v3.5m-4 0h8" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/><path d="M12 18.5v-1m-2.2 2.8L12 18.5l2.2 2.8" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/>',
};

const BUTTONS = [
  { id: "stop", label: "Stop / Reset", led: "stop", cls: "stop" },
  { id: "manual", label: "Manual", led: "manual", cls: "" },
  { id: "auto", label: "Auto", led: "auto", cls: "" },
  { id: "start", label: "Start", led: null, cls: "start" },
  { id: "mute", label: "Mute / Lamp test", led: null, cls: "gap" },
  { id: "togen", label: "Transfer to generator", led: null, cls: "" },
  { id: "tomains", label: "Transfer to mains", led: null, cls: "" },
];

const STYLE = `
:host { display: block; }
ha-card { background: transparent; box-shadow: none; border: none; }
.wrap { container-type: inline-size; width: 100%; max-width: 640px; margin: 0 auto; }
.panel {
  font-size: 2.2cqw; position: relative; padding: 2.4em 2.4em 2.2em; border-radius: 1.2em;
  color: #d6d9de; font-family: "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  background:
    radial-gradient(120% 90% at 20% 0%, rgba(255,255,255,.07), transparent 55%),
    linear-gradient(160deg, #3b3f46 0%, #2a2d33 55%, #202226 100%);
  box-shadow: inset 0 0.1em 0.25em rgba(255,255,255,.18), inset 0 -0.2em 0.5em rgba(0,0,0,.45),
              0 0.5em 1.6em rgba(0,0,0,.45);
  user-select: none; -webkit-user-select: none;
}
.screw { position: absolute; width: 1.1em; height: 1.1em; border-radius: 50%;
  background: radial-gradient(circle at 35% 30%, #8d9199, #3a3d43 70%);
  box-shadow: inset 0 0 .15em rgba(0,0,0,.7), 0 .05em .1em rgba(255,255,255,.12); }
.screw::after { content: ""; position: absolute; left: 15%; right: 15%; top: 46%; height: 8%;
  background: #1c1e22; transform: rotate(35deg); }
.screw.tl { top: .7em; left: .7em; } .screw.tr { top: .7em; right: .7em; }
.screw.bl { bottom: .7em; left: .7em; } .screw.br { bottom: .7em; right: .7em; }

.top { display: flex; align-items: center; justify-content: space-between; margin-bottom: 1.1em; gap: 1em; flex-wrap: wrap; }
.model { white-space: nowrap; font-weight: 700; letter-spacing: .08em; font-size: 1.45em; color: #e9ecf0; }
.model small { font-weight: 500; font-size: .6em; letter-spacing: .2em; color: #9aa0a9; margin-left: .5em; }
.leds { display: flex; gap: .9em; }
.ledbox { display: flex; flex-direction: column; align-items: center; gap: .35em;
  font-size: .78em; color: #aeb3bb; text-align: center; line-height: 1.1; min-width: 4em; }
.led { width: 1.15em; height: 1.15em; border-radius: 50%; background: #17191c;
  box-shadow: inset 0 0 .2em #000, 0 0 0 .12em #3d4148; transition: background .2s, box-shadow .2s; }
.led.green.on { background: #4dff7a; box-shadow: 0 0 .9em #35e062, inset 0 0 .25em #b9ffd0, 0 0 0 .12em #3d4148; }
.led.red.on { background: #ff4747; box-shadow: 0 0 .9em #ff2b2b, inset 0 0 .25em #ffc0c0, 0 0 0 .12em #3d4148; }
.led.amber.on { background: #ffbf3a; box-shadow: 0 0 .9em #ffa800, inset 0 0 .25em #ffe6a8, 0 0 0 .12em #3d4148; }
.led.blink.on { animation: blink 1s steps(2, start) infinite; }
@keyframes blink { 50% { opacity: .25; } }

.mid { display: grid; grid-template-columns: 1fr 15em; gap: 1.6em; align-items: stretch; }
.bezel { display: flex; background: #121316; border-radius: .7em; padding: .7em;
  box-shadow: inset 0 .15em .5em #000, 0 .08em 0 rgba(255,255,255,.12); }
.lcd {
  position: relative; flex: 1; min-height: 14em; border-radius: .35em; overflow: hidden;
  padding: .55em .8em; display: flex; flex-direction: column;
  background: var(--dse-lcd-bg, linear-gradient(#0e2238, #0a1a2c));
  color: var(--dse-lcd-fg, #cfe8ff);
  font-family: "DejaVu Sans Mono", "Courier New", monospace; font-size: 1.12em; line-height: 1.32;
  text-shadow: 0 0 .35em rgba(120,190,255,.45);
  box-shadow: inset 0 0 1.4em rgba(0,0,0,.65);
}
.lcd::after { content: ""; position: absolute; inset: 0; pointer-events: none;
  background: repeating-linear-gradient(0deg, rgba(0,0,0,.14) 0 1px, transparent 1px 3px); }
.lcd-title { display: flex; justify-content: space-between; border-bottom: .1em solid currentColor;
  padding-bottom: .15em; margin-bottom: .25em; font-weight: 700; }
.lcd-rows { flex: 1; overflow: hidden; }
.row { display: flex; justify-content: space-between; white-space: nowrap; gap: 1em; }
.row .v { text-align: right; }
.row.alarm { color: #ffd37a; }
.lcd-foot { display: flex; justify-content: space-between; font-size: .8em; opacity: .75; min-height: 1.3em; }
.lcd.dim { filter: brightness(.45); }

.nav { display: grid; grid-template-columns: repeat(3, 1fr); grid-template-rows: repeat(3, 1fr);
  gap: .5em; align-self: center; aspect-ratio: 1 / 1; padding: .6em; border-radius: 50%;
  background: radial-gradient(circle at 50% 35%, #34373d, #1d1f23);
  box-shadow: inset 0 .1em .3em rgba(255,255,255,.12), 0 .1em .4em rgba(0,0,0,.5); }
.nav button { all: unset; cursor: pointer; display: flex; align-items: center; justify-content: center;
  color: #cdd1d8; border-radius: 50%; }
.nav button:active { background: rgba(255,255,255,.14); }
.nav button svg { width: 100%; height: 100%; }
.nav .up { grid-area: 1 / 2; } .nav .left { grid-area: 2 / 1; } .nav .tick { grid-area: 2 / 2;
  background: #3e4249; box-shadow: inset 0 .08em .15em rgba(255,255,255,.2), 0 .08em .2em #000; }
.nav .right { grid-area: 2 / 3; } .nav .down { grid-area: 3 / 2; }

.buttons { display: grid; grid-template-columns: repeat(7, 1fr); gap: 1em; margin-top: 1.7em; }
.btn { all: unset; box-sizing: border-box; cursor: pointer; display: flex; flex-direction: column;
  align-items: center; gap: .5em; }
.btn .cap { width: 100%; aspect-ratio: 1 / 1; border-radius: .7em; display: flex; align-items: center;
  justify-content: center; color: #e5e8ed;
  background: linear-gradient(#4a4e56, #33363c);
  box-shadow: inset 0 .1em .15em rgba(255,255,255,.25), inset 0 -.15em .3em rgba(0,0,0,.4),
              0 .22em 0 #17181b, 0 .4em .6em rgba(0,0,0,.5);
  transition: transform .06s, box-shadow .06s; }
.btn:active .cap { transform: translateY(.18em); box-shadow: inset 0 .1em .2em rgba(0,0,0,.5), 0 .04em 0 #17181b; }
.btn .cap svg { width: 62%; height: 62%; }
.btn.stop .cap { color: #ff7d7d; } .btn.start .cap { color: #7dffa0; }
.btn .lbl { font-size: .68em; text-align: center; color: #b4b9c1; line-height: 1.15; min-height: 2.3em; }
.btn .led { order: -1; width: .8em; height: .8em; }
.btn.noled .led { visibility: hidden; }
.btn.off { opacity: .4; cursor: not-allowed; }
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
    this._config = { confirm: true, model: "7420 MKII", entities: {}, ...config };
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
  _fmt(key, digits = 0, unit = "") {
    const n = this._num(key);
    if (n === null || Number.isNaN(n)) return "---";
    return n.toFixed(digits) + (unit ? " " + unit : "");
  }
  _trio(keys, digits, unit) {
    const parts = keys.map((k) => { const n = this._num(k); return n === null ? "---" : n.toFixed(digits); });
    return parts.join(" ") + (unit ? " " + unit : "");
  }
  _mode() {
    const s = this._st("operating_mode") || this._st("control_mode");
    return s && s.state !== "unavailable" && s.state !== "unknown" ? s.state : null;
  }

  // -------------------------------------------------------------------- pages
  _pages() {
    const mode = this._mode();
    const alarms = (this._st("active_alarm_count") || { attributes: {} }).attributes.alarms || [];
    const count = this._num("active_alarm_count") || 0;
    const pages = [];
    const running = this._on("engine_running");
    pages.push({
      id: "status", title: "Status",
      rows: [
        ["Mode", mode ? MODE_NAMES[mode] || mode : "---"],
        ["Engine", this._st("engine_running") ? (running ? "Running" : "Stopped") : "---"],
        ["Alarms", count ? `${count} active` : "None"],
        ["Battery", this._fmt("battery_voltage", 1, "V")],
        ["Fuel level", this._fmt("fuel_level", 0, "%")],
      ],
    });
    pages.push({
      id: "engine", title: "Engine",
      rows: [
        ["Oil pressure", this._fmt("oil_pressure", 0, "kPa")],
        ["Coolant temp", this._fmt("coolant_temperature", 0, "°C")],
        ["Engine speed", this._fmt("engine_speed", 0, "RPM")],
        ["Battery volts", this._fmt("battery_voltage", 1, "V")],
        ["Fuel level", this._fmt("fuel_level", 0, "%")],
        ["Oil temp", this._fmt("oil_temperature", 0, "°C")],
        ["Charge alt", this._fmt("charge_alternator_voltage", 1, "V")],
        ["Fuel use", this._fmt("fuel_consumption", 1, "L/h")],
      ].filter((r) => r[1] !== "---" || ["Oil pressure", "Coolant temp", "Engine speed", "Battery volts", "Fuel level"].includes(r[0])),
    });
    pages.push({
      id: "generator", title: "Generator",
      rows: [
        ["Frequency", this._fmt("generator_frequency", 1, "Hz")],
        ["L-N", this._trio(["generator_voltage_ln_1", "generator_voltage_ln_2", "generator_voltage_ln_3"], 0, "V")],
        ["L-L", this._trio(["generator_voltage_ll_1", "generator_voltage_ll_2", "generator_voltage_ll_3"], 0, "V")],
        ["Current", this._trio(["generator_current_1", "generator_current_2", "generator_current_3"], 1, "A")],
        ["Power", this._has("generator_total_watts") ? (this._num("generator_total_watts") / 1000).toFixed(1) + " kW" : "---"],
        ["Power factor", this._fmt("generator_pf", 2)],
        ["Load", this._fmt("generator_load_percent", 1, "%")],
      ],
    });
    if (this._has("mains_frequency") || this._has("mains_voltage_ln_1")) {
      pages.push({
        id: "mains", title: "Mains",
        rows: [
          ["Frequency", this._fmt("mains_frequency", 1, "Hz")],
          ["L-N", this._trio(["mains_voltage_ln_1", "mains_voltage_ln_2", "mains_voltage_ln_3"], 0, "V")],
          ["L-L", this._trio(["mains_voltage_ll_1", "mains_voltage_ll_2", "mains_voltage_ll_3"], 0, "V")],
          ["Current", this._trio(["mains_current_1", "mains_current_2", "mains_current_3"], 1, "A")],
          ["Power", this._has("mains_total_watts") ? (this._num("mains_total_watts") / 1000).toFixed(1) + " kW" : "---"],
        ],
      });
    }
    pages.push({
      id: "hours", title: "Maintenance",
      rows: [
        ["Run time", this._fmt("engine_run_time", 1, "h")],
        ["Starts", this._fmt("engine_starts", 0)],
        ["Energy", this._fmt("generator_energy", 1, "kWh")],
        ["Fuel used", this._fmt("fuel_used", 0, "L")],
        ["Next service", this._fmt("time_to_maintenance", 0, "h")],
      ],
    });
    pages.push({
      id: "alarms", title: "Alarms", alarm: true,
      rows: alarms.length ? alarms.map((a) => [a, ""]) : [["No alarms", ""]],
    });
    return pages;
  }

  // ------------------------------------------------------------------- build
  _build() {
    const btn = (b) => `
      <button class="btn ${b.cls} ${b.led ? "" : "noled"}" data-act="${b.id}" title="${b.label}">
        <span class="led ${b.id === "stop" ? "red" : "green"}" data-led="${b.led || ""}"></span>
        <span class="cap"><svg viewBox="0 0 24 24">${ICONS[b.id === "mute" ? "mute" : b.id] || ""}</svg></span>
        <span class="lbl">${b.label}</span>
      </button>`;
    const arrow = (d) => `<svg viewBox="0 0 24 24"><path d="${d}" fill="currentColor"/></svg>`;
    this.shadowRoot.innerHTML = `
      <style>${STYLE}</style>
      <ha-card><div class="wrap"><div class="panel">
        <i class="screw tl"></i><i class="screw tr"></i><i class="screw bl"></i><i class="screw br"></i>
        <div class="top">
          <div class="model">${this._config.model}<small>CONTROLLER</small></div>
          <div class="leds">
            <div class="ledbox"><span class="led red" id="led-alarm"></span>Alarm</div>
            <div class="ledbox"><span class="led green" id="led-mains"></span>Mains<br>available</div>
            <div class="ledbox"><span class="led green" id="led-gen"></span>Generator<br>available</div>
            <div class="ledbox"><span class="led green" id="led-mload"></span>Mains<br>on load</div>
            <div class="ledbox"><span class="led green" id="led-gload"></span>Gen<br>on load</div>
          </div>
        </div>
        <div class="mid">
          <div class="bezel"><div class="lcd" id="lcd">
            <div class="lcd-title"><span id="t"></span><span id="pg"></span></div>
            <div class="lcd-rows" id="rows"></div>
            <div class="lcd-foot"><span id="foot"></span><span id="mode"></span></div>
          </div></div>
          <div class="nav">
            <button class="up" data-nav="up">${arrow("M12 7l6 8H6z")}</button>
            <button class="left" data-nav="left">${arrow("M7 12l8-6v12z")}</button>
            <button class="tick" data-nav="tick">${arrow("M9.5 16.2 5.8 12.5l-1.4 1.4 5.1 5.1L20 8.5l-1.4-1.4z")}</button>
            <button class="right" data-nav="right">${arrow("M17 12l-8 6V6z")}</button>
            <button class="down" data-nav="down">${arrow("M12 17l6-8H6z")}</button>
          </div>
        </div>
        <div class="buttons">${BUTTONS.map(btn).join("")}</div>
      </div></div></ha-card>`;

    const root = this.shadowRoot;
    root.querySelectorAll("[data-act]").forEach((el) => el.addEventListener("click", () => this._act(el.dataset.act)));
    root.querySelectorAll("[data-nav]").forEach((el) => el.addEventListener("click", () => this._nav(el.dataset.nav)));
  }

  // ------------------------------------------------------------------ update
  _setLed(id, on, extra = "") {
    const el = this.shadowRoot.getElementById(id);
    if (!el) return;
    el.classList.toggle("on", !!on);
    el.classList.toggle("blink", extra === "blink");
    el.classList.remove("amber");
    if (extra === "amber") el.classList.add("amber");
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

    const visible = 6;
    const maxScroll = Math.max(0, page.rows.length - visible);
    this._scroll = Math.min(this._scroll, maxScroll);
    const rows = page.rows.slice(this._scroll, this._scroll + visible);
    root.getElementById("t").textContent = page.title;
    root.getElementById("pg").textContent = `${this._page + 1}/${pages.length}`;
    root.getElementById("rows").innerHTML = rows
      .map((r) => `<div class="row ${page.alarm && r[0] !== "No alarms" ? "alarm" : ""}"><span>${this._esc(r[0])}</span><span class="v">${this._esc(r[1])}</span></div>`)
      .join("");
    const noData = !this._map || !Object.keys(this._map).length;
    root.getElementById("lcd").classList.toggle("dim", noData);
    const mode = this._mode();
    if (!this._flashTimer) {
      root.getElementById("foot").textContent = noData ? "No DSE data" : maxScroll ? "▲▼ more" : "";
    }
    root.getElementById("mode").textContent = mode ? (MODE_NAMES[mode] || mode) : "";

    // LEDs
    const trip = this._on("shutdown_alarm") || this._on("electrical_trip_alarm");
    const warn = this._on("warning_alarm");
    this._setLed("led-alarm", trip || warn || count > 0, trip ? "" : "blink");
    const mainsV = this._num("mains_voltage_ln_1");
    this._setLed("led-mains", mainsV !== null && mainsV > 50);
    const genV = this._num("generator_voltage_ln_1");
    const genF = this._num("generator_frequency");
    this._setLed("led-gen", this._on("engine_running") && genV !== null && genV > 50 && genF !== null && genF > 20);
    this._setLed("led-mload", this._on("mains_on_load"));
    this._setLed("led-gload", this._on("generator_on_load"));

    root.querySelectorAll("[data-led]").forEach((el) => {
      if (el.dataset.led) el.classList.toggle("on", mode === el.dataset.led || (el.dataset.led === "manual" && mode === "test_on_load"));
    });

    // buttons that need a control entity are dimmed when it is not available
    const need = { stop: "operating_mode", manual: "operating_mode", auto: "operating_mode", start: "button_start_engine",
      mute: "button_mute_alarm", togen: "button_transfer_to_generator", tomains: "button_transfer_to_mains" };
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
    const pages = this._pages();
    const n = pages.length;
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
    if (this._config.confirm && guarded[act] && this._id({ start: "button_start_engine", togen: "button_transfer_to_generator",
        tomains: "button_transfer_to_mains" }[act] || "operating_mode")) {
      if (!window.confirm(`Are you sure you want to ${guarded[act]}?`)) return;
    }
    switch (act) {
      case "stop": return mode("stop");
      case "manual": return mode("manual");
      case "auto": return mode("auto");
      case "start": return press("button_start_engine");
      case "mute": return press("button_mute_alarm");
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
    this._form.data = { model: "7420 MKII", confirm: true, ...this._config };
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

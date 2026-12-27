/** Appliance status and quick information chips, shared by cards and sections. */
import { localize } from "./i18n.js";
import { formatScheduleTime, getSchedule } from "./schedule.js";

const UNAVAILABLE = new Set(["unknown", "unavailable"]);
const INACTIVE = new Set(["off", "idle", "standby"]);
const NO_ERRORS = new Set(["0", "e0", "none", "off", "", ...UNAVAILABLE]);
const COLORS = {
  blue: "var(--blue-color, #2196f3)",
  teal: "var(--teal-color, #009688)",
  violet: "var(--purple-color, #926bc7)",
  amber: "var(--amber-color, #ffc107)",
  red: "var(--red-color, #f44336)",
  green: "var(--green-color, #4caf50)",
  muted: "var(--secondary-text-color, #757575)",
};

function formatDuration(hass, minutes) {
  const locale = hass.locale?.language || hass.language || "en";
  const total = Math.round(minutes);
  const hours = Math.floor(total / 60);
  const remainder = total % 60;
  const parts = [];
  if (hours) {
    parts.push(new Intl.NumberFormat(locale, { style: "unit", unit: "hour", unitDisplay: "narrow" }).format(hours));
  }
  if (remainder || !hours) {
    parts.push(new Intl.NumberFormat(locale, { style: "unit", unit: "minute", unitDisplay: "narrow" }).format(remainder));
  }
  return parts.join(" ");
}

function formatState(hass, state) {
  if (!state) {
    return hass.localize?.("state.default.unavailable") || "Unavailable";
  }
  const minutes = Number(state.state);
  if (state.attributes.unit_of_measurement === "min" && Number.isFinite(minutes) && minutes >= 0) {
    return formatDuration(hass, minutes);
  }
  return hass.formatEntityState
    ? hass.formatEntityState(state)
    : [state.state, state.attributes.unit_of_measurement].filter(Boolean).join(" ");
}

function statusColor(state, error) {
  const value = state?.state.toLowerCase();
  if (!value || UNAVAILABLE.has(value)) {
    return "muted";
  }
  if (error && !NO_ERRORS.has(error.state.toLowerCase())) {
    return "red";
  }
  if (!value || UNAVAILABLE.has(value) || INACTIVE.has(value)) {
    return "muted";
  }
  if (value.includes("pause") || value.includes("delay")) {
    return "amber";
  }
  return value.includes("finish") || value.includes("complete") ? "green" : "blue";
}

function iconElement(icon) {
  const element = document.createElement("ha-icon");
  element.setAttribute("icon", icon);
  element.setAttribute("aria-hidden", "true");
  return element;
}

class CandyOverviewCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    const style = document.createElement("style");
    style.textContent = `
      :host { display: block; color: var(--primary-text-color); }
      ha-card {
        --ha-card-border-radius: 22px;
        --ha-card-background: linear-gradient(120deg,
          color-mix(in srgb, var(--candy-status) 15%, var(--card-background-color, white)),
          color-mix(in srgb, var(--candy-status) 3%, var(--card-background-color, white)));
        --ha-card-border-color: color-mix(in srgb, var(--candy-status) 30%, var(--divider-color));
        --ha-card-box-shadow: 0 5px 18px rgb(0 0 0 / 8%);
      }
      button { font: inherit; color: inherit; cursor: pointer; }
      .hero {
        display: flex; align-items: center; gap: 14px; padding: 17px;
        width: 100%; text-align: start; border: 0; border-radius: 22px; background: transparent;
      }
      .appliance-icon {
        display: grid; place-items: center; width: 46px; height: 46px; flex: 0 0 46px;
        border-radius: 16px; position: relative; color: var(--candy-status);
        background: color-mix(in srgb, var(--candy-status) 16%, transparent);
      }
      .appliance-icon::after {
        content: ''; width: 9px; height: 9px; position: absolute; inset-block-start: 2px;
        inset-inline-end: 2px; border-radius: 50%; background: var(--candy-status);
        border: 2px solid var(--card-background-color);
      }
      .info { min-width: 0; display: grid; gap: 4px; }
      .state { font-size: 19px; font-weight: 600; line-height: 1.25; }
      .program { font-size: 14px; line-height: 1.4; overflow-wrap: anywhere; }
      .description { padding: 0 17px 12px; }
      .description summary { cursor: pointer; min-height: 44px; align-content: center; }
      .description summary:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 3px; }
      .description p { margin: 8px 0 0; white-space: pre-wrap; overflow-wrap: anywhere; line-height: 1.5; }
      .schedule { display: flex; flex-wrap: wrap; gap: 12px; padding: 0 17px 17px; }
      .forecast { flex: 1 1 120px; display: grid; gap: 4px; min-width: 0; overflow-wrap: anywhere; }
      .forecast-label { font-size: 12px; color: var(--secondary-text-color); }
      .forecast-value { font-size: 16px; font-weight: 600; }
      [hidden] { display: none !important; }
      .chips { display: flex; flex-wrap: wrap; gap: 8px; margin-block-start: 10px; }
      .chips:empty { display: none; }
      .chip {
        display: inline-flex; align-items: center; gap: 7px; min-height: 44px;
        box-sizing: border-box; max-width: 100%; padding: 8px 12px; border-radius: 24px;
        border: 1px solid color-mix(in srgb, var(--candy-chip) 30%, var(--divider-color));
        background: linear-gradient(120deg,
          color-mix(in srgb, var(--candy-chip) 12%, var(--card-background-color, white)),
          var(--card-background-color, white));
        box-shadow: 0 2px 6px rgb(0 0 0 / 5%);
        font-size: 13px; font-weight: 600; line-height: 1.35;
      }
      .chip ha-icon { color: var(--candy-chip); --mdc-icon-size: 19px; flex-shrink: 0; }
      .chip span { overflow-wrap: anywhere; }
      .chip[hidden] { display: none; }
      button:hover { filter: brightness(1.04); }
      button:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 3px; }
    `;
    this._heroCard = document.createElement("ha-card");
    this._hero = document.createElement("button");
    this._hero.type = "button";
    this._hero.className = "hero";
    this._hero.addEventListener("click", () => this._showMoreInfo(this._config.entity));
    this._heroCard.append(this._hero);
    this._description = document.createElement("details");
    this._description.className = "description";
    this._description.hidden = true;
    this._descriptionSummary = document.createElement("summary");
    this._descriptionText = document.createElement("p");
    this._description.append(this._descriptionSummary, this._descriptionText);
    this._schedule = document.createElement("div");
    this._schedule.className = "schedule";
    this._schedule.hidden = true;
    this._heroCard.append(this._description, this._schedule);
    this._chips = document.createElement("div");
    this._chips.className = "chips";
    this.shadowRoot.append(style, this._heroCard, this._chips);
    this._chipButtons = new Map();
  }

  setConfig(config) {
    if (!config.entity) {
      throw new Error("Candy overview requires an appliance status entity.");
    }
    if (!Array.isArray(config.program_entities) || !Array.isArray(config.chips)) {
      throw new Error("Candy overview requires program entities and quick information chips.");
    }
    this._config = config;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  getCardSize() {
    return 2;
  }

  getGridOptions() {
    return { columns: 12, rows: "auto" };
  }

  _showMoreInfo(entityId) {
    this.dispatchEvent(new CustomEvent("hass-more-info", {
      detail: { entityId }, bubbles: true, composed: true,
    }));
  }

  _renderProgramDescription() {
    const description = this._hass.states[this._config.description_entity]?.attributes.description;
    this._description.hidden = !description;
    this._descriptionSummary.textContent = localize(this._hass, "label_program_description");
    this._descriptionText.textContent = description || "";
  }

  _renderSchedule() {
    const forecast = getSchedule(this._hass, this._config, Date.now());
    this._schedule.hidden = !forecast;
    this._schedule.replaceChildren();
    if (!forecast) {
      return;
    }
    for (const [key, value, unavailable] of [
      ...(forecast.show_start ? [["start", forecast.start, "start_time_unavailable"]] : []),
      ["finish", forecast.finish, "duration_unavailable"],
    ]) {
      const field = document.createElement("div");
      field.className = "forecast";
      const label = document.createElement("span");
      label.className = "forecast-label";
      label.textContent = localize(this._hass, `label_scheduled_${key}`);
      const timestamp = document.createElement("span");
      timestamp.className = "forecast-value";
      timestamp.textContent = value === null
        ? localize(this._hass, unavailable) : formatScheduleTime(this._hass, value);
      field.append(label, timestamp);
      this._schedule.append(field);
    }
  }

  _render() {
    if (!this._config || !this._hass) {
      return;
    }
    const config = this._config;
    const hass = this._hass;
    const state = hass.states[config.entity];
    const error = hass.states[config.error_entity];
    this._renderProgramDescription();
    this._renderSchedule();
    this._heroCard.style.setProperty("--candy-status", COLORS[statusColor(state, error)]);
    const icon = document.createElement("span");
    icon.className = "appliance-icon";
    icon.append(iconElement(config.icon));
    const info = document.createElement("span");
    info.className = "info";
    const status = document.createElement("span");
    status.className = "state";
    status.textContent = formatState(hass, state);
    info.append(status);
    const candidates = INACTIVE.has(state?.state.toLowerCase())
      ? [...config.program_entities].reverse() : config.program_entities;
    const program = state && !UNAVAILABLE.has(state.state)
      ? candidates.map((entity) => hass.states[entity]).find((item) => item && !UNAVAILABLE.has(item.state) && item.state !== "no_program")
      : null;
    if (program) {
      const subtitle = document.createElement("span");
      subtitle.className = "program";
      subtitle.textContent = program.attributes.program_name || formatState(hass, program);
      info.append(subtitle);
    }
    this._hero.replaceChildren(icon, info);
    this._hero.setAttribute("aria-label", `${config.name}: ${[...info.children].map((item) => item.textContent).join(", ")}`);
    const visible = new Set();
    for (const chip of config.chips) {
      const item = hass.states[chip.entity];
      if (!item || UNAVAILABLE.has(item.state) || (chip.active_only && (!state || UNAVAILABLE.has(state.state) || INACTIVE.has(state.state.toLowerCase()))) || (chip.state && item.state !== chip.state)) {
        continue;
      }
      visible.add(chip.entity);
      let button = this._chipButtons.get(chip.entity);
      if (!button) {
        button = document.createElement("button");
        button.type = "button";
        button.className = "chip";
        button.addEventListener("click", () => this._showMoreInfo(chip.entity));
        this._chipButtons.set(chip.entity, button);
        this._chips.append(button);
      }
      button.hidden = false;
      button.style.setProperty("--candy-chip", COLORS[chip.color]);
      const label = document.createElement("span");
      const value = formatState(hass, item);
      label.textContent = chip.show_name ? `${chip.name} ${value}` : value;
      button.replaceChildren(iconElement(chip.icon), label);
      button.setAttribute("aria-label", `${chip.name}: ${value}`);
      button.title = `${chip.name}: ${value}`;
    }
    for (const [entity, button] of this._chipButtons) {
      button.hidden = !visible.has(entity);
    }
    this._chips.style.display = visible.size ? "" : "none";
  }
}

if (!customElements.get("candy-overview-card")) {
  customElements.define("candy-overview-card", CandyOverviewCard);
}

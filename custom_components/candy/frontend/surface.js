/** Theme-aware surfaces around Home Assistant's native controls. */
const ACCENTS = {
  blue: "var(--blue-color, #2196f3)",
  teal: "var(--teal-color, #009688)",
  violet: "var(--purple-color, #926bc7)",
  amber: "var(--amber-color, #ffc107)",
  red: "var(--red-color, #f44336)",
  maintenance: "var(--teal-color, #009688)",
};

class CandySurfaceCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
  }

  setConfig(config) {
    if (!config.card) {
      throw new Error("Candy surface requires a native card configuration.");
    }
    this._config = config;
    this._build();
  }

  set hass(hass) {
    this._hass = hass;
    if (this._child) {
      this._child.hass = hass;
    }
  }

  getCardSize() {
    return this._child?.getCardSize?.() || 1;
  }

  getGridOptions() {
    return this._config.card.grid_options;
  }

  async _build() {
    const config = this._config;
    const helpers = await window.loadCardHelpers();
    if (config !== this._config) {
      return;
    }
    this.setAttribute("data-accent", config.accent);
    const style = document.createElement("style");
    style.textContent = `
      :host {
        display: block;
        --candy-accent: ${ACCENTS[config.accent] || ACCENTS.blue};
        --ha-card-border-radius: 20px;
        --ha-card-background: linear-gradient(120deg,
          color-mix(in srgb, var(--candy-accent) 11%, var(--card-background-color, white)),
          color-mix(in srgb, var(--candy-accent) 3%, var(--card-background-color, white)));
        --ha-card-border-color: color-mix(in srgb, var(--candy-accent) 24%, var(--divider-color));
        --ha-card-box-shadow: 0 3px 12px rgb(0 0 0 / 6%);
        --state-icon-color: var(--candy-accent);
        --state-switch-active-color: var(--teal-color, #009688);
        --state-light-active-color: var(--amber-color, #ffc107);
        --ha-border-radius-sm: 14px;
      }
      :host(:focus-within) {
        --ha-card-border-color: var(--primary-color);
      }
      :host([data-accent="maintenance"]) {
        --ha-card-background: color-mix(in srgb,
          var(--candy-accent) 24%, var(--card-background-color, white));
        --ha-card-border-color: color-mix(in srgb, var(--candy-accent) 70%, var(--divider-color));
        --ha-card-border-width: 2px;
        --ha-card-box-shadow: 0 3px 0 color-mix(in srgb,
          var(--candy-accent) 45%, var(--divider-color)), 0 5px 12px rgb(0 0 0 / 10%);
        cursor: pointer;
        transition: transform 120ms ease;
      }
      :host([data-accent="maintenance"]:hover) {
        transform: translateY(-1px);
      }
      :host([data-accent="maintenance"]:active) {
        transform: translateY(1px);
      }
      :host([data-accent="maintenance"]:focus-within) {
        outline: 2px solid var(--primary-color);
        outline-offset: 3px;
        border-radius: 20px;
      }
      @media (prefers-reduced-motion: reduce) {
        :host { --ha-animation-duration-normal: 0ms; transition: none; }
        :host([data-accent="maintenance"]) { transition: none; }
        :host([data-accent="maintenance"]:hover),
        :host([data-accent="maintenance"]:active) { transform: none; }
      }
    `;
    const child = helpers.createCardElement(config.card);
    child.hass = this._hass;
    this._child = child;
    this.shadowRoot.replaceChildren(style, child);
  }
}

if (!customElements.get("candy-surface-card")) {
  customElements.define("candy-surface-card", CandySurfaceCard);
}

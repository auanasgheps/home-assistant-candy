/**
 * Candy Appliance Dashboard Bundle
 * - Primary: Custom Section Strategy (`custom:candy-appliance`)
 * - Secondary: Thin Custom Card (`custom:candy-appliance-card`)
 */

import "./editor.js";
import "./overview.js";
import "./surface.js";
import { localize } from "./i18n.js";
import {
  buildCandySectionCards,
  normalizeConfig,
} from "./layouts.js";

function findFirstCandyDeviceId(hass) {
  const entities = Object.values(hass?.entities || {});
  const match = entities.find(
    (entry) => entry.platform === "candy" && entry.device_id
  );
  return match ? match.device_id : "";
}

function isCardVisible(visibility, hass) {
  if (!Array.isArray(visibility) || visibility.length === 0) {
    return true;
  }
  return visibility.every((cond) => {
    if (cond.condition === "or") {
      return cond.conditions.some((item) => isCardVisible([item], hass));
    }
    if (cond.condition === "and") {
      return isCardVisible(cond.conditions, hass);
    }
    if (cond.condition !== "state") {
      return true;
    }
    const stateObj = hass?.states?.[cond.entity];
    const current = stateObj ? stateObj.state : "unavailable";
    if (cond.state !== undefined) {
      const allowed = Array.isArray(cond.state) ? cond.state : [cond.state];
      return allowed.includes(current);
    }
    if (cond.state_not !== undefined) {
      const excluded = Array.isArray(cond.state_not)
        ? cond.state_not
        : [cond.state_not];
      return !excluded.includes(current);
    }
    return true;
  });
}

class CandyApplianceSectionStrategy extends HTMLElement {
  static getStubConfig(hass) {
    return {
      type: "custom:candy-appliance",
      device_id: findFirstCandyDeviceId(hass),
      compact: false,
      show_status: true,
      show_controls: true,
      show_options: false,
      show_maintenance: true,
      show_statistics: false,
    };
  }

  static getConfigElement() {
    return document.createElement("candy-appliance-section-editor");
  }

  static async generate(config, hass) {
    return {
      type: "grid",
      cards: buildCandySectionCards(config, hass),
    };
  }
}

if (!customElements.get("ll-strategy-section-candy-appliance")) {
  customElements.define(
    "ll-strategy-section-candy-appliance",
    CandyApplianceSectionStrategy
  );
}

window.customStrategies = window.customStrategies || [];
if (!window.customStrategies.some((s) => s.type === "candy-appliance")) {
  window.customStrategies.push({
    type: "candy-appliance",
    strategyType: "section",
    name: "Candy Appliance",
    description:
      "Automatically builds a native dashboard section for any Candy, Hoover, or Haier appliance.",
  });
}

class CandyApplianceCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = normalizeConfig({});
    this._configKey = JSON.stringify(this._config);
    this._hass = null;
    this._lastEntitiesRef = null;
    this._lastDevicesRef = null;
    this._lastLang = null;
    this._entries = [];
    this._buildInFlight = false;
    this._pendingRebuild = false;
  }

  static getStubConfig(hass) {
    return {
      device_id: findFirstCandyDeviceId(hass),
      compact: false,
      show_status: true,
      show_controls: true,
      show_options: false,
      show_maintenance: true,
      show_statistics: false,
    };
  }

  static getConfigElement() {
    return document.createElement("candy-appliance-section-editor");
  }

  setConfig(config) {
    this._config = normalizeConfig(config);
    this._configKey = JSON.stringify(this._config);
    this._lastEntitiesRef = null;
    this._ensureCards();
  }

  set hass(hass) {
    this._hass = hass;
    const entitiesChanged = this._lastEntitiesRef !== hass?.entities;
    const devicesChanged = this._lastDevicesRef !== hass?.devices;
    const langChanged = this._lastLang !== hass?.language;
    if (entitiesChanged || devicesChanged || langChanged) {
      this._ensureCards();
      return;
    }
    this._updateChildrenHass();
  }

  getCardSize() {
    return this._config?.compact ? 2 : 4;
  }

  getGridOptions() {
    return {
      columns: 12,
      rows: "auto",
      min_columns: 6,
    };
  }

  _updateChildrenHass() {
    if (!this._hass) {
      return;
    }
    for (const item of this._entries) {
      item.element.hass = this._hass;
      const visible = isCardVisible(item.config.visibility, this._hass);
      item.wrapper.style.display = visible ? "" : "none";
    }
  }

  async _ensureCards() {
    if (!this._hass) {
      return;
    }
    if (this._buildInFlight) {
      this._pendingRebuild = true;
      return;
    }
    this._buildInFlight = true;
    try {
      const builtEntitiesRef = this._hass.entities;
      const builtDevicesRef = this._hass.devices;
      const builtLang = this._hass.language;
      const cardConfigs = buildCandySectionCards(this._config, this._hass);
      const helpers = await window.loadCardHelpers();

      const container = document.createElement("div");
      container.className = "candy-grid";

      const style = document.createElement("style");
      style.textContent = `
        :host {
          display: block;
          container-type: inline-size;
        }
        .candy-grid {
          display: grid;
          grid-template-columns: repeat(12, minmax(0, 1fr));
          gap: 8px;
          align-items: start;
        }
        .candy-grid-item {
          min-width: 0;
        }
        @container (max-width: 340px) {
          .candy-grid-item {
            grid-column: 1 / -1 !important;
          }
        }
      `;

      const entries = [];
      for (const cardConfig of cardConfigs) {
        const element = helpers.createCardElement(cardConfig);
        element.hass = this._hass;

        const wrapper = document.createElement("div");
        wrapper.className = "candy-grid-item";
        const cols = cardConfig.grid_options?.columns;
        const span =
          cols === "full" || cardConfig.type === "heading"
            ? 12
            : Number(cols) || 12;
        wrapper.style.gridColumn = `span ${Math.min(12, Math.max(1, span))}`;
        wrapper.style.display = isCardVisible(cardConfig.visibility, this._hass)
          ? ""
          : "none";
        wrapper.appendChild(element);
        container.appendChild(wrapper);

        entries.push({ config: cardConfig, element, wrapper });
      }

      this.shadowRoot.replaceChildren(style, container);
      this._entries = entries;
      this._lastEntitiesRef = builtEntitiesRef;
      this._lastDevicesRef = builtDevicesRef;
      this._lastLang = builtLang;
    } catch (err) {
      const errorCard = document.createElement("ha-alert");
      errorCard.setAttribute("alert-type", "error");
      errorCard.textContent = err?.message || localize(this._hass, "unsupported_device");
      this.shadowRoot.replaceChildren(errorCard);
    } finally {
      this._buildInFlight = false;
      if (this._pendingRebuild) {
        this._pendingRebuild = false;
        this._ensureCards();
      }
    }
  }
}

if (!customElements.get("candy-appliance-card")) {
  customElements.define("candy-appliance-card", CandyApplianceCard);
}

window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "candy-appliance-card")) {
  window.customCards.push({
    type: "candy-appliance-card",
    name: "Candy Appliance",
    description:
      "Automatic native-style dashboard card for any Candy, Hoover, or Haier appliance.",
    preview: true,
  });
}
